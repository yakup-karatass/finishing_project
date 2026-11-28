"""Check per-node Wi-Fi queue occupancy and aggregate counters on ns-3."""

from pathlib import Path

from core.models.scenario import ScenarioConfig
from core.services.scenario_service import ScenarioService
from run_ns3_custom_routing import advance_to
from simulators.ns3.simulator import NS3Simulator


def main():
    root = Path(__file__).resolve().parent
    loaded = ScenarioService.load(root / "scenarios/benchmark_chain_loaded.json")
    data = loaded.model_dump(mode="json")
    data["network"]["max_queue_packets"] = 2
    data["traffic"]["flows"][1]["data_rate_kbps"] = 5000
    simulator = NS3Simulator(communication_range_m=80, shared_application_traffic=True)
    simulator.configure(ScenarioConfig.model_validate(data))
    try:
        simulator.start()
        advance_to(simulator, 12)
        snapshot = simulator.get_snapshot()
        queues = [node["telemetry"] for node in snapshot["nodes"]]
        metrics = simulator.get_metrics()
        assert len(queues) == 4
        for queue in queues:
            assert queue["queue_capacity_packets"] == 2, queue
            assert 0 <= queue["queue_length"] <= queue["queue_peak_packets"], queue
            reported_drops = queue["queue_failed_enqueue_reports"] + queue["queue_expired_reports"]
            assert 0 <= reported_drops <= queue["dropped_mpdu"], queue
        assert metrics.background_packets_sent > 0
        assert metrics.mac_queue_peak_packets == max(queue["queue_peak_packets"] for queue in queues)
        assert metrics.mac_queue_peak_packets >= 2, queues
        assert metrics.mac_queue_failed_enqueue_reports == sum(
            queue["queue_failed_enqueue_reports"] for queue in queues
        )
        assert metrics.mac_queue_expired_reports == sum(queue["queue_expired_reports"] for queue in queues)
        print(f"MAC queue peak: {metrics.mac_queue_peak_packets} packets, "
              f"enqueue failure reports: {metrics.mac_queue_failed_enqueue_reports}, "
              f"expiry reports: {metrics.mac_queue_expired_reports}")
    finally:
        simulator.close()
    print("NS-3 MAC QUEUE TELEMETRY VERIFICATION PASSED")


if __name__ == "__main__":
    main()
