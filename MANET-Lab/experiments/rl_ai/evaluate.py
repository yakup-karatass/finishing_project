"""Paired, deadline-aware evaluation. Every policy runs on the same topology, attackers, flows and seed.

python evaluate.py --weights DIR --out runs.jsonl --until 07:50 --workers 11 [--sizes 50,100,200,400] [--topos 20]
Jobs are ordered by topology block, so stopping at the deadline only costs the last topologies.
A job starts only if its estimated time fits before the deadline. Finished rows are skipped on restart.
"""
import argparse
import json
import multiprocessing as mp
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.rl_ai import env, policies as P  # noqa: E402
from experiments.rl_ai.train import deadline  # noqa: E402

SEC_PER_NODE = 2.2  # measured about 2.1 s per node with 11 workers on 12 threads
ROBUST = {"hareketli": dict(attack="blackhole", speed=3.0), "grayhole_p25": dict(attack="grayhole", drop=.25),
          "yuk400": dict(attack="blackhole", rate=400)}
POLICIES = ("fz", "fw", "fm", "rl", "ai")
KEYS = ("exp", "case", "n", "attack", "topo", "seed", "policy")


def jobs(sizes, topos):
    for t in range(1, topos + 1):
        block = []
        for n in sizes:
            for attack in ("blackhole", "grayhole") + (("none",) if t % 2 else ()):  # attack-free runs on every other topology
                for p in POLICIES:
                    block.append(dict(exp="scale", case="sabit", n=n, attack=attack, topo=t, seed=100 + t, policy=p, opt=dict(attack=attack)))
        for case, opt in ROBUST.items():
            for p in POLICIES:
                block.append(dict(exp="robust", case=case, n=min(sizes), attack=opt["attack"], topo=t, seed=100 + t, policy=p, opt=opt))
        yield from sorted(block, key=lambda j: -j["n"])


def run(job):
    kind, log = job["policy"].removesuffix("0"), []  # "rl0"/"ai0" = same network before training
    row = {k: job[k] for k in KEYS}
    try:
        sc = env.scenario(job["n"], job["topo"], **job["opt"])
        weights = P.init_params(kind, 0) if job["policy"].endswith("0") else dict(np.load(Path(job["weights"]) / kind / "best.npz")) if kind in ("rl", "ai") else None
        r, _ = env.episode(sc, job["seed"], P.Policy(kind, weights), log=log)
    except Exception as e:
        r = dict(error=repr(e)[:300])
    return row | r, log


def completed(out):
    """Read successful job keys and isolate an unterminated line before appending."""
    done = set()
    if out.exists():
        line = b""
        with out.open("rb") as f:
            for line in f:
                try:
                    row = json.loads(line)
                    if isinstance(row, dict) and "error" not in row and row.get("pdr") is not None:
                        done.add(tuple(row[k] for k in KEYS))
                except (ValueError, KeyError, TypeError):
                    continue
        if line and not line.endswith(b"\n"):
            with out.open("ab") as f:
                f.write(b"\n")
    return done


def schedule(run, todo, out, workers, end, estimate=lambda j: SEC_PER_NODE * j["n"]):
    """Run jobs in order, append rows, never start one that cannot finish before `end`."""
    done = completed(out)
    todo = [j for j in todo if tuple(j.get(k) for k in KEYS) not in done]
    print(len(todo), "jobs,", len(done), "done before", flush=True)
    if not todo or time.time() >= end:
        return
    active, skipped, finished, errors = [], 0, 0, 0
    context = mp.get_context("spawn" if sys.platform == "win32" else "fork")
    with context.Pool(workers, maxtasksperchild=1) as pool, out.open("a", buffering=1) as f, out.with_name("ai_yorum.log").open("a", buffering=1, encoding="utf-8") as notes:
        while todo or active:
            while todo and len(active) < workers and time.time() < end:
                j = todo.pop(0)
                if time.time() + estimate(j) > end:
                    skipped += 1; continue
                active.append((j, pool.apply_async(run, (j,))))
            # Poll once more at the cutoff before terminating unfinished workers.
            for j, res in active.copy():
                if not res.ready():
                    continue
                active.remove((j, res))
                try:
                    row, log = res.get()
                except Exception as e:
                    row, log = {k: j.get(k) for k in KEYS}, []
                    row["error"] = repr(e)[:300]
                finished += 1; errors += "error" in row
                f.write(json.dumps(row) + "\n")
                if log:
                    notes.write(f"# n={row['n']} {row['case']} {row['attack']} topo={row['topo']}\n" + "\n".join(log[:25]) + "\n")
                if finished % 25 == 0:
                    print(time.strftime("%H:%M"), finished, "finished", errors, "errors", flush=True)
            remaining = end - time.time()
            if remaining <= 0:
                break
            if active and (not todo or len(active) == workers):
                time.sleep(min(.5, remaining))
        print("END", time.strftime("%H:%M"), "finished", finished, "errors", errors, "not started", skipped + len(todo), "cut", len(active), flush=True)
        pool.terminate()



def todo_all(a):
    return [j | {"weights": a.weights} for j in jobs([int(x) for x in a.sizes.split(",")], a.topos)]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--weights", required=True); ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--until", required=True); ap.add_argument("--workers", type=int, default=11)
    ap.add_argument("--sizes", default="50,100,200,400"); ap.add_argument("--topos", type=int, default=20)
    ap.add_argument("--control", help="run only this untrained control (rl0 or ai0), attack cases of the scale experiment")
    a = ap.parse_args(); end = deadline(a.until)
    todo = todo_all(a)
    if a.control:
        todo = [j | {"policy": a.control} for j in todo if j["policy"] == "fz" and j["exp"] == "scale" and j["attack"] != "none"]
    schedule(run, todo, a.out, a.workers, end)


if __name__ == "__main__":
    main()
