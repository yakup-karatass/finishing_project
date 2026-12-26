"""Scenario generation and one ns-3.47 episode. Attack labels are used for
scoring and for centralised training targets, never as a policy input."""
from __future__ import annotations

import json
import math
import random
import sys
import time
from collections import deque
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from core.models.action import AlgorithmAction, RoutingAction, RoutingDecision  # noqa: E402
from core.models.attack import AttackType  # noqa: E402
from core.models.mobility import MobilityType  # noqa: E402
from core.models.scenario import ScenarioConfig  # noqa: E402
from generate_benchmark_scenario import generate  # noqa: E402
import simulators.ns3.socket_bridge as _sb  # noqa: E402
from simulators.ns3.observation_builder import NS3ObservationBuilder  # noqa: E402
from simulators.ns3.simulator import NS3Simulator  # noqa: E402
from experiments.rl_ai import policies as P  # noqa: E402

for _c in list(vars(_sb).values()):
    if hasattr(_c, "MAX_MESSAGE_SIZE"):
        _c.MAX_MESSAGE_SIZE = 64 * 1024 * 1024
EXE = Path.home() / "tools/ns-3.47/build/scratch/manetlab/ns3.47-manet-ipc-default"
EXE_LONG = Path.home() / "tools/ns-3.47/build/scratch/manetlong/ns3.47-manet-ipc-default"  # 64-node paths, 40 s route age
RANGE = 80


def _bfs(adj, start, banned=()):
    dist, todo = {start: 0}, deque([start])
    while todo:
        a = todo.popleft()
        for b in adj[a]:
            if b not in dist and b not in banned:
                dist[b] = dist[a] + 1; todo.append(b)
    return dist


def scenario(n, topo, *, attack="none", drop=.5, frac=.2, flows=3, rate=100, speed=0.0, spacing=.5,
             hops=(4, 8), warm=12.0, on=18.0, off=34.0, stop=38.0, dur=40.0,
             corner=False, energy=None):
    """Jittered grid. Flow endpoints are 4-8 hops apart because ns-3 route adverts stop at 16 path
    nodes and expire after 12 s. Attackers are redrawn until every flow keeps an honest path."""
    d = json.loads(generate(node_count=n, seed=topo, range_m=RANGE, spacing_fraction=spacing,
                            mobility=MobilityType.RANDOM_WAYPOINT if speed else MobilityType.STATIC, max_speed=speed or 2,
                            rate_kbps=rate, flow_count=1, duration=dur, attack=AttackType.NONE, attacker_fraction=0,
                            background_kbps=0).model_dump_json())
    rng = random.Random(topo * 7919 + n)
    pos = {v["node_id"]: (v["position"]["x"], v["position"]["y"]) for v in d["nodes"]}
    adj = {a: [b for b in pos if b != a and (pos[a][0] - pos[b][0]) ** 2 + (pos[a][1] - pos[b][1]) ** 2 <= (.97 * RANGE) ** 2] for a in pos}
    pairs, used = [], set()
    if corner:  # edge-to-edge flows on both diagonals
        c = math.ceil(math.sqrt(n)); last = n - 1 - (n - 1) % c
        pairs = [(0, n - 1), (c - 1, last)][:flows]; used = {v for p in pairs for v in p}; flows = 0
    for _ in range(5000 if flows else 0):
        s = rng.randrange(n)
        if s in used:
            continue
        far = [t for t, h in _bfs(adj, s).items() if hops[0] <= h <= hops[1] and t not in used]
        if far:
            t = rng.choice(far); pairs.append((s, t)); used |= {s, t}
        if len(pairs) == flows:
            break
    if len(pairs) < flows:
        raise ValueError("No endpoint pairs in the hop range")
    bad = []
    # Keep attack-free control series aligned with their paired attack runs.
    d["attack"].update(start_time_s=on, end_time_s=off)
    if attack != "none":
        free = [v for v in pos if v not in used]
        count = max(1, round(frac * n))
        for _ in range(3000):
            bad = sorted(rng.sample(free, count))
            if all(t in _bfs(adj, s, set(bad)) for s, t in pairs):
                break
        else:
            raise ValueError("No attacker placement keeps an honest path")
        d["attack"] = {"attack_type": attack, "malicious_node_ids": bad, "start_time_s": on, "end_time_s": off,
                       "packet_drop_probability": 1.0 if attack == "blackhole" else drop}
    src, dst = {s for s, _ in pairs}, {t for _, t in pairs}
    for v in d["nodes"]:
        i = v["node_id"]
        v["role"] = "source" if i in src else "destination" if i in dst else "malicious" if i in bad else "normal"
    base = d["traffic"]["flows"][0]
    d["traffic"]["flows"] = [{**base, "flow_id": i, "source_id": s, "destination_id": t, "start_time_s": warm, "end_time_s": stop}
                             for i, (s, t) in enumerate(pairs)]
    d["network"]["static_arp"] = True
    d["network"]["energy_initial_j"] = energy
    d["long"] = corner
    d["simulation"]["algorithm_id"] = "random_routing"
    return d


