"""Our methods under the published setup of Yazdanypoor et al. 2024 (10.3390/app14177982). PLAN.md "Değişiklik 5".

python makale2024.py run --models DIR --out FILE --until HH:MM [--layouts 12] [--first 501] [--budget 6.2]
python makale2024.py analyze FILE [--json OUT]

Stated in the paper: 50-100 nodes placed at random in 1000 x 1000 m, random waypoint 1-20 m/s, CBR 512 bytes every 0.1 s
between random pairs, 5/10/20 % attackers, black hole drops everything, PDR = delivered / sent.
Not stated, so assumed here: 250 m range, 5 flows, grey hole drops 50 %, attack lasts as long as the traffic.
The radio model is calibrated for 80 m, so lengths and speeds are multiplied by 80/250. Hop counts and link
lifetimes stay the same. Traffic lasts 60 s instead of 1000 s.
"""
import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

SCALE = 80 / 250
SIDE, SPEED = 1000 * SCALE, (1 * SCALE, 20 * SCALE)
RATE = 512 * 8 / .1 / 1000  # kbps
FLOWS, WARM, STOP, DUR = 5, 12.0, 72.0, 74.0
SIZES = (50, 75, 100)  # one size per layout, in turn
SHARES = (.05, .10, .20)
CASES = {"yok": {}, **{f"{k}{round(100 * s)}": dict(attack=a, share=s) for k, a in (("bh", "blackhole"), ("gh", "grayhole")) for s in SHARES}}
POLICIES = ("fz", "rl@1", "ai@1", "aodv")
PAPER = {"bh": dict(hibrit=88, dsr=78, watchdog=72), "gh": dict(hibrit=87, dsr=79, watchdog=75), "yok": dict(hibrit=97, dsr=93, watchdog=91)}


def scenario(n, topo, *, attack="none", share=0.0, energy=None, range_m=250.0):
    """Uniform random nodes and random pairs. Nothing is filtered: pairs may be neighbours, cut off, or have no honest path.
    Positions and flows depend only on (n, topo); smaller attacker sets are subsets of the larger ones."""
    from experiments.rl_ai import env
    scale = 80 / range_m; side = 1000 * scale
    d = json.loads(env.generate(node_count=n, seed=topo, range_m=80, spacing_fraction=.5, mobility=env.MobilityType.RANDOM_WAYPOINT,
                                max_speed=20 * scale, rate_kbps=RATE, flow_count=1, duration=DUR, attack=env.AttackType.NONE,
                                attacker_fraction=0, background_kbps=0).model_dump_json())
    rng = random.Random(topo * 7919 + n)
    for v in d["nodes"]:
        v["position"].update(x=rng.uniform(0, side), y=rng.uniform(0, side))
    ends = rng.sample(range(n), 2 * FLOWS); pairs = list(zip(ends[::2], ends[1::2]))
    order = [v for v in range(n) if v not in ends]; rng.shuffle(order)
    bad = sorted(order[:round(share * n)]) if attack != "none" else []
    d["mobility"].update(area_width_m=side, area_height_m=side, min_speed_mps=1 * scale, max_speed_mps=20 * scale)
    d["attack"].update(start_time_s=WARM, end_time_s=STOP)
    if bad:
        d["attack"].update(attack_type=attack, malicious_node_ids=bad, packet_drop_probability=1.0 if attack == "blackhole" else .5)
    role = {v: "source" for v, _ in pairs} | {v: "destination" for _, v in pairs} | {v: "malicious" for v in bad}
    for v in d["nodes"]:
        v["role"] = role.get(v["node_id"], "normal")
    base = d["traffic"]["flows"][0]
    d["traffic"]["flows"] = [{**base, "flow_id": i, "source_id": s, "destination_id": t, "start_time_s": WARM, "end_time_s": STOP}
                             for i, (s, t) in enumerate(pairs)]
    d["network"].update(static_arp=True, energy_initial_j=energy)
    d["simulation"]["algorithm_id"] = "random_routing"
    return d


def jobs(layouts, first, policies):
    for i in range(layouts):
        n = SIZES[i % len(SIZES)]; t = first + i
        for case, opt in CASES.items():
            for p in policies:
                if p == "aodv" and n == 100:  # one such run needs more than the 8 GB available; AODV is only a reference
                    continue
                yield dict(exp="makale2024", case=case, n=n, attack=opt.get("attack", "none"), topo=t, seed=t, policy=p,
                           opt={"energy": 5000.0, **opt}, lag=0.0)


def run(job):
    from experiments.rl_ai import aodv_attack, env, suites
    from simulators.ns3 import simulator
    bridge = simulator.SocketBridge
    simulator.SocketBridge = lambda timeout_s: bridge(timeout_s=600)  # dense networks need more than 30 s wall time for some steps
    import resource
    env.scenario = scenario  # both runners below build their scenario through this name; each job has its own process
    row, _ = (aodv_attack if job["policy"] == "aodv" and job["attack"] != "none" else suites).run(job)
    row["mem_mb"] = round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024)
    return row


def need(job):
    """Expected peak memory in GB (Python + simulator). Measured peaks with 75 nodes: AODV 2.1, ours 0.9; with 100 nodes: ours 1.3; Python adds 0.13."""
    return {"aodv": {50: 1.0, 75: 2.4}}.get(job["policy"], {50: .6, 75: 1.1, 100: 1.5})[job["n"]]


