"""Metric-decision experiments (ns-3.47). Usage: lab.py <suite> --out data/<suite>.jsonl
Attack labels are used ONLY for scoring, never by a policy."""
import argparse, json, math, os, sys, time, multiprocessing as mp
from pathlib import Path
ROOT = Path.home() / "projects/MANET-Lab"
sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
from generate_benchmark_scenario import generate
from core.models.attack import AttackType
from core.models.mobility import MobilityType
from core.models.scenario import ScenarioConfig
from algorithms import team_fmappo as T
from simulators.ns3.simulator import NS3Simulator
import simulators.ns3.socket_bridge as _sb
for _c in vars(_sb).values():
    if hasattr(_c, "MAX_MESSAGE_SIZE"): _c.MAX_MESSAGE_SIZE = 64 * 1024 * 1024   # lab only: dense 30+ node snapshots exceed 1 MB
OLD = ROOT / "results/ns3_native_20261127/scenarios"
BASE = {"fm": T.FuzzyMappoAlgorithm, "v1": T.MappoV1Algorithm, "fz": T.FuzzyOnlyAlgorithm, "po": T.ProgressOnlyAlgorithm}

class Lab:
    """Wraps a team policy; edits its LOCAL observation (masking / retention / de-biasing)."""
    def __init__(self, base, mask=(), debias=False, mem=0.0, energy=False):
        self.p = BASE[base](); self.p.initialize({"simulator_id": "ns3"}); self.p.reset()
        self.mask, self.debias, self.H, self.energy, self.store = set(mask), debias, mem, energy, {}
    def view(self, o, E):
        out = []
        for n in o.neighbors:
            u = {}; m = self.mask; t, c = n.trust_score, n.trust_confidence or 0.0
            if self.debias and t is not None:
                t = max(0.0, min(1.0, .25 * t / (1 - .75 * t)))   # inverse of the 0.25 'unheard' weight
            if self.H:
                k = (o.node_id, n.node_id); now = o.simulation_time_s; old = self.store.get(k)
                dec = 2 ** (-(now - old[2]) / self.H) if old else 0
                if t is not None and (c >= .3 or not old or t < old[0]): self.store[k] = (t, c, now)
                elif old: t, c = .5 + (old[0] - .5) * dec, old[1] * dec
            u.update(trust_score=t, trust_confidence=c)
            if "trust" in m: u.update(trust_score=None, trust_confidence=0.0)
            if "link" in m: u.update(incoming_prr=1.0, outgoing_prr=1.0, etx=1.0, link_stability=1.0)
            if "stab" in m: u.update(link_stability=None)
            if "queue" in m: u.update(queue_length=0)
            if "progress" in m: u.update(route_progress=None, advertised_hops=None)
            if "radio" in m: u.update(rssi_dbm=None, sinr_db=None, noise_dbm=None, ewma_rssi_dbm=None, ewma_sinr_db=None)
            out.append(n.model_copy(update=u))
        if self.energy and E:
            ok = [n for n in out if E.get(n.node_id, 1) > .20 or n.node_id == o.destination_id]
            out = ok or out
        u = {"neighbors": out}
        if "progress" in self.mask: u["estimated_hops_to_destination"] = None
        if "self" in self.mask: u.update(speed_mps=None, remaining_energy_j=None, tx_power_dbm=None)
        return o.model_copy(update=u)

