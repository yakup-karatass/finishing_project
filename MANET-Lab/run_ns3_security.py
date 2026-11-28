"""Controlled ns-3 forwarding-attack integration and accounting regression checks.

This is an isolated simulation, not a real-network traffic generator.
"""
import argparse
import json
import math
from pathlib import Path

from core.models.scenario import ScenarioConfig
from run_ns3_custom_routing import create_custom_scenario, advance_to, forward
from simulators.ns3.simulator import NS3Simulator


def create_security_scenario(kind="grayhole", probability=0.5, attackers=(1,),
                             mobility="static", attack_seed=123):
    data = create_custom_scenario().model_dump(mode="json")
    if kind == "none":
        attackers = ()
    for index, node in enumerate(data["nodes"]):
        node["position"] = dict(x=50 + 50 * index, y=100, z=0)
        node["role"] = ("malicious" if index in attackers else
                        "source" if index == 0 else
                        "destination" if index == 3 else "normal")
    data["name"] = f"Forwarding security: {kind} p={probability} {mobility}"
    data["attack"].update(attack_type=kind, malicious_node_ids=list(attackers),
                          start_time_s=10, end_time_s=20,
                          packet_drop_probability=probability, random_seed=attack_seed)
    data["mobility"].update(model=mobility, min_speed_mps=0.1, max_speed_mps=0.2,
                            area_width_m=500, area_height_m=500, pause_time_s=1)
    return ScenarioConfig.model_validate(data)


def check_accounting(simulator):
    stats = simulator.get_application_statistics()  # Validates all identities.
    metrics = simulator.get_metrics()
    assert stats["attempted_packets"] == metrics.packets_sent
    assert stats["delivered_packets"] == metrics.packets_received
    assert stats["confirmed_dropped_packets"] == metrics.packets_dropped
    assert stats["pending_packets"] == metrics.packets_pending
    assert metrics.packets_sent == metrics.packets_received + metrics.packets_dropped + metrics.packets_pending
    return stats


def run_case(kind, probability=0.5, attackers=(1,), mobility="static", attack_seed=123):
    simulator = NS3Simulator(communication_range_m=70)
    scenario = create_security_scenario(kind, probability, attackers, mobility, attack_seed)
    simulator.configure(scenario)
    try:
        simulator.start()
        advance_to(simulator, 4)
        simulator.apply_actions([forward(0, 3, 1), forward(1, 3, 2), forward(2, 3, 3)])
        phases = {}
        for label, time in (("before", 9.5), ("during_start", 10.5),
                            ("during_end", 19.5), ("after_start", 20.5), ("final", 30)):
            advance_to(simulator, time)
            app = check_accounting(simulator)
            security = simulator.get_security_statistics()
            snapshot = simulator.get_snapshot()
            phases[label] = dict(application=app, security=security.model_dump(),
                                 hello=snapshot["discovery_overhead"]["hello_packets_sent"],
                                 forwarding_evidence=snapshot.get("forwarding_evidence", []))
            assert security.active == (kind != "none" and 10 <= simulator.current_time_s < 20)
            for observation in simulator.get_observations():
                assert "security" not in observation.model_dump()
                assert all(neighbor.distance_m is None
                           for neighbor in observation.neighbors)
                if observation.node_id == 0 and observation.destination_id == 3:
                    relay = next((n for n in observation.neighbors if n.node_id == 1), None)
                    phases[label]["source_relay_trust"] = relay.trust_score if relay else None

        before, begin, end, after, final = (phases[key] for key in
            ("before", "during_start", "during_end", "after_start", "final"))
        assert before["application"]["delivered_packets"] > 20, "No delivery before attack"
        assert before["security"]["eligible_packets"] == 0, "Attack started early"
        assert final["application"]["delivered_packets"] - after["application"]["delivered_packets"] > 20, "Delivery did not recover"
        assert final["security"]["dropped_packets"] == after["security"]["dropped_packets"], "Attack continued after end"
        assert end["hello"] > begin["hello"], "HELLO stopped during attack"
        security = final["security"]
        if kind == "none":
            assert security["eligible_packets"] == security["dropped_packets"] == 0
            assert security["observed_drop_ratio"] is None
        else:
            n = security["eligible_packets"]
            assert n >= 100, "Insufficient eligible receptions; probability check would be meaningless"
            effective_p = 1.0 if kind == "blackhole" else probability
            ratio = security["observed_drop_ratio"]
            if effective_p in (0, 1):
                assert ratio == effective_p
            else:
                assert abs(ratio - effective_p) <= 5 * math.sqrt(effective_p * (1 - effective_p) / n) + 1 / n
            if effective_p == 1:
                assert end["application"]["delivered_packets"] == begin["application"]["delivered_packets"], "Blackhole delivered transit packets"
            assert final["application"]["security_dropped_packets"] == security["dropped_packets"]
        result = dict(case=scenario.name, attackers=list(scenario.attack.malicious_node_ids),
                      attack_seed=attack_seed, phases=phases,
                      pdr=simulator.get_metrics().pdr, mobility=simulator.get_mobility_configuration())
        print(f"[PASS] {result['case']} eligible={security['eligible_packets']} "
              f"dropped={security['dropped_packets']} ratio={security['observed_drop_ratio']} "
              f"pending={final['application']['pending_packets']}", flush=True)
        return result
    finally:
        simulator.stop()
        assert simulator.process is None and simulator.bridge is None, "Simulator resources not cleaned up"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, help="Save complete numeric phase results as JSON")
    args = parser.parse_args()
    results = [run_case("none"), run_case("blackhole")]
    gray = {}
    for probability in (0.0, 0.25, 0.5, 0.75, 1.0):
        gray[probability] = run_case("grayhole", probability)
        results.append(gray[probability])
    assert results[0]["phases"]["final"]["application"] == gray[0.0]["phases"]["final"]["application"], "p=0 differs from no-attack baseline"
    assert results[1]["phases"]["final"]["application"] == gray[1.0]["phases"]["final"]["application"], "p=1 differs from blackhole"
    repeated = run_case("grayhole", 0.5)
    assert repeated["phases"] == gray[0.5]["phases"], "Same seed did not reproduce full phase counters"
    results.append(repeated)
    results.append(run_case("grayhole", 0.5, attackers=(1, 2)))
    for model in ("random_waypoint", "random_walk", "gauss_markov"):
        results.append(run_case("grayhole", 0.5, mobility=model))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"ALL {len(results)} SECURITY INTEGRATION RUNS PASSED")


if __name__ == "__main__":
    main()