def schedule(todo, out, end, budget, workers=11, block=3):
    """Start jobs while their expected memory fits the budget, largest first inside a block of layouts.
    A block is finished before the next one starts, so a stop leaves complete layouts behind."""
    from experiments.rl_ai.evaluate import KEYS, completed
    import multiprocessing as mp
    import time
    done = completed(out); todo = [j for j in todo if tuple(j[k] for k in KEYS) not in done]
    print(len(todo), "jobs,", len(done), "done before", flush=True)
    layouts = sorted({j["topo"] for j in todo}); count = errors = 0
    with mp.get_context("fork").Pool(workers, maxtasksperchild=1) as pool, out.open("a", buffering=1) as f:
        while layouts and time.time() < end:
            first = layouts[0]; group = {t for t in layouts if (t - 501) // block == (first - 501) // block}
            wait = sorted((j for j in todo if j["topo"] in group), key=need, reverse=True); active = []
            while (wait or active) and time.time() < end:
                for j in wait.copy():
                    if len(active) < workers and (not active or sum(need(a) for a, _ in active) + need(j) <= budget):
                        active.append((j, pool.apply_async(run, (j,)))); wait.remove(j)
                for j, res in active.copy():
                    if res.ready():
                        active.remove((j, res)); count += 1
                        try:
                            row = res.get()
                        except Exception as e:
                            row = {k: j[k] for k in KEYS} | dict(error=repr(e)[:300])
                        errors += "error" in row; f.write(json.dumps(row) + "\n")
                        if count % 10 == 0:
                            print(time.strftime("%H:%M"), count, "finished", errors, "errors", flush=True)
                time.sleep(.5)
            if wait or active:
                break
            layouts = [t for t in layouts if t not in group]
            print("BLOCK", min(group), "done", time.strftime("%H:%M"), flush=True)
        print("END", time.strftime("%H:%M"), "finished", count, "errors", errors, flush=True)
        pool.terminate()


def analyze(rows, draws=10000, policies=POLICIES):
    """Mean PDR per attack type over attacker shares, with a layout-clustered 95 % bootstrap interval.
    A layout counts only when every planned run of it finished, so a policy that always fails cannot vanish unnoticed.
    AODV was not run with 100 nodes; its means and differences use the 50 and 75 node layouts."""
    rows = [r for r in rows if "error" not in r and r["sent"] and r["policy"] in policies]
    cell = {(r["policy"], r["case"], r["topo"]): r for r in rows}; size = {r["topo"]: r["n"] for r in rows}
    planned = {t: [p for p in policies if p != "aodv" or size[t] < 100] for t in size}
    topos = sorted(t for t in size if all((p, c, t) in cell for p in planned[t] for c in CASES))
    used = {p: [t for t in topos if p in planned[t]] for p in policies}

    def stat(v):
        v = np.asarray(v, float); pick = np.random.default_rng(42).integers(0, len(v), (draws, len(v))); s = v[pick].mean(1)
        return dict(value=float(v.mean()), low=float(np.percentile(s, 2.5)), high=float(np.percentile(s, 97.5)), layouts=len(v))

    def per_layout(p, cases, ts):
        return [np.mean([cell[p, c, t]["pdr"] for c in cases]) for t in ts]
    groups = {"bh": [c for c in CASES if c.startswith("bh")], "gh": [c for c in CASES if c.startswith("gh")], "yok": ["yok"]}
    out = dict(layouts=topos, sizes=[size[t] for t in topos], rows=len(rows), complete=len(topos), paper=PAPER, pdr={}, small={}, delay={}, shares={}, hops={}, diff={})
    for p in policies:
        ts = used[p]
        if not ts:
            continue
        out["pdr"][p] = {g: stat(per_layout(p, c, ts)) for g, c in groups.items()}
        small = [t for t in ts if size[t] < 100]
        if small:
            out["small"][p] = {g: stat(per_layout(p, c, small)) for g, c in groups.items()}
        out["shares"][p] = {c: stat(per_layout(p, [c], ts)) for c in CASES}
        delays = {g: [cell[p, c, t]["delay"] for c in cs for t in ts if cell[p, c, t]["delay"] is not None] for g, cs in groups.items()}
        out["delay"][p] = {g: float(np.median(v)) if v else None for g, v in delays.items()}
        hops = [cell[p, c, t]["path_len"] for c in CASES for t in ts if cell[p, c, t].get("path_len")]
        out["hops"][p] = float(np.mean(hops)) if hops else None
    for a in policies:
        for b in policies:
            ts = [t for t in used[a] if t in used[b]]
            if a != b and ts:
                out["diff"][f"{a} - {b}"] = {g: stat(np.subtract(per_layout(a, c, ts), per_layout(b, c, ts))) for g, c in groups.items()}
    return out


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="mode", required=True)
    r = sub.add_parser("run"); r.add_argument("--models", type=Path, required=True); r.add_argument("--out", type=Path, required=True)
    r.add_argument("--until", required=True); r.add_argument("--layouts", type=int, default=12); r.add_argument("--first", type=int, default=501)
    r.add_argument("--budget", type=float, default=6.2, help="GB for all running jobs"); r.add_argument("--policies", default=",".join(POLICIES)); r.add_argument("--cases")
    a = sub.add_parser("analyze"); a.add_argument("file", type=Path); a.add_argument("--json", type=Path)
    o = ap.parse_args()
    if o.mode == "run":
        from experiments.rl_ai.train import deadline
        todo = [j | {"models": str(o.models)} for j in jobs(o.layouts, o.first, o.policies.split(",")) if not o.cases or j["case"] in o.cases.split(",")]
        schedule(todo, o.out, deadline(o.until), o.budget)
        return
    text = json.dumps(analyze(map(json.loads, o.file.open(encoding="utf8"))), ensure_ascii=False, indent=1)
    if o.json:
        o.json.write_text(text, encoding="utf8")
    print(text)


if __name__ == "__main__":
    main()