def run(job):
    t0 = time.time()
    for k in list(os.environ):
        if k.startswith("LAB_"): del os.environ[k]
    os.environ.update(job.get("env", {}))
    d = json.loads(job["sc"]); d["simulation"].update(seed=job["seed"], algorithm_id="random_routing")
    if d["attack"]["attack_type"] != "none":
        d["attack"]["random_seed"] = job["seed"] + 1
        if job["case"][0] == "d": d["attack"]["start_time_s"] = 8 + (job["seed"] % 10) * .37
    if job["alg"] in ("aodv", "olsr"): d["simulation"]["algorithm_id"] = job["alg"]
    s = ScenarioConfig.model_validate(d)
    sim = NS3Simulator(communication_range_m=job.get("range", 80), shared_application_traffic=True, destination_progress=True)
    sim.executable = Path.home() / "tools/ns-3.47/build/scratch/manetlab/ns3.47-manet-ipc-default"
    native = job["alg"] in ("aodv", "olsr"); pol = None if native else Lab(job["alg"], **job.get("opt", {}))
    bad = set(s.attack.malicious_node_ids); on = s.attack.start_time_s; off = s.attack.end_time_s or s.simulation.duration_s
    src = {f.source_id for f in s.traffic.flows}; dur = s.simulation.duration_s
    E0 = s.network.energy_initial_j; Einit = {}; pick = [0, 0]; esc = None; w = {}; chg = 0; last = {}; smp = []; nxt = 1.0; nn = []; dead = {}; E = {}; Et = -1
    try:
        sim.configure(s); sim.start()
        while not sim.is_finished() and sim.current_time_s < dur - 1e-9:
            now = sim.current_time_s; acts = []
            for k, at in (("on", on), ("off", off)):
                if bad and k not in w and now >= at - 1e-9:
                    m = sim.get_metrics(); w[k] = (m.packets_sent, m.packets_received)
            if pol:
                obs = sim.get_observations()
                if E0:
                    for o in obs:
                        if o.remaining_energy_j is not None:
                            Einit.setdefault(o.node_id, o.remaining_energy_j)
                            if o.remaining_energy_j <= .1001 * E0 and o.node_id not in dead: dead[o.node_id] = round(now, 1)
                    if now - Et >= 1.0:   # neighbours learn energy at HELLO rate (1 s old)
                        E = {o.node_id: o.remaining_energy_j / E0 for o in obs if o.remaining_energy_j is not None}; Et = now
                for o in obs:
                    v = pol.view(o, E); a = pol.p.decide(v); acts.append(a); hop = a.routing.next_hop_id
                    key = (o.node_id, o.destination_id)
                    if last.get(key, hop) != hop: chg += 1
                    last[key] = hop
                    if bad and o.node_id in src and on <= now < off:
                        pick[0] += 1; pick[1] += hop in bad
                        if esc is None and hop is not None and hop not in bad: esc = now - on
                    if now >= nxt - 1e-9:
                        nn.append(len(o.neighbors))
                        for n in v.neighbors:
                            if n.trust_score is not None and (n.trust_confidence or 0) >= .3:
                                smp.append((n.node_id in bad and on <= now < off, n.node_id in bad, round(n.trust_score, 3), round(T.neighbor_features(v, n, 100)["risk"], 3)))
                if now >= nxt - 1e-9: nxt += 1
                sim.apply_actions(acts)
            sim.advance(min(s.simulation.decision_interval_s, dur - now))
        m = sim.get_metrics(); snap = sim.get_snapshot(); h = snap.get("discovery_overhead", {})
        r = dict(sent=m.packets_sent, recv=m.packets_received, pdr=100 * m.packets_received / max(1, m.packets_sent), delay=m.average_delay_ms, goodput=m.goodput_kbps,
                 hello=h, energy=m.energy_consumed_j, dead=dead, changes=chg, deg=sum(nn) / len(nn) if nn else None,
                 fallbacks=pol.p.fallbacks if pol else None,
                 remain={n["node_id"]: n.get("remaining_energy_j") for n in snap.get("nodes", [])} if E0 else None)
        if bad and "on" in w:
            w.setdefault("off", (m.packets_sent, m.packets_received))
            r.update(apdr=100 * (w["off"][1] - w["on"][1]) / max(1, w["off"][0] - w["on"][0]), pick=pick[1] / max(1, pick[0]), esc=esc)
        hon = [x for x in smp if not x[1]]; mal = [x for x in smp if x[0]]
        r.update(hon_n=len(hon), mal_n=len(mal), hon_lo=sum(x[2] < .5 for x in hon), mal_lo=sum(x[2] < .5 for x in mal),
                 hon_risk=sum(x[3] > .5 for x in hon), mal_risk=sum(x[3] > .5 for x in mal))
    except Exception as e:
        r = dict(error=repr(e)[:300])
    finally:
        try: sim.stop()
        except Exception: pass
    return {k: job.get(k) for k in ("case", "var", "seed", "tag")} | r | {"wall": round(time.time() - t0, 1)}

