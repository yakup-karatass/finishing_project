"""Verify resource controls on the real ns-3 Wi-Fi PHY."""

import math
from pathlib import Path

from core.models.action import ResourceAction
from core.models.scenario import ScenarioConfig
from core.services.scenario_service import ScenarioService
from run_ns3_custom_routing import advance_to, forward
from simulators.ns3.messages import IPCMessage, MessageType
from simulators.ns3.simulator import NS3Simulator


def run():
    base = ScenarioService.load(Path(__file__).parent / "scenarios/benchmark_chain.json")
    data = base.model_dump(mode="json")
    data["simulation"]["algorithm_id"] = "custom"
    data["network"].update(tx_power_control_enabled=True, min_tx_power_dbm=10,
                           max_tx_power_dbm=25, energy_initial_j=100)
    data["nodes"][1]["tx_power_dbm"] = 18
    simulator = NS3Simulator(communication_range_m=80)
    simulator.configure(ScenarioConfig.model_validate(data))

    def node(id):
        return next(n for n in simulator.get_snapshot()["nodes"] if n["node_id"] == id)

    def rssi():
        return next(link["rssi_dbm"] for link in simulator.get_snapshot()["link_quality"]
                    if (link["source"], link["target"]) == (0, 1))

    try:
        simulator.start()
        assert node(0)["tx_power_dbm"] == 20 and node(1)["tx_power_dbm"] == 18
        assert math.isclose(node(0)["remaining_energy_j"], 100)
        advance_to(simulator, 4)
        routes = [forward(0, 3, 1), forward(1, 3, 2), forward(2, 3, 3)]
        simulator.apply_actions(routes)
        advance_to(simulator, 8)
        initial_rssi = rssi()
        energy_before = simulator.get_metrics().energy_consumed_j

        # The C++ batch validator must reject the invalid second command
        # before applying the valid first command's route or power.
        simulator.bridge.send(IPCMessage(type=MessageType.ACTION, payload={
            "actions": [
                {"node_id": 0, "destination_id": 3, "decision": "drop", "tx_power_dbm": 13},
                {"node_id": 1, "destination_id": 3, "decision": "drop", "tx_power_dbm": 100},
            ],
        }))
        response = simulator.bridge.receive()
        assert response.type == MessageType.ERROR, response
        advance_to(simulator, 8.1)
        assert node(0)["tx_power_dbm"] == 20
        source_routes = next(x["routes"] for x in simulator.get_routing_tables() if x["node_id"] == 0)
        assert source_routes[0]["next_hop_id"] == 1

        now = simulator.current_time_s
        routes[0].resources = ResourceAction(node_id=0, tx_power_dbm=12)
        simulator.apply_actions(routes)
        assert simulator.current_time_s == now
        assert simulator.last_action_ack.applied_tx_power == {0: 12}
        advance_to(simulator, 12)
        metrics = simulator.get_metrics()
        assert node(0)["tx_power_dbm"] == 12 and node(1)["tx_power_dbm"] == 18
        final_rssi = rssi()
        assert initial_rssi - final_rssi > 5, (initial_rssi, final_rssi)
        assert metrics.energy_consumed_j > energy_before > 0
        assert metrics.energy_per_delivered_bit_j > 0 and metrics.packets_received > 0
        observer = next(o for o in simulator.get_observations() if o.node_id == 0)
        assert observer.tx_power_dbm == 12
        assert 0 < observer.remaining_energy_j < 100
        print(f"PHY power 20→12 dBm, RSSI {initial_rssi:.2f}→{final_rssi:.2f} dBm, "
              f"network radio energy {metrics.energy_consumed_j:.3f} J")
    finally:
        simulator.close()

    data["network"]["energy_initial_j"] = 0.25
    simulator.configure(ScenarioConfig.model_validate(data))
    try:
        simulator.start()
        for sample_time in (0.0, 0.2, 0.5, 1.0, 2.0):
            advance_to(simulator, sample_time)
            cutoff_states = [
                (n["node_id"], n["radio_off"], n["radio_energy_model_off"], n["remaining_energy_j"])
                for n in simulator.get_snapshot()["nodes"]
            ]
            print(f"Battery cutoff t={sample_time:.1f}s (node, PHY off, model off, joules): {cutoff_states}",
                  flush=True)
            if sample_time == 0:
                assert all(not off and not model_off and remaining == 0.25
                           for _, off, model_off, remaining in cutoff_states)
        # The radio model can stop before the source's 10% threshold if
        # it predicts that the next state would exhaust the battery.
        assert all(off and model_off and -1e-9 <= remaining <= 0.0375
                   for _, off, model_off, remaining in cutoff_states), cutoff_states
        assert simulator.current_time_s >= 2 - 1e-8
        print("Low charge switched all four energy models and PHY radios off")
    finally:
        simulator.close()
    print("NS-3 PHY POWER AND RADIO ENERGY VERIFICATION PASSED")


if __name__ == "__main__":
    run()
