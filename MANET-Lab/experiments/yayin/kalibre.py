"""What does forwarding evidence look like for honest and attacking neighbours? Routes follow true drop rates, so the
evidence is not disturbed by a bad estimator. Labels are for calibration and scoring only. Writes one npz per run."""
import sys
from multiprocessing import get_context
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.rl_ai import env  # noqa: E402
from experiments.rl_ai.suites import STAB  # noqa: E402
from experiments.yayin.tavan import make  # noqa: E402

OUT = Path.home() / "yayin/kanit"


def one(job):
    case, topo, name = job
    sc = env.scenario(50, topo, energy=2000.0, **STAB[case]); pol = make(name, sc, None); bad = set(sc["attack"].get("malicious_node_ids", []))
    on, off = sc["attack"]["start_time_s"], sc["attack"]["end_time_s"]
    if name == "febO":  # send some traffic through attackers as well: half of the true risk
        pol.truth = {}
    rec = []

    def trace(now, out, p):
        for (a, t), info in out.items():
            for i, row in zip(info["ids"], info["x"]):
                e = p.ev[a, i]
                if e.new[0] + e.new[1] > 1e-6:
                    rec.append((now, a, i, on <= now < off and i in bad, *e.new, *row[:5], info["obs"].queue_length, i == t, a in bad))
    pol.trace = trace
    r, _ = env.episode(sc, topo, pol)
    OUT.mkdir(exist_ok=True); np.savez(OUT / f"{name}_{case}_{topo}.npz", rec=np.array(rec, float))
    return case, topo, r.get("error"), r.get("apdr")


if __name__ == "__main__":
    jobs = [(c, t, "febO") for t in (611, 612, 613, 614) for c in ("sabit_bh", "sabit_gh25", "hareketli3_gh50" if "hareketli3_gh50" in STAB else "hareketli3_bh")]
    with get_context("fork").Pool(8, maxtasksperchild=1) as pool:
        for r in pool.imap_unordered(one, jobs):
            print(*r, flush=True)
