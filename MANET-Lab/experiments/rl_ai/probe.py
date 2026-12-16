"""Wall time and sanity per node count: python probe.py policy n [n ...]"""
import multiprocessing as mp
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.rl_ai import env, policies as P


def f(job):
    kind, n, att = job
    w = P.init_params(kind, 0) if kind in ("rl", "ai") else None
    r, _ = env.episode(env.scenario(n, 1, attack=att), 100, P.Policy(kind, w))
    return kind, n, att, {k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()}


if __name__ == "__main__":
    jobs = [(k, int(n), a) for n in sys.argv[2:] for k in sys.argv[1].split(",") for a in ("blackhole",)]
    with mp.get_context("fork").Pool(10, maxtasksperchild=1) as p:
        for r in p.imap_unordered(f, jobs):
            print(r, flush=True)
