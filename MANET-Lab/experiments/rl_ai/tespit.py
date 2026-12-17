"""Passive detection and hybrid routing. In WSL use run.sh tespit.py with
collect --part fit|thr|test, karma-tune or karma-test, each with
--models M --out T --until HH:MM [--workers 11] [--topos N].
Run tune --out T after fit and thr, then karma-tune, collect test,
karma-test and report --out T. Offline steps need numpy, report also matplotlib.

ForwardingEvidence gives count = overheard + unobserved (pending excluded).
With freshness a, success = a*overheard and effective e = success plus
a*unobserved/4 only for reliable HELLO links. Confidence = e/(e+8),
trust = (1+success)/(2+e) for e >= 3, otherwise absent. These cannot
uniquely recover the counters, so read both directly from the local snapshot.
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from zipfile import BadZipFile

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
PARTS = {"fit": (20000, 12), "thr": (21000, 8), "test": (301, 12)}
CASES = ("sabit_gh25", "hareketli3_gh25", "sabit_bh", "sabit_gh50", "hareketli3_bh", "sabit_yok")
POLICIES = ("fz", "fm", "rl", "ai")
KS = (0, .85, 1, "fz+5", "fz+15", "rl+5", "rl+15", "ai+5", "ai+15")  # blend weight, or base score + alarm threshold
ORDER = ("esik", "ayarli", "birikim", "sprt", "ogrenilmis")
FIELDS = "time observer node trust confidence risk prr stability age count prob hop total missed heard".split()
DTYPE = np.dtype([(f, "f4") for f in FIELDS])


class Wrapper:
    def __init__(self, kind, weights=None):
        from experiments.rl_ai import policies as P
        self.base = P.Policy(kind, weights)

    def __getattr__(self, name):
        return getattr(self.base, name)


class Recorder(Wrapper):
    def __init__(self, kind, weights=None):
        super().__init__(kind, weights)
        self.blocks, self.raw, self.tick = [], [], 0

    def decide(self, observations, keep=False):
        out = self.base.decide(observations, keep)
        if not observations or observations[0].simulation_time_s < self.tick - 1e-9:
            return out
        from experiments.rl_ai import policies as P
        now = observations[0].simulation_time_s
        self.tick = now + P.TICK_S
        counts = {(r["observer_id"], r["neighbor_id"]): (r["unobserved"], r["overheard"]) for r in self.raw}
        pairs = {}
        for (v, _), info in out.items():
            o = info["obs"]
            indices = {n: i for i, n in enumerate(info["ids"])}
            for n in o.neighbors:
                key = v, n.node_id
                i = indices.get(n.node_id)
                if key not in pairs:
                    total, age = n.forwarding_observation_count, n.forwarding_observation_age_s
                    if i is None:  # an observed link can stop making route progress
                        f = P.T.neighbor_features(o, n, 100)
                        values = (n.trust_score if n.trust_score is not None else .5, n.trust_confidence or 0,
                                  f["risk"], f["prr"], n.link_stability if n.link_stability is not None else f["prr"],
                                  2 ** (-age / 2) if age is not None else 0, min(1, total / 150))
                    else:
                        values = info["x"][i, [3, 4, 5, 0, 1, 10, 11]]
                    pairs[key] = [now, *key, *values, np.nan, False, total, *counts.get(key, (0, 0))]
                row = pairs[key]
                if i is not None and info["attack"] is not None:
                    row[10] = np.fmax(row[10], info["attack"][i])
                row[11] |= info["hop"] == n.node_id
        self.blocks.append(np.array([tuple(r) for r in pairs.values()], dtype=DTYPE))
        return out

    def rows(self):
        return np.concatenate(self.blocks) if self.blocks else np.empty(0, DTYPE)


def spread(z):
    """Best candidate 1, worst 0, so that both scores weigh the same."""
    return (z - z.min()) / max(z.max() - z.min(), 1e-9)


class Karma(Wrapper):
    def __init__(self, weights, k):
        super().__init__("ai", weights)
        self.k = k

    def decide(self, observations, keep=False):
        from experiments.rl_ai import policies as P
        out = self.base.decide(observations, keep)  # advances memory exactly once
        if self.k == 1:
            return out
        for (v, dest), info in out.items():
            ids, x = info["ids"], info["x"]
            if len(ids) < 2 or dest in ids:
                continue
            fuzzy = x[:, 6] * (1 - x[:, 5])
            i = int(fuzzy.argmax())
            strength = x[i, 4] * (1 - x[i, 3]) if x[i, 4] >= 3 / 11 - 1e-6 else 0  # trust absent: no evidence
            if self.k and strength:
                h = np.stack([self.mem.get((v, dest, n), np.zeros(P.H, np.float32)) for n in ids])
                logits, _ = P.ai_heads(self.w, x, h)
                if not np.isfinite(logits).all():
                    continue
                ai = np.exp(logits - logits.max())
                g = self.k * strength / (1 - self.k + self.k * strength)
                z = (1 - g) * spread(fuzzy) + g * spread(ai)
                i = int(z.argmax())
            info.update(choice=i, hop=ids[i])
        return out


class Arrivals:
    """Newly resolved (missed, overheard) packets per 0.5 s tick, recovered from the 5 s sliding counters:
    count change plus the arrivals that expire now (missed live 4.5 s, overheard 5 s after resolution)."""

    def __init__(self):
        self.prev, self.new = np.zeros(2), []

    def add(self, counts):
        gone = [self.new[-life][k] if len(self.new) >= life else 0 for k, life in enumerate((9, 10))]
        fresh = np.maximum(0, counts - self.prev + gone)
        self.prev = counts
        self.new = [*self.new[-9:], fresh]
        return fresh


class Guard(Wrapper):
    """Base score (fz, rl or ai), but a neighbour whose SPRT passes h is not used for HOLD seconds if another one exists."""
    HOLD, P0, P1 = 10., .1, .25

    def __init__(self, weights, base, h):
        super().__init__("rl" if base == "rl" else "ai", weights)
        self.score, self.h, self.raw, self.tick, self.links, self.until = base, h, [], 0, {}, {}

    def watch(self, now, out):
        """Update every link once per tick. Only local counters are used, never labels."""
        prr = {(v, n): x[0] for (v, _), i in out.items() for n, x in zip(i["ids"], i["x"])}
        seen = {(r["observer_id"], r["neighbor_id"]): np.array([r["unobserved"], r["overheard"]], float) for r in self.raw}
        for key, counts in seen.items():
            if key not in self.links:
                self.links[key] = [Arrivals(), 0.]
            link = self.links[key]
            d, f = link[0].add(counts)
            p0 = min(self.P1, max(self.P0, 1 - prr.get(key, 1)))
            link[1] = max(0, link[1] + d * np.log(self.P1 / p0) + f * np.log((1 - self.P1) / (1 - p0)))
            if link[1] >= self.h:
                self.until[key], link[1] = now + self.HOLD, 0.
        for key in self.links.keys() - seen.keys():  # no packet in the window any more
            del self.links[key]

    def decide(self, observations, keep=False):
        from experiments.rl_ai import policies as P
        out = self.base.decide(observations, keep)  # advances memory exactly once
        if not observations:
            return out
        now = observations[0].simulation_time_s
        if now >= self.tick - 1e-9:
            self.tick = now + P.TICK_S
            self.watch(now, out)
        for (v, dest), info in out.items():
            ids, x = info["ids"], info["x"]
            if len(ids) < 2 or dest in ids:
                continue
            free = np.array([self.until.get((v, n), 0) <= now for n in ids])
            if self.score == "fz":
                z = x[:, 6] * (1 - x[:, 5])
            elif self.score == "rl":
                z = P.anfis_logits(self.w, x)
                if not np.isfinite(z).all():
                    continue
            else:
                z = P.ai_heads(self.w, x, np.stack([self.mem.get((v, dest, n), np.zeros(P.H, np.float32)) for n in ids]))[0]
                if not np.isfinite(z).all():
                    continue
            i = int(np.where(free, z, -np.inf).argmax() if free.any() else z.argmax())
            info.update(choice=i, hop=ids[i])
        return out


def hybrid(weights, k):
    base, plus, h = k.partition("+")
    return Guard(weights, base, float(h)) if plus else Karma(weights, float(k))


def signals(rows, ai, weights=None):
    """Scores at each tick, in input order. Alarm times are ticks with score >= h.
    New packets per tick come from Arrivals.
    """
    r = rows.view(np.recarray)
    base = np.nan_to_num(r.prob, nan=-1) if ai else r.risk
    scores = {"esik": base, "ayarli": base}
    refs = np.array([.02, .08, .15])
    params = [(floor, p) for floor in (.05, .1, .15) for p in (.25, .5)]
    floor, p1 = np.array(params).T
    names = [f"birikim/{v}" for v in refs] + [f"sprt/{a}/{b}" for a, b in params]
    accum = np.zeros((len(r), len(names)))
    q = np.where(known(r), r.confidence * (r.prr - r.trust), 0)
    prob = np.nan_to_num(r.prob)
    features = np.zeros((len(r), 11 + 2 * ai))
    order = np.lexsort((r.time, r.node, r.observer))
    start = (np.diff(r.node[order]) != 0) | (np.diff(r.observer[order]) != 0)
    for ids in np.split(order, np.flatnonzero(start) + 1):
        ticks = np.flatnonzero(r.total[ids])
        if not len(ticks):
            continue
        new, last, previous = Arrivals(), -np.inf, -1
        s, ll = np.zeros(len(refs)), np.zeros(len(params))
        times = r.time[ids]
        for j in ticks:
            i = ids[j]
            t = times[j]
            counts = np.array([r.missed[i], r.heard[i]])
            if j != previous + 1 or t - last >= 1:  # gap: the old window says nothing about what happened since
                new, ll = Arrivals(), np.zeros(len(params))
            d, f = new.add(counts)
            s = np.maximum(0, s * .9 ** ((t - last) / .5) + q[i] - r.confidence[i] * refs)
            last, previous = t, j
            p0 = np.minimum(p1, np.maximum(floor, 1 - r.prr[i]))
            ll = np.maximum(0, ll + d * np.log(p1 / p0) + f * np.log((1 - p1) / (1 - p0)))
            accum[i, :3], accum[i, 3:] = s, ll
            window = ids[times.searchsorted(t - 3):j + 1]
            features[i, :11] = (1, r.trust[i], r.confidence[i], r.risk[i], r.prr[i], r.stability[i],
                                r.age[i], r.count[i], q[window].max(), q[window].mean(), s[1])
            if ai:
                features[i, 11:] = prob[i], prob[window].mean()
    scores.update(zip(names, accum.T))
    if weights is not None:
        scores["ogrenilmis"] = np.where(r.total > 0, sigmoid(features @ weights), -1)
    return scores, features


def known(r):
    """Trust exists only from 3 effective packets on; below that the recorder holds the neutral .5."""
    return r["confidence"] >= 3 / 11 - 1e-6


def sigmoid(z):
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


def fit(runs, ai):
    xs, ys = [], []
    for m, r in runs:
        mask = r["total"] > 0
        xs.append(signals(r, ai)[1][mask])
        ys.append((np.isin(r["node"], m["bad"]) & active(m, r))[mask])
    x, y = np.vstack(xs), np.concatenate(ys)
    w = np.zeros(x.shape[1])
    penalty = np.eye(len(w))
    for _ in range(16):  # Newton steps, L2
        p = sigmoid(x @ w)
        step = np.linalg.solve((x.T * (p * (1 - p))) @ x + penalty, x.T @ (y - p) - w)
        w += step
        if np.linalg.norm(step) < 1e-6:
            break
    return w.tolist()


def active(m, r):
    return (r["time"] >= m["on"]) & (r["time"] < m["off"])


def fresh(m, r):
    """Honest observers' evidence about a packet handed over during the attack."""
    age = -2 * np.log2(np.maximum(r["age"], 1e-9))
    return active(m, r) & (r["total"] > 0) & (r["time"] - age >= m["on"] - 1e-6) & ~np.isin(r["observer"], m["bad"])


