import copy

import pytest
from pydantic import ValidationError

from core.models.attack import AttackConfig
from core.models.scenario import ScenarioConfig
from core.models.security import ApplicationStatistics, SecurityStatistics
from run_ns3_custom_routing import create_custom_scenario
from simulators.ns3.messages import StatePayload
from simulators.ns3.observation_builder import NS3ObservationBuilder
from simulators.ns3.simulator import NS3Simulator
from tests.test_ns3_observations import create_snapshot


def security_scenario(kind="grayhole", algorithm="custom", probability=0.5):
    data = create_custom_scenario().model_dump(mode="json")
    data["nodes"][1]["role"] = "malicious"
    data["attack"].update(attack_type=kind, malicious_node_ids=[1],
                          start_time_s=10, end_time_s=20,
                          packet_drop_probability=probability, random_seed=123)
    data["simulation"]["algorithm_id"] = algorithm
    return ScenarioConfig.model_validate(data)


@pytest.mark.parametrize("kind", ["blackhole", "grayhole"])
@pytest.mark.parametrize("algorithm", ["custom", "random_routing", "etx_routing"])
@pytest.mark.parametrize("probability", [0, 0.25, 0.5, 0.75, 1])
def test_attack_configuration(kind, algorithm, probability):
    scenario = security_scenario(kind, algorithm, probability)
    simulator = NS3Simulator()
    simulator.configure(scenario)
    assert simulator.scenario.attack == scenario.attack
    assert not simulator.uses_native_routing


@pytest.mark.parametrize("algorithm", ["aodv", "olsr"])
@pytest.mark.parametrize("kind", ["blackhole", "grayhole"])
def test_native_attack_rejected(algorithm, kind):
    with pytest.raises(NotImplementedError, match="AODV/OLSR"):
        NS3Simulator().configure(security_scenario(kind, algorithm))


@pytest.mark.parametrize("kind", ["flooding", "wormhole", "sybil"])
def test_unimplemented_attack_rejected(kind):
    with pytest.raises(NotImplementedError, match="Unsupported ns-3 attack"):
        NS3Simulator().configure(security_scenario(kind))


@pytest.mark.parametrize("field,value", [
    ("random_seed", 0), ("random_seed", 2147483648),
    ("start_time_s", float("inf")), ("end_time_s", float("inf")),
    ("packet_drop_probability", float("nan")),
    ("malicious_node_ids", [-1]), ("malicious_node_ids", [1, 1]),
])
def test_invalid_attack_fields(field, value):
    with pytest.raises(ValidationError):
        AttackConfig(**{field: value})


@pytest.mark.parametrize("change", [
    {"start_time_s": 30}, {"end_time_s": 31}, {"end_time_s": 10},
    {"malicious_node_ids": [999]},
])
def test_invalid_scenario_attack(change):
    data = security_scenario().model_dump(mode="json")
    data["attack"].update(change)
    with pytest.raises(ValidationError):
        ScenarioConfig.model_validate(data)


def test_fragmentation_rejected():
    data = security_scenario().model_dump(mode="json")
    data["traffic"]["flows"][0]["packet_size_bytes"] = 1401
    with pytest.raises(ValueError, match="fragmentation"):
        NS3Simulator().configure(ScenarioConfig.model_validate(data))


def test_security_cannot_change_actor_observations():
    clean = create_snapshot()
    poisoned = copy.deepcopy(clean)
    poisoned["security"] = {"attack_type": "blackhole", "malicious_node_ids": [1],
                            "dropped_packets": 123456}
    poisoned["application_statistics"] = {"security_dropped_packets": 123456}
    for node in poisoned["nodes"]:
        node.update(role="malicious", attack_active=True, attack_drops=999, x=999, y=999)
    poisoned["neighbor_tables"][0]["neighbors"][0].update(
        malicious=True, trust_score=0.0, security_dropped_packets=999)
    assert NS3ObservationBuilder.build(clean, [1]) == NS3ObservationBuilder.build(poisoned, [1])


def security_snapshot():
    return dict(model="forwarding_only", attack_type="grayhole", active=True,
                start_time_s=1, end_time_s=3, effective_drop_probability=0.5,
                random_seed=42, eligible_packets=10, dropped_packets=4, passed_packets=6,
                observed_drop_ratio=0.4,
                nodes=[dict(node_id=1, active=True, eligible_packets=10,
                            dropped_packets=4, passed_packets=6)])


def test_adapter_security_telemetry():
    simulator = NS3Simulator()
    assert simulator.get_security_statistics() is None
    simulator.state = StatePayload(simulation_time_s=2, snapshot={"security": security_snapshot()})
    stats = simulator.get_security_statistics()
    assert isinstance(stats, SecurityStatistics)
    assert stats.observed_drop_ratio == 0.4
    assert stats.nodes[0].dropped_packets == 4


@pytest.mark.parametrize("change", [
    {"observed_drop_ratio": 0.5}, {"dropped_packets": 11}, {"nodes": []},
])
def test_invalid_security_telemetry(change):
    data = security_snapshot()
    data.update(change)
    with pytest.raises(ValidationError):
        SecurityStatistics.model_validate(data)


def test_packet_accounting_and_pending():
    data = dict(accounting_scope="custom_application_datagrams", attempted_packets=10,
                accepted_packets=9, rejected_packets=1, delivered_packets=4,
                confirmed_dropped_packets=3, security_dropped_packets=2,
                ip_dropped_packets=0, pending_packets=3)
    assert ApplicationStatistics.model_validate(data).pending_packets == 3
    for field in ("pending_packets", "confirmed_dropped_packets", "accepted_packets"):
        invalid = {**data, field: data[field] + 1}
        with pytest.raises(ValidationError):
            ApplicationStatistics.model_validate(invalid)
