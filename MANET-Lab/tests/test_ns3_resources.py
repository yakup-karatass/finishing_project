from types import SimpleNamespace

import pytest

from core.models.action import ResourceAction
from core.models.scenario import ScenarioConfig
from run_ns3_custom_routing import create_custom_scenario, drop
from simulators.ns3.messages import IPCMessage, MessageType, StatePayload
from simulators.ns3.simulator import NS3Simulator


def simulator_with_resources(enabled=True):
    data = create_custom_scenario().model_dump(mode="json")
    data["network"].update(tx_power_control_enabled=enabled, min_tx_power_dbm=10,
                           max_tx_power_dbm=25, energy_initial_j=100)
    simulator = NS3Simulator()
    simulator.configure(ScenarioConfig.model_validate(data))
    simulator.state = StatePayload(simulation_time_s=2.0, snapshot={
        "nodes": [{"node_id": 0, "queue_length": 0, "tx_power_dbm": 20, "remaining_energy_j": 85}],
    })
    simulator._running = True
    return simulator


def test_adapter_sends_power_and_reflects_ack_in_local_observation():
    simulator = simulator_with_resources()
    action = drop(0, 3)
    action.resources = ResourceAction(node_id=0, tx_power_dbm=12)

    def request(message):
        assert message.type == MessageType.ACTION
        assert message.payload["actions"][0]["tx_power_dbm"] == 12
        return IPCMessage(type=MessageType.ACTION_ACK, payload={
            "applied_count": 1, "total_applied_actions": 1, "action_batches": 1,
            "simulation_time_s": 2.0, "applied_tx_power": {"0": 12},
        })

    simulator.bridge = SimpleNamespace(request=request)
    simulator.apply_actions([action])
    local = simulator.get_observations()[0]
    assert local.tx_power_dbm == 12 and local.remaining_energy_j == 85
    assert simulator.current_time_s == 2.0


@pytest.mark.parametrize(("enabled", "resource", "expected", "message"), [
    (False, {"tx_power_dbm": 12}, NotImplementedError, "disabled"),
    (True, {"tx_power_dbm": 90}, ValueError, "configured limits"),
    (True, {"airtime_weight": 0.5}, NotImplementedError, "Only TX power"),
    (True, {}, ValueError, "must specify TX power"),
])
def test_invalid_resources_are_rejected_before_ipc(enabled, resource, expected, message):
    simulator = simulator_with_resources(enabled)
    action = drop(0, 3)
    action.resources = ResourceAction(node_id=0, **resource)
    with pytest.raises(expected, match=message):
        simulator.apply_actions([action])
    assert simulator.get_snapshot()["nodes"][0]["tx_power_dbm"] == 20


def test_resource_cannot_target_another_node():
    simulator = simulator_with_resources()
    action = drop(0, 3)
    action.resources = ResourceAction(node_id=1, tx_power_dbm=12)
    with pytest.raises(ValueError, match="Resource node"):
        simulator.apply_actions([action])


def test_conflicting_power_commands_reject_the_whole_batch():
    simulator = simulator_with_resources()
    actions = [drop(0, 3), drop(0, 2)]
    for action, power in zip(actions, (12, 18), strict=True):
        action.resources = ResourceAction(node_id=0, tx_power_dbm=power)
    with pytest.raises(ValueError, match="Conflicting"):
        simulator.apply_actions(actions)


def test_invalid_initial_node_power_rejected_during_configuration():
    data = create_custom_scenario().model_dump(mode="json")
    data["network"]["tx_power_control_enabled"] = True
    data["nodes"][0]["tx_power_dbm"] = 26
    with pytest.raises(ValueError, match="Node 0"):
        NS3Simulator().configure(ScenarioConfig.model_validate(data))
