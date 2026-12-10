"""P05 / P06 / P07 probe: one ns-3 run with a team policy, instrumented.

Measures (per run):
  * IPC latency of get_observations, apply_actions (ACTION/ACK) and advance (STEP/STATE)
  * policy decision time per agent decision
  * HELLO control load (packets and payload bytes per node per second)
  * process CPU time and peak RSS of the Python controller and ns-3 child
  * trust / fuzzy-risk samples for honest and malicious neighbours (truth from the
    scenario file is used ONLY for scoring, never given to the policy)
"""
import argparse, json, sys, time
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from algorithms.team_fmappo import FuzzyMappoAlgorithm, neighbor_features  # noqa: E402
from core.models.scenario import ScenarioConfig  # noqa: E402
from simulators.ns3.simulator import NS3Simulator  # noqa: E402


from core.services.algorithm_factory import AlgorithmFactory  # noqa: E402
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scenario", type=Path)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--range-m", type=float, default=80)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    AlgorithmFactory.register_external(FuzzyMappoAlgorithm)
    data = json.loads(a.scenario.read_text())
    data["simulation"].update(seed=a.seed, algorithm_id="team_fmappo")
    scenario = ScenarioConfig.model_validate(data)
    malicious = set(scenario.attack.malicious_node_ids)
    t_on, t_off = scenario.attack.start_time_s, scenario.attack.end_time_s or scenario.simulation.duration_s

    sim = NS3Simulator(communication_range_m=a.range_m, shared_application_traffic=True, destination_progress=True)
    pol = FuzzyMappoAlgorithm(); pol.initialize({"simulator_id": "ns3"}); pol.reset()
    sim.configure(scenario)
    me = psutil.Process()
    lat = {"observe": [], "action": [], "step": [], "decide": []}
    samples = []
    t_start = time.perf_counter(); cpu0 = me.cpu_times()
    sim.start()
    child = None
    peak_child = 0
    next_sample = 1.0
    try:
        while not sim.is_finished() and sim.current_time_s < scenario.simulation.duration_s - 1e-9:
            t0 = time.perf_counter(); obs = sim.get_observations(); lat["observe"].append(time.perf_counter() - t0)
            acts = []
            for o in obs:
                t0 = time.perf_counter(); acts.append(pol.decide(o)); lat["decide"].append(time.perf_counter() - t0)
            t0 = time.perf_counter(); sim.apply_actions(acts); lat["action"].append(time.perf_counter() - t0)
            dt = min(scenario.simulation.decision_interval_s, scenario.simulation.duration_s - sim.current_time_s)
            t0 = time.perf_counter(); sim.advance(dt); lat["step"].append(time.perf_counter() - t0)
            if child is None and sim.process is not None:
                child = psutil.Process(sim.process.pid)
            if child is not None:
                try:
                    peak_child = max(peak_child, sum(p.memory_info().rss for p in [child, *child.children(recursive=True)]))
                except psutil.Error:
                    pass
            now = sim.current_time_s
            if now + 1e-9 >= next_sample:
                next_sample += 1.0
                attack_active = bool(malicious) and t_on <= now < t_off
                seen = set()
                for o in obs:
                    for n in o.neighbors:
                        key = (o.node_id, n.node_id)
                        if key in seen or n.trust_score is None:
                            continue
                        seen.add(key)
                        f = neighbor_features(o, n, 100)
                        samples.append(dict(t=round(now, 1), observer=o.node_id, neighbor=n.node_id,
                                            malicious=n.node_id in malicious, attack_active=attack_active,
                                            trust=n.trust_score, confidence=n.trust_confidence, risk=f["risk"]))
        snap = sim.get_snapshot()
        metrics = sim.get_metrics()
    finally:
        sim.stop()
    wall = time.perf_counter() - t_start
    cpu = me.cpu_times()
    hello = snap.get("discovery_overhead", {})
    dur = scenario.simulation.duration_s
    n = scenario.node_count
    import statistics as st
    summ = lambda v: dict(mean_ms=1000 * st.mean(v), p95_ms=1000 * sorted(v)[int(.95 * (len(v) - 1))], max_ms=1000 * max(v), count=len(v))
    out = dict(scenario=scenario.name, file=a.scenario.name, seed=a.seed, nodes=n, wall_s=wall,
               controller_cpu_s=(cpu.user - cpu0.user) + (cpu.system - cpu0.system),
               controller_peak_rss_mb=me.memory_info().rss / 2**20, ns3_peak_rss_mb=peak_child / 2**20,
               latency={k: summ(v) for k, v in lat.items() if v},
               hello_packets=hello.get("hello_packets_sent"), hello_bytes=hello.get("hello_payload_bytes_sent"),
               hello_packets_per_node_s=(hello.get("hello_packets_sent") or 0) / n / dur,
               hello_bytes_per_node_s=(hello.get("hello_payload_bytes_sent") or 0) / n / dur,
               pdr=metrics.pdr, packets_sent=metrics.packets_sent, decisions=pol.decisions, fallbacks=pol.fallbacks,
               samples=samples)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("a", encoding="utf-8") as f:
        f.write(json.dumps(out) + "\n")
    print(f"{scenario.name} seed={a.seed} nodes={n} wall={wall:.1f}s step_p95={out['latency']['step']['p95_ms']:.2f}ms "
          f"decide_mean={out['latency']['decide']['mean_ms']:.3f}ms hello/node/s={out['hello_packets_per_node_s']:.2f} "
          f"samples={len(samples)} pdr={metrics.pdr}")


if __name__ == "__main__":
    main()