def walk(decisions, s, t):
    """Follow current next hops from the source. Returns (node list, reached)."""
    path, seen, a = [], set(), s
    while a != t and a is not None and a not in seen:
        seen.add(a); path.append(a)
        info = decisions.get((a, t))
        a = info["hop"] if info else None
    return path, a == t


class Reaction:
    """How fast a policy notices and leaves attackers. Labels are used for scoring only."""

    def __init__(self, bad, flows, on, off):
        self.bad, self.on, self.off = bad, on, off
        self.flow = {f: dict(hit=None, esc=None, clean=None, inside=False, entries=0, exposed=0.0) for f in flows}
        self.pair, self.honest = {}, {}
        self.observers = set()

    def step(self, now, dt, dec, flag):
        dt = min(dt, self.off - now)
        if now < self.on or dt <= 0:
            return
        for f, s in self.flow.items():
            path, ok = walk(dec, *f)
            for v in path:
                info = dec.get((v, f[1]))
                if not info or f[1] in info["ids"] or info["hop"] not in info["ids"] or v in self.bad:
                    continue
                key = (v, info["hop"])
                if info["hop"] in self.bad:
                    self.pair.setdefault(key, [now, None])
                    self.observers.add((v, f[1]))
                else:
                    flagged = bool(flag(info)[info["ids"].index(info["hop"])])
                    self.honest[key] = self.honest.get(key, False) or flagged
            inside = bool(self.bad & set(path))
            if inside:
                s["exposed"] += dt; s["clean"] = None
                if s["hit"] is None:
                    s["hit"] = now
                s["entries"] += not s["inside"]
            elif s["hit"] is not None and s["esc"] is None:
                s["clean"] = (now if s["clean"] is None else s["clean"]) if ok else None
                if s["clean"] is not None and now + dt - s["clean"] >= 1 - 1e-9:  # one clean second in a row
                    s["esc"] = s["clean"] - s["hit"]
            s["inside"] = inside
        # Follow previously used attacker links even after the observer leaves the path.
        for v, t in self.observers:
            info = dec.get((v, t))
            if info and info["ids"]:
                for n, hot in zip(info["ids"], flag(info)):
                    p = self.pair.get((v, n))
                    if hot and p and p[1] is None:
                        p[1] = now

    def result(self):
        hit = [s for s in self.flow.values() if s["hit"] is not None]
        return dict(flows_hit=len(hit), esc=[None if s["esc"] is None else round(s["esc"], 2) for s in hit], esc_max=[round(self.off - s["hit"], 2) for s in hit],
                    entries=[s["entries"] for s in hit], exposed=[round(s["exposed"], 2) for s in hit],
                    pairs=len(self.pair), pair_lat=[round(b - a, 2) for a, b in self.pair.values() if b is not None],
                    honest=len(self.honest), honest_flagged=sum(self.honest.values()))


def sim_metrics(sim):
    """Raw simulator metrics (delay histograms); empty for simulators without them, such as test doubles."""
    return getattr(getattr(sim, "state", None), "metrics", None) or {}


