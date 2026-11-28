from math import dist
from pathlib import Path

import pytest

from core.services.scenario_service import ScenarioService


SCENARIOS = Path(__file__).resolve().parents[1] / "scenarios"


@pytest.mark.parametrize(("name", "expected_edges"), [
    ("chain", {(0, 1), (1, 2), (2, 3)}),
    ("diamond", {(0, 1), (0, 2), (1, 3), (2, 3)}),
])
def test_multihop_topology_and_matched_workload(name, expected_edges):
    scenario = ScenarioService.load(SCENARIOS / f"benchmark_{name}.json")
    coordinates = {node.node_id: (node.position.x, node.position.y)
                   for node in scenario.nodes}
    actual_edges = {
        (first, second)
        for first, a in coordinates.items()
        for second, b in coordinates.items()
        if first < second and dist(a, b) <= 80
    }
    assert actual_edges == expected_edges
    assert scenario.attack.attack_type.value == "none"
    assert scenario.mobility.model.value == "static"
    assert scenario.simulation.simulator.value == "ns3"
    assert scenario.simulation.duration_s == 30
    assert len(scenario.traffic.flows) == 1
    flow = scenario.traffic.flows[0]
    assert (flow.source_id, flow.destination_id) == (0, 3)
    assert (flow.start_time_s, flow.end_time_s) == (5, 29)
    assert flow.protocol.value == "udp" and flow.pattern.value == "cbr"
    assert (flow.data_rate_kbps, flow.packet_size_bytes) == (100, 512)


@pytest.mark.parametrize("name", ["chain", "diamond"])
def test_mobile_scenario_cannot_gain_direct_source_destination_link(name):
    static = ScenarioService.load(SCENARIOS / f"benchmark_{name}.json")
    mobile = ScenarioService.load(SCENARIOS / f"benchmark_mobile_{name}.json")
    assert mobile.nodes == static.nodes
    assert mobile.simulation == static.simulation
    assert mobile.network == static.network
    assert mobile.traffic == static.traffic
    assert mobile.attack == static.attack
    assert mobile.mobility.model.value == "random_walk"
    assert 0 < mobile.mobility.min_speed_mps < mobile.mobility.max_speed_mps
    points = {n.node_id: (n.position.x, n.position.y, n.position.z) for n in mobile.nodes}
    flow = mobile.traffic.flows[0]
    max_closing = 2 * mobile.mobility.max_speed_mps * mobile.simulation.duration_s
    assert dist(points[flow.source_id], points[flow.destination_id]) - max_closing > 80