def population(m, r):
    nodes = np.arange(m["n"])
    bad = np.isin(nodes, m["bad"])
    middle = ~np.isin(nodes, m["src"] + m["dst"])
    used = np.isin(nodes, r["node"][fresh(m, r)])
    eligible = bad & (np.array(m["eligible"]) >= 10)
    return bad, middle, used, eligible


def standing(m, r, alarms):
    """Attacker rows whose pair alarmed before the attack: that alarm was false, so it is never a detection."""
    pair = r["observer"].astype(int) * m["n"] + r["node"].astype(int)
    return np.isin(r["node"], m["bad"]) & np.isin(pair, pair[alarms & (r["time"] < m["on"])])


def alarm_times(m, r, alarms):
    """First alarm in the attack window for each observer-neighbour pair."""
    times = np.full((m["n"], m["n"]), np.inf)
    mask = active(m, r) & alarms & ~standing(m, r, alarms)
    np.minimum.at(times, (r["observer"][mask].astype(int), r["node"][mask].astype(int)), r["time"][mask])
    return times


def score(m, r, alarms):
    """Node counts (numerator, denominator) and delays, pooled before division."""
    bad, middle, used, eligible = population(m, r)
    node = r["node"].astype(int)
    valid = alarms & ~bad[r["observer"].astype(int)]
    first = alarm_times(m, r, valid).min(0)
    hit = np.isfinite(first)
    evidence = np.full_like(first, np.inf)
    mask = fresh(m, r)
    np.minimum.at(evidence, node[mask], r["time"][mask])
    found = bad & used & hit
    delays = np.maximum(0, first[found] - evidence[found]).tolist()
    pre = np.isin(np.arange(m["n"]), node[valid & (r["time"] < m["on"])])
    free = np.isin(np.arange(m["n"]), node[valid])
    rates = {}

    def rate(name, yes, group):
        rates[name] = (int((yes & group).sum()), int(group.sum()))

    rate("saldırısız", free, ~bad & ~bad.any())
    rate("önce", pre, middle & bad.any())
    rate("tespit", hit, eligible)
    rate("tümü", hit, bad)
    rate("yanlış", hit, ~bad & middle & used & bad.any())
    rate("tüm_dürüst", hit, ~bad & bad.any())
    rate("doğruluk", hit == bad, middle & bad.any())
    rate("kanıtlı_doğruluk", hit == bad, middle & used & bad.any())
    rate("kanıtlı_tespit", hit, bad & middle & used)
    rate("kesinlik", bad, hit & bad.any())
    return rates, delays