SEEDS = list(range(100, 110))
FM = ("fm", {})
def gen(**k):
    a = dict(node_count=10, seed=42, range_m=80, spacing_fraction=.7, mobility=MobilityType.STATIC, max_speed=2, rate_kbps=100, flow_count=1, duration=30,
             attack=AttackType.NONE, attacker_fraction=0, background_kbps=0); a.update(k)
    s = generate(**a); s.network.static_arp = True; return json.loads(s.model_dump_json())
def diamond(bad, p):
    d = json.loads((OLD / "diamond_grayhole.json").read_text())
    if p == 0: d["attack"] = {"attack_type": "none"}
    else: d["attack"].update(attack_type="blackhole" if p == 1 else "grayhole", malicious_node_ids=[bad], packet_drop_probability=p)
    for n in d["nodes"]:
        if n["node_id"] in (1, 2): n["role"] = "malicious" if p and n["node_id"] == bad else "normal"
    return d
def J(case, sc, var, alg, seed, opt=None, env=None, **k):
    return dict(case=case, sc=json.dumps(sc), var=var, alg=alg, seed=seed, opt=opt or {}, env=env or {}, **k)
B = AttackType
def suites(name):
    out = []
    if name == "mask":   # which stored fields matter?
        cs = {"diamond_bh": diamond(1, 1), "grid_load800": gen(rate_kbps=800, flow_count=2), "rwp5": gen(mobility=MobilityType.RANDOM_WAYPOINT, max_speed=5),
              "rwp5_bh": gen(mobility=MobilityType.RANDOM_WAYPOINT, max_speed=5, attack=B.BLACKHOLE, attacker_fraction=.25),
              "grid": gen(), "grid20": gen(node_count=20, flow_count=2, rate_kbps=300)}
        vs = {"tam": (), "guven yok": ("trust",), "baglanti yok": ("link",), "kararlilik yok": ("stab",), "kuyruk yok": ("queue",), "ilerleme yok": ("progress",), "radyo+hiz+enerji yok": ("radio", "self")}
        for c, sc in cs.items():
            for v, m in vs.items():
                for s in SEEDS: out.append(J(c, sc, v, "fm", s, {"mask": m}))
    if name == "trust":  # label symmetry + retention / de-biasing
        vs = {"po": ("po", {}), "fz": ("fz", {}), "v1": ("v1", {}), "fm": FM, "fm+bellek": ("fm", {"mem": 30}), "fm+duzeltme": ("fm", {"debias": True}), "fm+ikisi": ("fm", {"mem": 30, "debias": True})}
        for bad in (1, 2):
            for p in (0, .25, .5, .75, 1):
                if p == 0 and bad == 2: continue
                for v, (a, o) in vs.items():
                    for s in SEEDS: out.append(J(f"d{bad}_p{p}", diamond(bad, p), v, a, s, o))
        oth = {"load800": gen(rate_kbps=800, flow_count=2), "rwp5": gen(mobility=MobilityType.RANDOM_WAYPOINT, max_speed=5), "grid20": gen(node_count=20, flow_count=2, rate_kbps=300)}
        for at in (B.BLACKHOLE, B.GRAYHOLE):
            oth["rwp5_" + at.value] = gen(mobility=MobilityType.RANDOM_WAYPOINT, max_speed=5, attack=at, attacker_fraction=.25)
            oth["load800_" + at.value] = gen(rate_kbps=800, flow_count=2, attack=at, attacker_fraction=.25)
            for topo in (11, 12, 13): oth[f"g10t{topo}_{at.value}"] = gen(seed=topo, attack=at, attacker_fraction=.5)
        for c, sc in oth.items():
            for v in ("po", "fz", "v1", "fm", "fm+bellek", "fm+duzeltme", "fm+ikisi"):
                a, o = vs[v]
                for s in SEEDS: out.append(J(c, sc, v, a, s, o))
    if name == "cost":   # can stored/shared data collapse the network?
        for n in (10, 20, 30, 50):
            for sp, lab in ((.7, "seyrek"), (.2, "yogun")):
                sc = gen(node_count=n, flow_count=2, spacing_fraction=sp)
                for s in SEEDS[:5]: out.append(J(f"{lab}_{n}", sc, "1 s", "fm", s, env={"LAB_HELLO_INTERVAL": "1"}))
        for n, sp, lab in ((10, .7, "seyrek"), (30, .2, "yogun"), (50, .2, "yogun")):
            sc = gen(node_count=n, flow_count=2, spacing_fraction=sp)
            for iv in (.1, .2, .5, 2):
                for s in SEEDS[:5]: out.append(J(f"{lab}_{n}", sc, f"{iv} s", "fm", s, env={"LAB_HELLO_INTERVAL": str(iv)}))
            for pad in (500, 1500, 4000, 10000):
                for s in SEEDS[:5]: out.append(J(f"{lab}_{n}", sc, f"+{pad} B", "fm", s, env={"LAB_HELLO_PAD": str(pad)}))
        sc = gen(mobility=MobilityType.RANDOM_WAYPOINT, max_speed=5)
        for iv in (.2, .5, 1, 2):
            for s in SEEDS: out.append(J("rwp5", sc, f"{iv} s", "fm", s, env={"LAB_HELLO_INTERVAL": str(iv)}))
    if name == "energy":
        d = diamond(1, 0); d["network"]["energy_initial_j"] = 100
        for weak in (1, 2):
            for v, (a, o) in {"fm": FM, "fm+enerji": ("fm", {"energy": True}), "v1": ("v1", {}), "fz": ("fz", {})}.items():
                for s in SEEDS: out.append(J(f"zayif{weak}", d, v, a, s, o, {f"LAB_ENERGY_{weak}": "28"}))
    if name == "size":  # generalisation: model trained on 5 nodes
        for topo in range(21, 31):
            for n in (5, 10, 20, 30, 50):
                for v in ("v1", "fm", "fz"): out.append(J(f"n{n}", gen(node_count=n, seed=topo, flow_count=1), v, v, 100, tag=topo))
                for v in ("aodv", "olsr"):
                    if n <= 30: out.append(J(f"n{n}", gen(node_count=n, seed=topo, flow_count=1), v, v, 100, tag=topo))
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("suite"); ap.add_argument("--out", required=True); ap.add_argument("--limit", type=int); ap.add_argument("--only")
    a = ap.parse_args(); jobs = suites(a.suite)
    if a.only: jobs = [j for j in jobs if a.only in j["case"] + "|" + j["var"] + "|" + str(j["seed"])]
    if a.limit: jobs = jobs[:a.limit]
    print(len(jobs), "jobs", flush=True); t = time.time(); err = 0
    with mp.get_context("fork").Pool(10, maxtasksperchild=1) as pool, open(a.out, "w", buffering=1) as f:
        for i, r in enumerate(pool.imap_unordered(run, jobs, chunksize=1), 1):
            f.write(json.dumps(r) + "\n"); err += "error" in r
            if i % 100 == 0: print(i, err, round(time.time() - t), flush=True)
    print("DONE", len(jobs), "errors", err, round(time.time() - t), flush=True)
