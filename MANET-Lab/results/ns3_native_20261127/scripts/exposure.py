"""Attack exposure: does a policy send traffic through the attacker, and does
trust make it stop? Records attacker-eligible / dropped packets (operator
truth, never shown to the policy) and how often the attacker was chosen
before, during and after the attack window."""
import argparse, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from algorithms.team_fmappo import FuzzyMappoAlgorithm, FuzzyOnlyAlgorithm, MappoV1Algorithm, _TeamPolicy  # noqa
from core.models.scenario import ScenarioConfig  # noqa
from simulators.ns3.simulator import NS3Simulator  # noqa


class ProgressOnly(_TeamPolicy):
    """Ablation: same candidate filter, ignores trust/fuzzy (lowest node ID tie-break)."""
    algorithm_id = "progress_only"
    name = "Progress-only (no trust)"

    def policy_choice(self, obs, cands):
        return min(cands, key=lambda f: (-f["progress"], f["node_id"]))["node_id"], 1

    def fuzzy_choice(self, cands):
        return min(cands, key=lambda f: (-f["progress"], f["node_id"]))["node_id"], 1


from core.services.algorithm_factory import AlgorithmFactory  # noqa
POL = {"progress_only": ProgressOnly, "team_fuzzy_only": FuzzyOnlyAlgorithm, "team_mappo_v1": MappoV1Algorithm,
       "team_fmappo": FuzzyMappoAlgorithm}

for _c in POL.values():
    AlgorithmFactory.register_external(_c)


def run(path, alg, seed):
    data = json.loads(Path(path).read_text())
    data["simulation"].update(seed=seed, algorithm_id=alg)
    sc = ScenarioConfig.model_validate(data)
    bad = set(sc.attack.malicious_node_ids); t0 = sc.attack.start_time_s; t1 = sc.attack.end_time_s or sc.simulation.duration_s
    sim = NS3Simulator(communication_range_m=80, shared_application_traffic=True, destination_progress=True)
    pol = POL[alg](); pol.initialize({"simulator_id": "ns3"}); pol.reset()
    sim.configure(sc); sim.start()
    chosen = {"before": [0, 0], "during": [0, 0], "after": [0, 0]}
    try:
        while not sim.is_finished() and sim.current_time_s < sc.simulation.duration_s - 1e-9:
            obs = sim.get_observations(); acts = [pol.decide(o) for o in obs]
            now = sim.current_time_s
            ph = "before" if now < t0 else ("during" if now < t1 else "after")
            for o, a in zip(obs, acts):
                if any(n.node_id in bad for n in o.neighbors) and o.node_id not in bad:
                    chosen[ph][1] += 1
                    chosen[ph][0] += a.routing.next_hop_id in bad
            sim.apply_actions(acts)
            sim.advance(min(.1, sc.simulation.duration_s - sim.current_time_s))
        sec = sim.get_security_statistics(); m = sim.get_metrics()
    finally:
        sim.stop()
    return dict(scenario=Path(path).stem, algorithm=alg, seed=seed, pdr=m.pdr, eligible=sec.eligible_packets if sec else None,
                dropped=sec.dropped_packets if sec else None,
                attacker_choice_rate={k: (v[0] / v[1] if v[1] else None) for k, v in chosen.items()},
                decisions_next_to_attacker={k: v[1] for k, v in chosen.items()})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("scenarios", nargs="+")
    ap.add_argument("--seeds", nargs="+", type=int, default=[42])
    ap.add_argument("--algorithms", nargs="+", default=list(POL))
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    for s in a.scenarios:
        for alg in a.algorithms:
            for seed in a.seeds:
                r = run(s, alg, seed)
                with a.out.open("a") as f:
                    f.write(json.dumps(r) + "\n")
                print(json.dumps(r), flush=True)