def select(options):
    def rank(x):
        excess = max(0, x["fpr"] - .05)
        return excess, -x["recall"], ORDER.index(x["name"].split("/")[0]), x["fpr"]
    best = min(options, key=rank)
    return dict(best, over_cap=best["fpr"] > .05)


def baseline(ai):
    return dict(name="esik", h=.5 if ai else .60)


def calibrate(runs, ai, weights):
    """Threshold search on per-pair peaks. An attacker counts only through pairs silent before the attack (see standing)."""
    peaks = defaultdict(list)
    for m, r in runs:
        if not m["bad"]:
            continue
        bad, middle, used, eligible = population(m, r)
        honest = ~bad[r["observer"].astype(int)]
        during, before = active(m, r) & honest, (r["time"] < m["on"]) & honest
        pair = r["observer"].astype(int), r["node"].astype(int)
        for name, values in signals(r, ai, weights)[0].items():
            peak, pre = np.full((2, m["n"], m["n"]), -np.inf)
            for grid, mask in ((peak, during), (pre, before)):
                np.maximum.at(grid, (pair[0][mask], pair[1][mask]), values[mask])
            peaks[name].append((np.stack([peak, pre])[:, :, eligible], peak.max(0)[~bad & middle & used]))
    options = []
    for name, found in peaks.items():
        neg = np.concatenate([n for _, n in found])
        total = sum(p.shape[2] for p, _ in found)

        def recall(h):
            return sum(int(((p[1] < h) & (h <= p[0])).any(0).sum()) for p, _ in found) / max(1, total)
        if name == "esik":
            h = baseline(ai)["h"]
        else:
            # Lowest positive threshold satisfying the cap, or any higher attacker peak that finds at least as many.
            limit = sorted(neg, reverse=True)[len(neg) // 20] if len(neg) else 0
            low = float(np.nextafter(max(0., limit), np.inf))
            tops = np.concatenate([p[0].ravel() for p, _ in found])
            h = max([low, *np.unique(tops[tops >= low]).tolist()], key=lambda v: (recall(v), v))
        options.append(dict(name=name, h=h, recall=recall(h), fpr=float((neg >= h).sum() / max(1, len(neg)))))
    return select(options)


def save(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(data if isinstance(data, str) else json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2),
                    encoding="utf8")
    temp.replace(path)


def read(path):
    if not path.is_file():
        raise ValueError(f"Eksik adım: {path.name}")
    return json.loads(path.read_text(encoding="utf8"))


def jobs(part, count, ks=()):
    split = {"karma-tune": "thr", "karma-test": "test"}.get(part, part)
    start = PARTS[split][0]
    if not 1 <= count <= 1000:
        raise ValueError("Yerleşim sayısı 1 ile 1000 arasında olmalı")
    policies = ("fz", "rl", "ai") if part == "fit" else POLICIES
    if ks:
        policies = [f"karma@{k}" for k in ks]
    for t in range(start, start + count):
        for case in (CASES[:3] if part == "karma-tune" else CASES):
            attack = "none" if case == "sabit_yok" else "blackhole" if case.endswith("_bh") else "grayhole"
            for p in policies:
                yield dict(exp=part, part=part, policy=p, case=case, topo=t, seed=t, n=50, attack=attack)


def record_path(out, m):
    return out / "rec" / f"{m['part']}_{m['topo']}_{m['case']}_{m['policy']}.npz"


def load_record(out, m):
    with np.load(record_path(out, m)) as z:
        if str(z["part"]) != m["part"] or int(z["topo"]) != m["topo"]:
            raise ValueError("Kayıt bölümü veya yerleşimi uyuşmuyor. Test verisiyle ayar yapılamaz.")
        return z["rows"]


def finished(out, part, plan, repair=False):
    """Keep complete matching jobs only. Clean the journal before schedule reads KEYS."""
    path = out / (part + ".jsonl")
    expected = {(j["topo"], j["case"], j["policy"]): j for j in jobs(part, plan["count"], plan["ks"])}
    done = {}
    if path.exists():
        for line in path.read_bytes().splitlines():
            try:
                m = json.loads(line)
                key = m["topo"], m["case"], m["policy"]
                if "error" in m or m.get("pdr") is None:
                    continue
                if m["part"] != part or (part in ("fit", "thr") and not PARTS[part][0] <= m["topo"] < PARTS[part][0] + 1000):
                    raise RuntimeError(f"{part}: yanlış bölüm veya yerleşim. Test verisiyle ayar yapılamaz.")
                if key not in expected or not expected[key].items() <= m.items() or m["pick"] != plan["pick"]:
                    continue
                if part in PARTS and record_path(out, m).stat().st_size != m["bytes"]:
                    continue
                if m["attack"] == "none" or m.get("apdr") is not None:
                    done[key] = m
            except (ValueError, TypeError, KeyError, OSError):
                continue
    if repair:
        save(path, "".join(json.dumps(m) + "\n" for m in done.values()))
    elif len(done) != len(expected):
        raise ValueError(f"{part} eksik: {len(done)}/{len(expected)} koşu tamamlandı. Önce bu adımı sürdürün.")
    return list(done.values())


def complete(out, part):
    return finished(out, part, read(out / (part + "_plan.json")))


def tune(out):
    data = {part: complete(out, part) for part in ("fit", "thr")}
    def runs(part, policy):
        for m in data[part]:
            if m["policy"] == policy:
                yield m, load_record(out, m)
    settings = {}
    for p in POLICIES:
        ai = p == "ai"
        w = settings["fz"]["weights"] if p == "fm" else fit(runs("fit", p), ai)
        settings[p] = dict(weights=w, **calibrate(runs("thr", p), ai, w))
    save(out / "tespit_ayar.json", settings)


def run(job):
    from experiments.rl_ai import env, suites
    m = {k: v for k, v in job.items() if k not in ("out", "models")}
    kind, _, k = m["policy"].partition("@")
    net = ("rl" if k.startswith("rl") else "ai") if k else kind
    w = None
    if net in m["pick"]:
        with np.load(Path(job["models"]) / f"{net}_{m['pick'][net]}" / "best.npz") as z:
            w = dict(z)
    policy = hybrid(w, k) if k else Recorder(kind, w)
    sc = env.scenario(50, m["topo"], energy=2000., **suites.STAB[m["case"]])
    seen, simulator = {}, env.NS3Simulator

    class Capture(simulator):
        def get_observations(self):
            policy.raw = self.state.snapshot.get("forwarding_evidence", [])
            return super().get_observations()

        def stop(self):
            if self.state is not None:
                seen.update({r["node_id"]: r["eligible_packets"] for r in self.state.snapshot.get("security", {}).get("nodes", [])})
            super().stop()

    try:
        env.NS3Simulator = Capture
        result, _ = env.episode(sc, m["seed"], policy)
    finally:
        env.NS3Simulator = simulator
    if "error" in result:
        return m | result, []
    m.update(pdr=result["pdr"], apdr=result["apdr"])
    if not k:
        attack, flows = sc["attack"], sc["traffic"]["flows"]
        bad = attack.get("malicious_node_ids", [])
        m.update(on=attack["start_time_s"], off=attack["end_time_s"], bad=bad,
                 src=[f["source_id"] for f in flows], dst=[f["destination_id"] for f in flows],
                 eligible=[seen[i] if i in bad else 0 for i in range(m["n"])])
        path = record_path(Path(job["out"]), m)
        temp = path.with_suffix(".tmp")
        with temp.open("wb") as f:
            np.savez_compressed(f, rows=policy.rows(), part=m["part"], topo=m["topo"])
        temp.replace(path)
        m["bytes"] = path.stat().st_size
    return m, []


def choose_k(rows):
    def mean(k, cases):
        return np.mean([r["apdr"] for r in rows if r["policy"] == f"karma@{k}" and r["case"] in cases])
    floor = mean(1, CASES[2:3]) - 2
    return max((k for k in KS if mean(k, CASES[2:3]) >= floor), key=lambda k: mean(k, CASES[:2]))


def collect(a):
    out, part = a.out, a.part if a.cmd == "collect" else a.cmd
    split = {"karma-tune": "thr", "karma-test": "test"}.get(part, part)
    count, ks = PARTS[split][1] if a.topos is None else a.topos, []
    if part not in PARTS:
        read(out / "tespit_ayar.json")
        ks = list(KS) if part == "karma-tune" else [read(out / "karma_ayar.json")["k"]]
        complete(out, split)
        count = read(out / (split + "_plan.json"))["count"]
        if a.topos is not None and count != a.topos:
            raise ValueError(f"{split} ile aynı yerleşim sayısı gerekli")
    from experiments.rl_ai import suites
    pick = {}
    for kind in ("rl", "ai"):
        folders = {s: a.models / f"{kind}_{s}" for s in suites.SEEDS}
        val = {s: max(json.loads(x).get("val", -1) for x in (d / "train.jsonl").read_bytes().splitlines())
               for s, d in folders.items() if (d / "DONE").exists()}
        pick[kind] = max(val, key=val.get) if val else 1
        if not (folders[pick[kind]] / "best.npz").is_file():
            raise ValueError(f"Eksik model: {kind}")
    plan = dict(count=count, pick=pick, ks=ks)
    path = out / (part + "_plan.json")
    if path.exists() and read(path) != plan:
        raise ValueError(f"{part} için kayıtlı plan farklı. Aynı seçeneklerle sürdürün.")
    todo = [j | dict(out=out, models=a.models, pick=pick) for j in jobs(part, count, ks)]
    (out / "rec").mkdir(parents=True, exist_ok=True)
    save(path, plan)
    finished(out, part, plan, repair=True)
    suites.schedule(run, todo, out / (part + ".jsonl"), a.workers, suites.deadline(a.until))
    if part == "karma-tune":
        save(out / "karma_ayar.json", dict(k=choose_k(complete(out, part))))


def draws(n):
    return np.random.default_rng(10).integers(0, n, (2000, n))


def interval(values, n):
    finite = values[np.isfinite(values)]
    lo, hi = np.percentile(finite, [2.5, 97.5]).tolist() if len(finite) else (None, None)
    return dict(değer=float(values[0]) if np.isfinite(values[0]) else None, alt=lo, üst=hi, n=int(n))


def summarize(groups):
    """Resample whole topologies including every case and all node counts."""
    runs = list(groups.values())
    keys = list(runs[0][0][0])
    counts = np.array([np.sum([list(r.values()) for r, _ in g], axis=0) for g in runs])
    samples = np.vstack([np.arange(len(runs)), draws(len(runs))])
    a, b = counts[samples].sum(1).T
    with np.errstate(invalid="ignore"):
        values = dict(zip(keys, a / b))
    out = {k: interval(values[k], n) for k, n in zip(keys, b[:, 0])}
    balanced = (values["kanıtlı_tespit"] + 1 - values["yanlış"]) / 2
    out["dengeli"] = interval(balanced, out["kanıtlı_doğruluk"]["n"])
    delays = [np.array([x for _, times in g for x in times]) for g in runs]
    def quantiles(ids):
        x = np.concatenate([delays[i] for i in ids])
        return np.percentile(x, [50, 90]) if len(x) else [np.nan, np.nan]
    for name, v in zip(("ortanca", "yüzde_90"), np.array([quantiles(i) for i in samples]).T):
        out[name] = interval(v, sum(map(len, delays)))
    return out


def delivery(rows, cases):
    paired = {(r["topo"], r["case"], r["policy"].split("@")[0]): r["apdr"] for r in rows}
    ts = sorted({r["topo"] for r in rows})
    samples = np.vstack([np.arange(len(ts)), draws(len(ts))])
    result = {}
    for p in (*POLICIES, "karma"):
        per = np.array([[paired[t, c, p] for c in cases] for t in ts]).mean(1)
        vals = per[samples].mean(1)
        if p == "fz":
            base = vals
        result[p] = dict(teslim=interval(vals, len(ts)), fark=interval(vals - base, len(ts)))
    return result


def report(out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    settings = read(out / "tespit_ayar.json")
    rows = complete(out, "test")
    hybrid = complete(out, "karma-test")
    result = {}
    lines = ["# Saldırgan tespiti", "", "Oranlar yüzde, süreler saniye. Parantez içinde düğüm veya süre sayısı.",
             "Yanlış alarm ve dengeli doğruluk kanıtlı aracılarda, doğruluk tüm aracılarda ölçülür.",
             "Süre saldırı başladıktan sonraki ilk kanıttan sayılır. Saldırıdan önce yanan alarm tespit sayılmaz.",
             "En az 10 paket alan saldırganlar ana ölçüdür. Trafik almayan saldırgan pasif gözlemle bulunamaz.",
             "Yeni paket sayısı beş saniyelik kayan sayaçtan geri hesaplanır.",
             "", "| Yöntem | Algılayıcı | ≥10 | Tümü | Yanlış | Doğruluk | Dengeli | Kesinlik | Saldırı öncesi yanlış | Saldırısız yanlış | Ortanca | %90 |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    fig, ax = plt.subplots(figsize=(7, 4))
    delay_fig, dx = plt.subplots(figsize=(7, 4))
    labels = ("Önce", "Sonra")
    names = dict(zip(ORDER, ("Eşik", "Ayarlı", "Birikim", "SPRT", "Öğrenilmiş")))
    for index, p in enumerate(POLICIES):
        ai, cfg = p == "ai", settings[p]
        groups = [defaultdict(list), defaultdict(list)]
        for m in rows:
            if m["policy"] != p:
                continue
            r = load_record(out, m)
            scores = signals(r, ai, cfg["weights"])[0]
            for group, option in zip(groups, (baseline(ai), cfg)):
                alarm = scores[option["name"]].astype(float) >= option["h"]
                group[m["topo"]].append(score(m, r, alarm))
        result[p] = {}
        points = []
        for j, group in enumerate(groups):
            stats = summarize(group)
            name = names[cfg["name"].split("/")[0]] if j else "Eşik"
            if j and cfg["over_cap"]:
                name += " (sınır aşıldı)"
            result[p][labels[j]] = dict(algılayıcı=name, **stats)
            def value(key, factor=100):
                x = stats[key]["değer"]
                return np.nan if x is None else factor * x
            keys = ("tespit", "tümü", "yanlış", "doğruluk", "dengeli", "kesinlik", "önce", "saldırısız", "ortanca", "yüzde_90")
            cells = [f"{value(k, 100 if k in keys[:8] else 1):.1f} ({stats[k]['n']})"
                     if stats[k]["değer"] is not None else "—" for k in keys]
            lines.append("| " + " | ".join([p + " " + labels[j], name, *cells]) + " |")
            points.append((value("yanlış"), value("tespit")))
            dx.bar(index + (j - .5) * .36, value("ortanca", 1), .36, color=f"C{j}", label=labels[j] if not index else None)
        line, = ax.plot(*zip(*points), label=p, marker="o", fillstyle="none")
        ax.scatter(*points[1], color=line.get_color())
    ax.set(xlabel="Kanıtlı dürüst aracılarda yanlış alarm (%)", ylabel="Tespit (≥10 paket, %)", title="Boş işaret önce, dolu işaret sonra")
    dx.set(xticks=range(4), xticklabels=POLICIES, ylabel="Ortanca tespit süresi (s)")
    all_rows = rows + hybrid
    rates = delivery(all_rows, CASES[:2])
    result["teslim"] = {"birlikte": rates, **{c: delivery(all_rows, [c]) for c in CASES[:2]}}
    lines += ["", "## %25 paket düşürme", "", "Sabit ve hareketli ağlar birlikte. Farklar aynı yerleşimde fz’ye göre yüzde puandır.",
              "Aralıklar yerleşim kümeli %95 güven aralıklarıdır.", "", "| Yöntem | Teslim (%) | Fark |", "|---|---|---|"]
    diff_fig, axes = plt.subplots(1, 2, figsize=(8, 4), sharey=True)
    for i, (p, metrics) in enumerate(rates.items()):
        cells = [p]
        for axis, x in zip(axes, metrics.values()):
            cells.append(f"{x['değer']:.2f} [{x['alt']:.2f}, {x['üst']:.2f}]")
            axis.hlines(i, x["alt"], x["üst"])
            axis.plot(x["değer"], i, "o", color=f"C{i}")
        lines.append("| " + " | ".join(cells) + " |")
    axes[0].set(yticks=range(5), yticklabels=list(rates), xlabel="Saldırı sırasında teslim (%)")
    axes[1].set(xlabel="fz ile eşleşmiş fark (puan)")
    axes[1].axvline(0, color="grey", ls=":")
    if rates["karma"]["fark"]["değer"] < 0:
        lines += ["", "Karma yöntemin ortalama teslim oranı fz’nin altında kaldı."]
    for figure, name in ((fig, "tespit"), (delay_fig, "sure"), (diff_fig, "teslim")):
        if figure != diff_fig:
            figure.axes[0].legend()
        figure.tight_layout()
        figure.savefig(out / (name + ".png"), dpi=150)
        plt.close(figure)
    save(out / "tespit_sonuc.json", result)
    save(out / "tespit_tablolar.md", "\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    for cmd in ("collect", "karma-tune", "karma-test", "tune", "report"):
        p = sub.add_parser(cmd)
        p.add_argument("--out", type=Path, required=True)
        if cmd == "collect":
            p.add_argument("--part", choices=PARTS, required=True)
        if cmd not in ("tune", "report"):
            p.add_argument("--models", type=Path, required=True)
            p.add_argument("--until", required=True)
            p.add_argument("--workers", type=int, default=11)
            p.add_argument("--topos", type=int)
    a = parser.parse_args()
    try:
        if a.cmd in ("tune", "report"):
            (tune if a.cmd == "tune" else report)(a.out)
        else:
            collect(a)
    except (ValueError, RuntimeError, OSError, KeyError, EOFError, BadZipFile, ImportError) as e:
        parser.exit(1, f"İşlem tamamlanamadı: {e}\n")


if __name__ == "__main__":
    main()
