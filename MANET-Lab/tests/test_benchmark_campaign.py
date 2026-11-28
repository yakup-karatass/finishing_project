import json
from math import dist
from pathlib import Path
import pytest

from core.models.traffic import TrafficFlow
from core.services.scenario_service import ScenarioService
from generate_benchmark_scenario import generate
from run_benchmark_campaign import Campaign, main as run_campaign, paired_statistics
from run_ns3_custom_routing import create_custom_scenario
from simulators.mock.simulator import MockSimulator


def test_paired_analysis_skips_unmatched_and_missing_values():
    report = {
        "algorithm_ids": ["aodv", "etx_routing"], "seeds": [1, 2, 3],
        "summary": {key: {"accounting_scope": "shared"} for key in ("aodv", "etx_routing")},
        "runs": [
            dict(algorithm_id="aodv", seed=1, status="completed", pdr_percent=100),
            dict(algorithm_id="etx_routing", seed=1, status="completed", pdr_percent=80),
            dict(algorithm_id="aodv", seed=2, status="completed", pdr_percent=20),
            dict(algorithm_id="etx_routing", seed=2, status="completed", pdr_percent=40),
            dict(algorithm_id="aodv", seed=3, status="completed", pdr_percent=100),
            dict(algorithm_id="etx_routing", seed=3, status="failed"),
        ],
    }
    pdr, delay, *_ = paired_statistics(report)
    assert (pdr["paired_n"], pdr["mean_delta"], pdr["positive"], pdr["negative"]) == (2, 0, 1, 1)
    assert pdr["sign_test_p_unadjusted"] == 1
    assert delay["paired_n"] == 0 and delay["mean_delta"] is None


def test_versioned_campaign_references_static_and_mobile_scenarios():
    root = Path(__file__).resolve().parents[1] / "scenarios"
    campaign = Campaign.model_validate_json((root / "benchmark_campaign.json").read_text())
    assert {case.name for case in campaign.scenarios} == {
        "static_chain", "static_diamond", "mobile_chain", "mobile_diamond",
    }
    assert all((root / case.scenario).is_file() for case in campaign.scenarios)
    assert campaign.shared_app and len(campaign.seeds) == 5


def test_energy_comparison_only_emitted_when_measured():
    report = {
        "algorithm_ids": ["aodv", "etx_routing"], "seeds": [1],
        "summary": {key: {"accounting_scope": "shared"} for key in ("aodv", "etx_routing")},
        "runs": [
            dict(algorithm_id="aodv", seed=1, status="completed",
                 energy_consumed_j=12.0, energy_per_delivered_bit_j=0.001),
            dict(algorithm_id="etx_routing", seed=1, status="completed", energy_consumed_j=14.0),
        ],
    }
    rows = {row["metric"]: row for row in paired_statistics(report)}
    assert rows["energy_consumed_j"]["mean_delta"] == -2
    assert rows["energy_per_delivered_bit_j"]["paired_n"] == 0


def test_energy_campaign_changes_only_the_initial_radio_power():
    root = Path(__file__).resolve().parents[1] / "scenarios"
    campaign = Campaign.model_validate_json((root / "benchmark_energy_campaign.json").read_text())
    scenarios = [ScenarioService.load(root / item.scenario) for item in campaign.scenarios]
    assert campaign.shared_app and len(scenarios) == 2
    assert [item.range_m for item in campaign.scenarios] == [80, 80]
    assert [{node.tx_power_dbm for node in scenario.nodes} for scenario in scenarios] == [{12}, {20}]
    assert all(scenario.network.tx_power_control_enabled
               and scenario.network.energy_initial_j == 100 for scenario in scenarios)
    a, b = [scenario.model_dump(exclude={"name", "description", "nodes"}) for scenario in scenarios]
    assert a == b
    a_nodes, b_nodes = [[node.model_dump(exclude={"tx_power_dbm"}) for node in scenario.nodes]
                        for scenario in scenarios]
    assert a_nodes == b_nodes


def test_background_campaign_preserves_the_foreground_scenario():
    root = Path(__file__).resolve().parents[1] / "scenarios"
    campaign = Campaign.model_validate_json((root / "benchmark_background_campaign.json").read_text())
    clean, loaded = [ScenarioService.load(root / item.scenario) for item in campaign.scenarios]
    assert campaign.shared_app and len(campaign.seeds) == 5
    assert [item.range_m for item in campaign.scenarios] == [80, 80]
    clean_data, loaded_data = [case.model_dump(exclude={"name", "description", "traffic"})
                              for case in (clean, loaded)]
    assert clean_data == loaded_data
    foreground, background = loaded.traffic.flows
    assert clean.traffic.flows == [foreground]
    assert not foreground.background_load and background.background_load
    assert (background.start_time_s, background.end_time_s) == (10, 20)
    with pytest.raises(NotImplementedError, match="background load"):
        MockSimulator().configure(loaded)


def test_background_payload_cannot_fragment():
    with pytest.raises(ValueError, match="1400 bytes"):
        TrafficFlow(flow_id=1, source_id=0, destination_id=3,
                    background_load=True, packet_size_bytes=1401)


def test_campaign_resume_reuses_successful_mock_scenario(tmp_path):
    data = create_custom_scenario().model_dump(mode="json")
    data["simulation"].update(simulator="mock", duration_s=2)
    for flow in data["traffic"]["flows"]:
        flow.update(start_time_s=0.2, end_time_s=1.8)
    scenario = tmp_path / "scenario.json"
    scenario.write_text(json.dumps(data), encoding="utf-8")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "shared_app": False,
        "scenarios": [{"name": name, "scenario": "scenario.json", "range_m": 80}
                      for name in ("check", "second")],
        "algorithms": ["random_routing"], "seeds": [42],
    }), encoding="utf-8")
    output = tmp_path / "campaign"
    command = [str(manifest), "--output", str(output)]
    marker = tmp_path / "stop"
    marker.touch()
    assert run_campaign([*command, "--cancel-file", str(marker)]) == 130
    assert json.loads((output / "campaign.json").read_text())["cancelled"]
    assert run_campaign([*command, "--resume", "--workers", "2"]) == 0
    report = output / "check" / "benchmark.json"
    assert report.is_file()
    assert (output / "second" / "benchmark.json").is_file()
    saved = report.read_bytes()
    assert run_campaign([*command, "--resume"]) == 0
    assert report.read_bytes() == saved
    scenario.write_text(json.dumps({**data, "description": "Changed"}), encoding="utf-8")
    with pytest.raises(SystemExit) as error:
        run_campaign([*command, "--resume"])
    assert error.value.code == 2


def test_generator_is_reproducible_and_uses_honest_endpoints():
    options = dict(node_count=20, seed=42, range_m=80, spacing_fraction=0.7,
                   mobility="random_walk", max_speed=0.3, rate_kbps=100, flow_count=3,
                   duration=30, attack="grayhole", attacker_fraction=0.2, background_kbps=500)
    scenario = generate(**options)
    assert scenario == generate(**options)
    assert scenario != generate(**{**options, "seed": 43})
    assert scenario.malicious_count == 3
    assert len(scenario.traffic.flows) == 4 and scenario.traffic.flows[-1].background_load
    coordinates = {node.node_id: (node.position.x, node.position.y) for node in scenario.nodes}
    reachable = {0}
    while True:
        expanded = reachable | {target for target, position in coordinates.items()
                                if any(dist(position, coordinates[source]) < 80 for source in reachable)}
        if expanded == reachable:
            break
        reachable = expanded
    assert len(reachable) == 20