def delay_stats(hist, end, mark, m):
    """Delay percentiles and on-time delivery (share of sent packets that arrived within 50/100/150 ms), in the attack
    window when there is one, else over the whole run. Empty when the simulator has no delay histogram."""
    if not end:
        return {}
    sent = m.packets_sent
    if "on" in mark and hist.get("on"):
        stop = hist.get("off", end)
        end = [b - a for a, b in zip(hist["on"], stop)]
        sent = mark.get("off", (m.packets_sent,))[0] - mark["on"][0]
    n = sum(end)
    if not n:
        return dict(d50=None, d95=None, ot50=0.0, ot100=0.0, ot150=0.0)
    cum = np.cumsum(end)
    pct = lambda q: 5.0 * (int(np.searchsorted(cum, q * n)) + 1)  # upper edge of the bin
    return dict(d50=pct(.5), d95=pct(.95), **{f"ot{x}": 100 * float(cum[x // 5 - 1]) / max(1, sent) for x in (50, 100, 150)})


def network_stats(o, dur, recv, series, first, met, hist_end):
    """Network-wide metrics from the KURT_OLCU=1 build (empty dict without it).

    chan_mean/chan_max: % of the run a node's radio was transmitting, receiving or sensing a busy medium (mean / busiest)
    airtime_s: summed transmit time of all nodes; tx_kbps: all transmitted bytes per second, summed over nodes
    ctrl_kbps, nrl: untagged data frames (HELLO, discovery, ARP) as kbit/s and as frames per delivered packet
    app_tx: transmissions of application packets per delivered packet (hops plus recovery copies)
    mac_retries, mac_drops: failed data attempts and dropped MPDUs (all reasons)
    jitter: mean |D_i - D_(i-1)| over arrival order, pooled over flows; delay_sd: delay standard deviation
    jain: Jain fairness of per-flow delivery ratios (1 = all flows served equally); flow_pdr_min: worst flow
    d99: 99th delay percentile of the whole run; outage_s: traffic seconds with delivery below 50 %
    det_s: mean seconds from attack start until the policy first flags an attacker it routes past; det_found: share flagged
    """
    out = {}
    if hist_end:
        n = sum(hist_end)
        if n:
            out["d99"] = 5.0 * (int(np.searchsorted(np.cumsum(hist_end), .99 * n)) + 1)
    out["outage_s"] = sum(1 for _, s, r in series if s > 0 and r / s < .5)
    if met:
        out["det_found"] = 100 * len(first) / len(met)
        out["det_s"] = float(np.mean(list(first.values()))) if first else None
    if not o:
        return out
    use = [t + r + b for t, r, b in zip(o["tx_s"], o["rx_s"], o["busy_s"])]
    fr = o["frames"]; total_b = sum(v["bytes"] for v in fr.values())
    fl = [f for f in o["flows"] if f["sent"]]
    pdrs = [f["recv"] / f["sent"] for f in fl]
    nj = sum(f["jitter_n"] for f in fl); nr = sum(f["recv"] for f in fl)
    mean = sum(f["delay_sum_ms"] for f in fl) / nr if nr else None
    out.update(chan_mean=100 * float(np.mean(use)) / dur, chan_max=100 * max(use) / dur, airtime_s=sum(o["tx_s"]),
               tx_kbps=total_b * 8 / dur / 1000, ctrl_kbps=fr["other_data"]["bytes"] * 8 / dur / 1000,
               nrl=fr["other_data"]["frames"] / max(recv, 1), app_tx=fr["app_data"]["frames"] / max(recv, 1),
               mac_ack=fr["mac_ctl"]["frames"], mac_retries=o["mac_retries"], mac_drops=sum(o["mac_drops"].values()),
               jitter=sum(f["jitter_sum_ms"] for f in fl) / nj if nj else None,
               delay_sd=math.sqrt(max(0.0, sum(f["delay_sq_ms"] for f in fl) / nr - mean ** 2)) if nr else None,
               jain=sum(pdrs) ** 2 / (len(pdrs) * sum(p * p for p in pdrs)) if pdrs and any(pdrs) else None,
               flow_pdr_min=100 * min(pdrs) if pdrs else None)
    return out


def episode(sc, seed, policy, collect=False, log=None, lag=0.0):
    """Run one episode. Returns (metrics, trajectory or None). policy=None runs native AODV."""
    t0 = time.time()
    d = json.loads(json.dumps(sc)); d["simulation"]["seed"] = seed; long = d.pop("long", False)
    if policy is None:
        d["simulation"]["algorithm_id"] = "aodv"
    if d["attack"]["attack_type"] != "none":
        d["attack"]["random_seed"] = seed + 1
    s = ScenarioConfig.model_validate(d)
    sim = NS3Simulator(communication_range_m=RANGE, shared_application_traffic=True, destination_progress=True)
    sim.executable = EXE_LONG if long else EXE
    bad = set(s.attack.malicious_node_ids); on = s.attack.start_time_s; off = s.attack.end_time_s or s.simulation.duration_s
    flows = [(f.source_id, f.destination_id) for f in s.traffic.flows]
    start, stop = s.traffic.flows[0].start_time_s, s.traffic.flows[0].end_time_s
    dur, dt = s.simulation.duration_s, s.simulation.decision_interval_s
    rate = s.traffic.flows[0].data_rate_kbps
    mark, det, lat, traj = {}, dict(tp=0, fp=0, fn=0, tn=0), [], []
    met, first = set(), {}  # attackers met on a flow path, and seconds from attack start to their first flag
    hist = {}  # delay histogram (5 ms bins) at attack start and end, when the simulator reports one
    contested = agree = active = picked = decisions = 0
    react = Reaction(bad, flows, on, min(off, stop)); series = {}; buffer = deque(); churn = hops_sum = hops_n = 0
    prev = {}; last = (0, 0); recent = deque(maxlen=10); tick = start + 1
    try:
        if long:
            builder = NS3ObservationBuilder
            limits = builder.MAX_DESTINATION_PATH_NODES, builder.DESTINATION_ROUTE_TIMEOUT_S
            builder.MAX_DESTINATION_PATH_NODES, builder.DESTINATION_ROUTE_TIMEOUT_S = 64, 40.0
        sim.configure(s); sim.start()
        while not sim.is_finished() and sim.current_time_s < dur - 1e-9:
            now = round(sim.current_time_s, 9)  # avoid straddling second boundaries at dt=0.1
            m = sim.get_metrics()
            for k, at in (("on", on), ("off", off)):
                if bad and k not in mark and now >= at - 1e-9:
                    mark[k] = (m.packets_sent, m.packets_received)
                    hist[k] = list(sim_metrics(sim).get("delay_hist") or [])
            obs = sim.get_observations() if policy is not None else []
            attacked = bool(bad) and on <= now < off
            dec = policy.decide(obs, keep=collect) if obs else {}
            decisions += len(dec)
            if lag:  # apply the decision made `lag` seconds ago when that neighbour is still usable
                buffer.append({k: i["hop"] for k, i in dec.items()})
                if len(buffer) > round(lag / dt):
                    for k, hop in buffer.popleft().items():
                        if k in dec and hop in dec[k]["ids"]:
                            dec[k]["hop"] = hop
            if attacked and start <= now < stop and policy is not None:
                react.step(now, dt, dec, policy.suspicion)
            step = None
            if obs and start <= now < stop:
                nodes = []
                for a, t in flows:
                    nodes += [(v, t) for v in walk(dec, a, t)[0] if (v, t) in dec]
                hops_sum += len(nodes); hops_n += len(flows)
                if collect:
                    old = [walk(prev, a, t) for a, t in flows] if prev else [([], False)]
                    op = old[0][0]
                    g = [float(attacked), min(1, len(bad & set(op)) / 3) if attacked else 0, len(op) / 10, float(old[0][1]),
                         sum(recent) / max(1, len(recent)) if recent else 1.0, rate / 400, d["mobility"]["max_speed_mps"] / 5 if s.mobility.model != MobilityType.STATIC else 0,
                         (now - start) / (stop - start), len(recent) / 10, 1.0]
                    step = dict(g=np.array(g, np.float32), rows=[])
                for key in dict.fromkeys(nodes):
                    info = dec[key]
                    churn += key in prev and prev[key]["hop"] != info["hop"]
                    if not info["ids"] or key[1] in info["ids"]:
                        continue
                    if attacked:
                        active += 1; picked += info["hop"] in bad
                    if len(info["ids"]) >= 2:
                        contested += 1; agree += info["hop"] == P.fuzzy_hop(info["obs"], info["feats"])
                        if collect:
                            row = dict(x=info["x"], c=info["choice"], lp=info["logp"],
                                       y=np.array([float(attacked and n in bad) for n in info["ids"]], np.float32))
                            row["cf"] = float(info["p"] @ row["y"] - row["y"][info["choice"]])
                            if policy.kind == "ai":
                                row["hist"], row["cnt"], row["h0"] = policy.history(info)
                            step["rows"].append(row)
                    if log is not None and policy.kind == "ai":
                        before = prev.get(key, {}).get("hop")
                        if before != info["hop"] and info["attack"] is not None and info["attack"].max() >= .5:
                            log.append(P.explain(info, before))
                if now >= tick - 1e-9:
                    tick += 1
                    for key in dict.fromkeys(nodes):
                        info = dec[key]
                        if info["ids"]:
                            for n, flag in zip(info["ids"], policy.suspicion(info)):
                                if n != key[1]:
                                    det[("tp" if flag else "fn") if attacked and n in bad else ("fp" if flag else "tn")] += 1
                                    if attacked and n in bad:
                                        met.add(n)
                                        if flag and n not in first:
                                            first[n] = now - on
                    lat.append(policy.latency_ms(dec[flows[0]]["obs"]) if flows[0] in dec else 0.0)
            acts = [AlgorithmAction(routing=RoutingAction(node_id=a, destination_id=t,
                                                          decision=RoutingDecision.FORWARD if i["hop"] is not None else RoutingDecision.DROP,
                                                          next_hop_id=i["hop"])) for (a, t), i in dec.items()]
            if acts:
                sim.apply_actions(acts)
            sim.advance(min(dt, dur - now))
            m = sim.get_metrics()
            sent, recv = m.packets_sent - last[0], m.packets_received - last[1]; last = (m.packets_sent, m.packets_received)
            if start <= now < stop:
                b = series.setdefault(math.floor(now - on + 1e-9), [0, 0]); b[0] += sent; b[1] += recv
            if sent > 0:
                recent.append(min(1.0, recv / sent))
            if step is not None:
                per = rate * 1000 * dt / 8 / 512 * len(flows)
                step["r"] = float(np.clip((recv - sent) / per, -2, 1))
                traj.append(step)
            prev = dec
        m = sim.get_metrics()
        r = dict(pdr=100 * m.packets_received / max(1, m.packets_sent), apdr=None, delay=m.average_delay_ms, goodput=m.goodput_kbps,
                 sent=m.packets_sent, recv=m.packets_received, contested=contested, agree=agree, decisions=decisions,
                 fallbacks=policy.fallbacks if policy else 0, energy=m.energy_consumed_j, churn=churn / ((stop - start) * len(flows)), path_len=hops_sum / hops_n if hops_n else None,
                 series=[[k, *v] for k, v in sorted(series.items())], react=react.result() if bad else None,
                 pick=picked / active if active else None, det=det,
                 infer_ms=float(np.mean(lat)) if lat else None, infer_p95=float(np.percentile(lat, 95)) if lat else None)
        if "on" in mark:
            e = mark.get("off", (m.packets_sent, m.packets_received))
            r["apdr"] = 100 * (e[1] - mark["on"][1]) / max(1, e[0] - mark["on"][0])
        r.update(delay_stats(hist, list(sim_metrics(sim).get("delay_hist") or []), mark, m))
        allh, rech = sim_metrics(sim).get("delay_hist"), sim_metrics(sim).get("delay_hist_rec")
        if allh and rech:  # whole run: share and mean delay of packets that needed recovery, and of the rest
            mid = lambda h: sum((i * 5 + 2.5) * c for i, c in enumerate(h))
            na, nr = sum(allh), sum(rech)
            r.update(rec_share=100 * nr / max(na, 1), rec_ms=mid(rech) / max(nr, 1),
                     clean_ms=(mid(allh) - mid(rech)) / max(na - nr, 1), rec_left=sim_metrics(sim).get("rec_sends"))
        r.update(network_stats(sim_metrics(sim).get("olcu"), dur, m.packets_received, r["series"], first, met,
                               list(sim_metrics(sim).get("delay_hist") or [])))
    except Exception as e:  # one broken run must not end the night; it is reported as failed
        r, traj = dict(error=repr(e)[:300]), []
    finally:
        try:
            sim.stop()
        except Exception:
            pass
        if long:
            builder.MAX_DESTINATION_PATH_NODES, builder.DESTINATION_ROUTE_TIMEOUT_S = limits
    r["wall"] = round(time.time() - t0, 1)
    return r, (traj if collect else None)
