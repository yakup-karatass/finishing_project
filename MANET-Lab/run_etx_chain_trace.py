"""Trace the existing Greedy ETX policy on the static three-hop benchmark."""

import argparse
from collections import Counter
import json
from pathlib import Path

from algorithms.etx_routing.algorithm import ETXRoutingAlgorithm
from core.models.scenario import ScenarioConfig
from core.services.experiment_controller import ExperimentController
from core.services.scenario_service import ScenarioService
from simulators.ns3.simulator import NS3Simulator


SCENARIO = Path(__file__).parent / "scenarios" / "benchmark_chain.json"


def write_line(file, row):
    file.write(json.dumps(row, separators=(",", ":")) + "\n")


class RecordedETX(ETXRoutingAlgorithm):
    def __init__(self, output, traffic_start, traffic_end):
        super().__init__()
        self.output = output
        self.traffic_start = traffic_start
        self.traffic_end = traffic_end
        self.relay_choices = Counter()
        self.backtracking_reasons = Counter()
        self.cycle_decisions = 0
        self.active_decisions = 0

    def decide_batch(self, observations):
        decisions = super().decide_batch(observations)
        if not observations:
            return decisions
        now = observations[0].simulation_time_s
        routes = {action.routing.node_id: action.routing.next_hop_id for action in decisions}
        if self.traffic_start <= now < self.traffic_end:
            self.active_decisions += 1
            self.cycle_decisions += routes.get(0) == 1 and routes.get(1) == 0
            self.relay_choices[str(routes.get(1))] += 1
            if routes.get(1) == 0:
                relay = next(o for o in observations if o.node_id == 1)
                etx = {n.node_id: n.etx for n in relay.neighbors}
                if etx.get(2) is None:
                    reason = "forward_etx_unknown"
                else:
                    reason = "equal_etx_lower_id" if etx[0] == etx[2] else "reverse_etx_lower"
                self.backtracking_reasons[reason] += 1
        write_line(self.output, {
            "time_s": now, "next_hops": routes,
            "observations": {
                o.node_id: [{"neighbor": n.node_id, "etx": n.etx,
                             "incoming_prr": n.incoming_prr, "outgoing_prr": n.outgoing_prr}
                            for n in o.neighbors]
                for o in observations
            },
        })
        return decisions


class PacketTrace:
    def __init__(self, output):
        self.output = output
        self.attempted = set()
        self.delivered = set()
        self.rejected = set()
        self.ttl_expired = set()
        self.paths = {}
        self.looped = set()
        self.examples = {}
        self.omitted = 0

    def step(self, simulator):
        snapshot = simulator.get_snapshot()
        application_trace = snapshot.get("application_trace")
        if not isinstance(application_trace, dict):
            raise RuntimeError("Application trace unavailable. Rebuild manet-ipc before tracing.")
        self.omitted += application_trace["omitted"] + snapshot["omitted_transmission_events"]
        write_line(self.output, {
            "event": "installed_routes",
            "simulation_time_s": snapshot["simulation_time_s"],
            "routing_tables": snapshot["routing_tables"],
        })
        for event in application_trace["events"]:
            write_line(self.output, event)
            name = event["event"]
            if name in {"attempted", "delivered", "rejected", "ttl_expired"}:
                getattr(self, name).add(event["packet_id"])
        for event in snapshot["transmissions"]:
            if "packet_id" not in event:
                continue
            write_line(self.output, {"event": "mac_transmission", **event})
            if not event["success"]:
                continue
            packet_id = event["packet_id"]
            source, target = event["source"], event["target"]
            path = self.paths.get(packet_id)
            if not path or path[-1] != source:
                path = [source]
                self.paths[packet_id] = path
            if target in path:
                self.looped.add(packet_id)
                if len(self.examples) < 5 and packet_id not in self.examples:
                    self.examples[packet_id] = [*path, target]
            path.append(target)


def run_seed(seed, output):
    base = ScenarioService.load(SCENARIO).model_dump(mode="json")
    base["simulation"].update(algorithm_id="etx_routing", seed=seed)
    scenario = ScenarioConfig.model_validate(base)
    flow = scenario.traffic.flows[0]
    simulator = NS3Simulator(communication_range_m=80, trace_application_packets=True)
    with (output / f"decisions-{seed}.jsonl").open("w", encoding="utf-8") as decisions, (
        output / f"packets-{seed}.jsonl"
    ).open("w", encoding="utf-8") as packets:
        policy = RecordedETX(decisions, flow.start_time_s, flow.end_time_s)
        trace = PacketTrace(packets)
        metrics = ExperimentController(simulator, policy).run(scenario, on_step=trace.step)
    if trace.omitted or len(trace.attempted) != metrics.packets_sent:
        raise RuntimeError(f"Incomplete trace for seed {seed}")
    if len(trace.delivered) != metrics.packets_received:
        raise RuntimeError(f"Delivery trace and metrics disagree for seed {seed}")
    return {
        "seed": seed,
        "attempted": len(trace.attempted),
        "delivered": len(trace.delivered),
        "pdr_percent": metrics.pdr_percent,
        "rejected": len(trace.rejected),
        "pending": metrics.packets_pending,
        "acknowledged_loop_packets": len(trace.looped),
        "looped_and_delivered": len(trace.looped & trace.delivered),
        "looped_and_never_delivered": len(trace.looped - trace.delivered),
        "ttl_expired": len(trace.ttl_expired),
        "ttl_expired_after_observed_loop": len(trace.ttl_expired & trace.looped),
        "source_relay_cycle_decisions": policy.cycle_decisions,
        "traffic_window_decisions": policy.active_decisions,
        "relay_1_next_hop_counts": policy.relay_choices,
        "relay_1_backtracking_reasons": policy.backtracking_reasons,
        "loop_examples": trace.examples,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    results = []
    for seed in range(42, 47):
        row = run_seed(seed, args.output)
        results.append(row)
        print(json.dumps(row), flush=True)
    (args.output / "summary.json").write_text(json.dumps(results, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
