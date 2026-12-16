"""PLAN.md stability analysis. Run python stability.py ROWS.jsonl [...] --out DIR."""
import argparse
import json
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np

METHODS = ("fz", "fm", "rl", "ai")
NAMES = dict(fz="Yalnız Fuzzy", fm="Eski Fuzzy-MAPPO", rl="Fuzzy-MAPPO (RL etkin)",
             ai="Hafızalı Fuzzy-MAPPO (AI)", aodv="AODV", rl0="Eğitimsiz RL",
             ainf="Hafızalı model (bulanık girdiler kapalı)")


def policy_name(policy):
    code, _, seed = policy.partition("@")
    return NAMES.get(code, code) + (f" (tohum {seed})" if seed else "")


TRAINED = [f"{m}@{s}" for m in METHODS[2:] for s in range(1, 4)]
SCALE = ("sabit_bh", "sabit_gh25", "hareketli3_bh", "hareketli3_gh25")
CASES = dict(stab={50: SCALE + ("sabit_gh50", "sabit_yok", "hareketli1_bh", "hareketli5_bh", "hareketli3_yok")},
             olcek={100: SCALE, 200: SCALE[2:]}, uzun={100: ("uzun_bh", "uzun_gh25", "uzun_yok")},
             gecikme={50: tuple(f"gecikme{i}" for i in (0, 1, 2, 4))})
DRAWS, SEED = 10000, 42


def key(r):
    return r["exp"], r["case"], r["n"], r["topo"], r["seed"]


def method(r):
    return r["policy"].split("@")[0]


def groups(rows, by):
    result = defaultdict(list)
    for r in rows:
        result[by(r)].append(r)
    return result


def read_rows(paths):
    """Like analyze.read_rows, retaining failed identities to distinguish retries from holes."""
    runs, errors, skipped = {}, Counter(), 0
    for path in paths:
        with path.open("rb") as stream:
            for line in stream:
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                    k = (*key(r), r["policy"])
                    if None in k or not all(isinstance(x, str) for x in (k[0], k[1], k[-1])):
                        raise ValueError
                    if "error" in r:
                        errors[k] += 1
                    elif (r["attack"] is not None and np.isfinite(r["pdr"])
                          and (r["attack"] == "none" or np.isfinite(r["apdr"]))):
                        runs[k] = r
                    else:
                        raise ValueError
                except (ValueError, KeyError, TypeError):
                    skipped += 1
    return [runs[k] for k in sorted(runs)], errors, skipped


def coverage(rows, errors):
    """Infer the scheduled grid from observed (topology, simulation seed) blocks."""
    ok = {(*key(r), r["policy"]) for r in rows}
    seen = ok | errors.keys()
    for exp, keys in groups(seen, lambda k: k[0]).items():
        blocks = {(k[3], k[4]) for k in keys}
        policies = {k[-1] for k in keys}
        best = {"fz"} if exp == "gecikme" else {"fz", "fm"}
        for m in METHODS[2:]:
            best.update({p for p in policies if p.startswith(m + "@")} or {m + "@?"})
        cases = {(n, c) for n, names in CASES.get(exp, {}).items() for c in names}
        for n, c in sorted(cases | {(k[2], k[1]) for k in keys}):
            expected = best.copy()
            if exp == "stab":
                expected = {"fz", "fm", *TRAINED}
                if not c.endswith("_yok"):
                    expected.update(["rl0@1"])
            if c.endswith("_yok"):
                expected.add("aodv")
            for p in sorted(expected | {k[-1] for k in keys if k[1:3] == (c, n)}):
                ids = {(exp, c, n, t, s, p) for t, s in blocks}
                yield dict(exp=exp, case=c, n=n, policy=p, runs=len(ids & ok),
                           topologies=len({k[3] for k in ids & ok}),
                           failed=sum(errors[k] for k in ids), missing=len(ids - seen))


@lru_cache(maxsize=32)
def weights(n):
    return np.random.default_rng(SEED).multinomial(n, [1 / n] * n, DRAWS).astype(float)


def estimate(samples):
    """(topology, numerator, denominator) triples, preserving unequal cluster sizes."""
    totals = defaultdict(lambda: np.zeros(2))
    for t, a, b in samples:
        if a is not None and b is not None:
            totals[t] += (a, b)
    if not totals or not sum(b for a, b in totals.values()):
        return None
    data = np.array([totals[t] for t in sorted(totals)])
    num, den = (weights(len(data)) @ data).T
    lo, hi = np.percentile(num[den > 0] / den[den > 0], [2.5, 97.5])
    a, b = data.sum(axis=0)
    return dict(value=a / b, low=lo, high=hi, topologies=len(data))


def mean(rows, metric):
    return estimate((r["topo"], r.get(metric), 1) for r in rows)


def paired(rows):
    """Keep complete blocks among represented policies, including training seeds."""
    policies = {r["policy"] for r in rows}
    return [r for block in groups(rows, key).values() if {r["policy"] for r in block} == policies for r in block]


def difference(left, right):
    return estimate((k[3], left[k] - right[k], 1) for k in sorted(left.keys() & right.keys()))


def select(attack, clean, average=False):
    base = {key(r): r["pdr"] for r in clean if r["policy"] == "fz"}
    candidates, scores, eligible = {}, {}, []
    for m in METHODS:
        runs = [r for r in attack if method(r) == m]
        if not runs:
            continue
        means = {p: np.mean([r["apdr"] for r in g]) for p, g in groups(runs, lambda r: r["policy"]).items()}
        worst = min(means, key=lambda p: (means[p], p))
        seeds = set(means) if average else {worst}

        def values(rows, metric):
            selected = [r for r in rows if r["policy"] in seeds]
            return {k: np.mean([r[metric] for r in block]) for k, block in groups(selected, key).items()
                    if len(block) == len(seeds)}

        scores[m] = values(runs, "apdr")
        loss = difference(base, values(clean, "pdr"))
        passed = loss is not None and bool(loss["value"] <= 1)
        if passed:
            eligible.append(m)
        candidates[m] = dict(policies=sorted(seeds), seed_means=means, loss=loss, passed=passed,
                             score=estimate((k[3], v, 1) for k, v in scores[m].items()))
    eligible.sort(key=lambda m: -candidates[m]["score"]["value"])
    choice = gap = None
    reason = "Ön koşulu doğrulanan eşleşmiş aday bulunamadı."
    if len(eligible) == 1:
        choice = eligible[0]
        reason = f"Yalnız {choice} için ön koşul doğrulandığından bu yöntem seçildi."
    elif eligible:
        first, second = eligible[:2]
        gap = difference(scores[first], scores[second])
        if gap["low"] <= 0 <= gap["high"]:
            choice = min(eligible[:2], key=METHODS.index)
            reason = f"Farkın %95 güven aralığı sıfırı içerdiği için daha basit olan {choice} seçildi."
        else:
            choice = first
            reason = f"{first} en yüksek puanı aldı ve farkın %95 güven aralığı sıfırı dışladığı için seçildi."
    return dict(candidates=candidates, ranking=eligible, gap=gap, choice=choice, reason=reason)


def kaplan_meier(samples):
    """Topology, time and event indicator. Tied censors remain at risk for events."""
    if not samples:
        return [], None
    topo, time, _ = zip(*samples)
    times = sorted({0, *time})
    ids = {t: i for i, t in enumerate(sorted(set(topo)))}
    risk, deaths = np.zeros((2, len(ids), len(times)))
    for t, end, hit in samples:
        j = times.index(end)
        risk[ids[t], :j + 1] += 1
        deaths[ids[t], j] += hit
    w = np.vstack((np.ones(len(ids)), weights(len(ids))))
    at_risk = w @ risk
    survival = np.cumprod(1 - np.divide(w @ deaths, at_risk, out=np.zeros_like(at_risk), where=at_risk > 0), axis=1)
    low, high = np.percentile(survival[1:], [2.5, 97.5], axis=0)
    curve = [dict(time=t, value=v, low=l, high=h, topologies=len(ids), risk=int(a))
             for t, v, l, h, a in zip(times, survival[0], low, high, at_risk[0])]
    return curve, next((p["time"] for p in curve if p["value"] <= .5), None)


def describe(m, rows, result):
    cases = {c: mean(g, "apdr") for c, g in groups(rows, lambda r: r["case"]).items()}
    worst = min(cases, key=lambda c: cases[c]["value"])
    seeds = list(result["worst"]["candidates"][m]["seed_means"].values())
    apdr = [r["apdr"] for r in rows]
    result["stability"].append(dict(method=m, apdr=mean(rows, "apdr"), sd=np.std(seeds, ddof=1) if len(seeds) > 1 else None,
        p10=np.percentile(apdr, 10), collapse=estimate((r["topo"], r["apdr"] < 20, 1) for r in rows),
        case=worst, minimum=cases[worst], churn=mean(rows, "churn")))
    reactions = [(r["topo"], r["react"]) for r in rows if r.get("react")]
    latency = [v for _, a in reactions for v in a.get("pair_lat", [])]
    det = [(r["topo"], r["det"]) for r in rows if r.get("det")]
    result["detection"].append(dict(method=m,
        flagged=estimate((t, len(a["pair_lat"]), a["pairs"]) for t, a in reactions if a.get("pairs")),
        median=np.median(latency) if latency else None, p90=np.percentile(latency, 90) if latency else None,
        topologies=len({t for t, a in reactions if a.get("pair_lat")}),
        false_alarm=estimate((t, a["honest_flagged"], a["honest"]) for t, a in reactions if a.get("honest")),
        recall=estimate((t, d["tp"], d["tp"] + d["fn"]) for t, d in det if d["tp"] + d["fn"])))
    escape_summary(m, reactions, result)
    packet_series(m, rows, result)


def escape_summary(m, reactions, result):
    samples = [(t, limit if e is None else e, e is not None) for t, a in reactions
               for e, limit in zip(a.get("esc", []), a.get("esc_max", []))]
    curve, median = kaplan_meier(samples)
    if curve:
        shares = {f"s{s}": 1 - max((p for p in curve if p["time"] <= s), key=lambda p: p["time"])["value"]
                  for s in (1, 2, 5) if s <= curve[-1]["time"] or curve[-1]["value"] == 0}
        result["escape"].append(dict(method=m, median=median, curve=curve, topologies=curve[0]["topologies"],
                                     flows=len(samples), censored=sum(not e for _, _, e in samples), **shares))


def packet_series(m, rows, result):
    series = defaultdict(list)
    for r in rows:
        for s, sent, recv in r.get("series", []):
            series[s].append((r["topo"], sent, recv))
    for s, triples in sorted(series.items()):
        result["series"].append(dict(method=m, time=s,
            delivery=estimate((t, 100 * b, a) for t, a, b in triples),
            lost=estimate((t, a - b, 1) for t, a, b in triples) if s >= 0 else None))


def effects(rows):
    scores = {(key(r), r["policy"]): r["apdr"] for r in rows}
    for label, a, b, seeds in [("Öğrenme", "rl", "rl0", [1]), ("Bulanık katkı", "ai", "ainf", [1, 2, 3])]:
        for case in [*sorted({r["case"] for r in rows}), "Tümü"]:
            pairs = [(k[3], v - scores[k, f"{b}@{s}"], 1) for (k, p), v in scores.items() for s in seeds
                     if p == f"{a}@{s}" and (k, f"{b}@{s}") in scores and case in (k[1], "Tümü")]
            yield dict(effect=label, case=case, pairs=len(pairs), delta=estimate(pairs))


def delays(rows):
    # First pair policies at each lag, then match each nonzero lag to the same simulation at zero.
    for p, runs in groups(paired(rows), lambda r: r["policy"]).items():
        scores = {int(case.removeprefix("gecikme")): {(r["exp"], "gecikme", *key(r)[2:]): r["apdr"] for r in g}
                  for case, g in groups(runs, lambda r: r["case"]).items()}
        for lag, values in sorted(scores.items()):
            baseline = scores.get(0, {})
            common = values.keys() & baseline.keys()
            yield dict(policy=p, method=method(runs[0]), lag=lag, loss=difference(baseline, values),
                       apdr=estimate((k[3], values[k], 1) for k in sorted(common or values)))


def analyze(rows, errors=None, skipped=0):
    result = {k: [] for k in ("stability", "detection", "escape", "series", "mobility", "energy", "uzun", "olcek")}
    suites = groups(rows, lambda r: r["exp"])
    stab = suites["stab"]
    attack = [r for r in stab if r["attack"] != "none" and r.get("apdr") is not None]
    clean = [r for r in stab if r["attack"] == "none"]
    candidates = [r for r in attack if method(r) in METHODS]
    matched = paired(candidates)
    result.update(worst=select(matched, clean), average=select(matched, clean, True),
                  effects=list(effects(attack)), gecikme=list(delays([r for r in suites["gecikme"] if r.get("apdr") is not None])),
                  skipped=skipped, absent=[e for e in CASES if not suites[e]], draws=DRAWS, seed=SEED,
                  matched=len(matched), unmatched=len(candidates) - len(matched),
                  coverage=sorted(coverage(rows, errors or Counter()), key=lambda d: (d["exp"], d["n"], d["case"], d["policy"])))
    for m, runs in groups(matched, method).items():
        describe(m, runs, result)
    for exp in ("stab", "uzun", "olcek"):
        data = [r for r in suites[exp] if method(r) in METHODS or (r["policy"] == "aodv" and r["attack"] == "none")]
        for (n, c), block in groups(data, lambda r: (r["n"], r["case"])).items():
            for m, g in groups(paired(block), method).items():
                row = dict(n=n, case=c, method=m, pdr=mean(g, "pdr"),
                           apdr=mean(g, "apdr") if g[0]["attack"] != "none" else None)
                if exp == "stab":
                    speed = re.search(r"hareketli(\d+)", c)
                    result["mobility"].append(dict(row, speed=int(speed[1]) if speed else 0, kind=c.split("_")[-1]))
                else:
                    result[exp].append(dict(row, path_len=mean(g, "path_len"), policy=g[0]["policy"],
                                            scenario=f"{n} · {c}", delivery=row["pdr"] if g[0]["attack"] == "none" else row["apdr"]))
    for label, data in [("Saldırı", matched), ("Saldırısız", paired(clean))]:
        for m, g in groups(data, method).items():
            energy = estimate((r["topo"], r["energy"], r["recv"] * 512 * 8) for r in g
                              if r.get("energy") is not None and r.get("recv") is not None)
            result["energy"].append(dict(condition=label, method=m, energy=energy, delay=mean(g, "delay")))
    return result


def fmt(x):
    if x is None:
        return "–"
    if isinstance(x, dict):
        return f'{x["value"]:.4g} [{x["low"]:.4g}, {x["high"]:.4g}] ({x["topologies"]})'
    return f"{x:.4g}" if isinstance(x, float) else str(x).replace("|", "\\|")


def report(d):
    lines = ["# Yönlendirme kararlılığı", "",
             f'%95 güven aralıkları köşeli, topoloji sayıları normal parantezde. {d["draws"]} küme örneklemesi, tohum {d["seed"]}.',
             "Aynı deney, koşul, düğüm sayısı, yerleşim ve simülasyon tohumu eşleştirildi. Oranlar 0–1, PDR ve APDR yüzde.",
             f'Seçimde mevcut aday ve tohumların ortak saldırı koşuları kullanıldı. Eşleşen {d["matched"]}, eşleşmeyen {d["unmatched"]}.',
             f'Bozuk satır: {d["skipped"]}. Verisi olmayan takımlar: {", ".join(d["absent"]) or "yok"}.']

    def table(title, header, body, note=""):
        lines.extend(["", "## " + title, "", header, "|".join(["---"] * (header.count("|") + 1))])
        lines.extend("|".join(map(fmt, row)) for row in body)
        lines.extend(["", note])

    for mode, title in [("worst", "Seçim · en kötü eğitim tohumu"), ("average", "Duyarlılık · tohum ortalaması")]:
        a = d[mode]
        ranking = ", ".join(map(policy_name, a["ranking"])) or "–"
        reason = re.sub(r"\b(fz|fm|rl|ai)\b", lambda m: NAMES[m[0]], a["reason"])
        table(title, "Yöntem|Politikalar|Saldırısız kayıp (puan)|≤ 1 puan|APDR",
              ([NAMES[m], ", ".join(map(policy_name, r["policies"])), r["loss"], "Evet" if r["passed"] else "Hayır" if r["loss"] else "–", r["score"]]
               for m, r in a["candidates"].items()),
              f'Sıralama: {ranking}. İlk iki arasındaki fark (puan): {fmt(a["gap"])}. {reason}')
    sections = [
        ("stability", "Kararlılık", "Yöntem|APDR|Tohum SS|P10|Çöküş|En kötü koşul|APDR|Değişim/akış·s",
         "method apdr sd p10 collapse case minimum churn",
         "SS, tohum ortalamalarının örneklem standart sapmasıdır. SS ve P10, APDR ile aynı topolojileri kullanır. Çöküş, APDR < %20 demektir."),
        ("effects", "Öğrenme ve bulanık katkı", "Etki|Koşul|Çift|APDR farkı (puan)", "effect case pairs delta",
         "Öğrenme, RL etkin model ile eğitimsiz sürümünün farkıdır. Bulanık katkı, aynı tohumda hafızalı modelin bulanık girdileri açık ve kapalı sürümlerinin farkıdır."),
        ("mobility", "Hareketlilik", "Koşul|Hız (m/s)|Yöntem|PDR|APDR", "case speed method pdr apdr", ""),
        ("detection", "Tespit · trafik alan saldırganlar", "Yöntem|İşaretlenen oranı|Medyan (s)|P90 (s)|Süre topolojileri|Yanlış alarm|Tüm adaylarda duyarlılık",
         "method flagged median p90 topologies false_alarm recall",
         "Hafızalı Fuzzy-MAPPO (AI) saldırı olasılığını (≥ 0,5), diğer adaylar Mamdani riskini (≥ 0,60) kullanır. Süreler yalnız işaretlenen çiftler içindir."),
        ("escape", "Kaçış · Kaplan–Meier", "Yöntem|Topoloji|Akış|Sansürlü|Medyan (s)|1 s|2 s|5 s",
         "method topologies flows censored median s1 s2 s5", "Oranlar belirtilen sürede kaçan akışları gösterir. İzlem dışı süreler boş bırakıldı."),
        ("gecikme", "Yapay gecikme", "Politika|Süre (s)|APDR|0 saniyeye göre kayıp (puan)", "policy lag apdr loss",
         "Her gecikmede politikalar eşleştirildi. APDR için varsa gecikmesiz koşuyla eşleşen kayıtlar kullanıldı."),
        ("series", "Saldırıya göre zaman", "Yöntem|Saniye|Teslim (%)|Kayıp paket/s", "method time delivery lost", ""),
        ("energy", "Enerji ve gecikme", "Koşul|Yöntem|J/teslim edilen bit|Gecikme (ms)", "condition method energy delay", "Paket yükü 512 bayt."),
        *((e, title, "Düğüm|Koşul|Politika|PDR|APDR|Yol (atlama)", "n case policy pdr apdr path_len", "")
          for e, title in [("uzun", "Köşeden köşeye"), ("olcek", "Ölçek")]),
        ("coverage", "Koşu dökümü", "Deney|Düğüm|Koşul|Politika|Başarılı|Topoloji|Hata|Eksik",
         "exp n case policy runs topologies failed missing",
         "Eksikler, takımda gözlenen yerleşim ve simülasyon tohumu çiftlerine göredir. Hatalar tekrarları içerir. @? bilinmeyen eğitim tohumudur.")]
    for name, title, header, fields, note in sections:
        if d[name]:
            table(title, header, ([policy_name(r[f]) if f in ("method", "policy") else
                                   "pencerede ulaşılmadı" if name == "escape" and f == "median" and r[f] is None
                                   else r.get(f) for f in fields.split()] for r in d[name]), note)
    return "\n".join(lines) + "\n"


STYLES = dict(fz=("#0072B2", "o"), fm=("#D55E00", "s"), rl=("#009E73", "^"),
              ai=("#CC79A7", "D"), aodv=("#222222", "X"))


def render(out, name, panels, xlabel, step):
    from matplotlib.figure import Figure

    fig = Figure(figsize=(7.2, 2.65 * len(panels) + 1.15), constrained_layout=True)
    axes = fig.subplots(len(panels), squeeze=False)[:, 0]
    handles = {}
    for ax, (title, x, y, rows) in zip(axes, panels):
        categories = sorted({r[x] for r in rows}, key=METHODS.index if x == "method" else None)
        discrete = isinstance(categories[0], str)
        for i, (m, (color, marker)) in enumerate(STYLES.items()):
            points = [(r[x], r[y]) for r in sorted(rows, key=lambda r: r[x]) if r["method"] == m]
            if not points:
                continue
            offset = (i - 2) * .12 if x == "scenario" else 0
            xs = [categories.index(t) + offset if discrete else t for t, _ in points]
            v, lo, hi = ([p[k] for _, p in points] for k in ("value", "low", "high"))
            line, = ax.plot(xs, v, marker=marker, color=color, label=NAMES[m], markersize=5,
                            markevery=max(1, len(xs) // 15), linestyle="none" if discrete else "-",
                            drawstyle="steps-post" if step else "default")
            handles[m] = line
            if discrete or len(xs) <= 5:
                ax.vlines(xs, lo, hi, color=color, linewidth=1.4)
                for ends in (lo, hi):
                    ax.plot(xs, ends, "_", color=color)
            else:
                ax.fill_between(xs, lo, hi, color=color, alpha=.15, step="post" if step else None)
        if discrete:
            labels = [c.replace(" · ", "\n").replace("hareketli3", "H3").replace("sabit", "S").replace("uzun_", "")
                      .replace("gh25", "G25").replace("bh", "K").replace("_", " ") for c in categories]
            if x == "method":
                labels = [NAMES[c].replace(" (", "\n(").replace("Hafızalı ", "Hafızalı\n") for c in categories]
            ax.set_xticks(range(len(labels)), labels, fontsize=9)
            ax.set_xlim(-.5, len(labels) - .5)
        elif len(categories) <= 5:
            ax.set_xticks(categories)
        if y in ("pdr", "apdr", "delivery"):
            # A packet received in the next time bin can push that bin above 100%.
            ax.set_ylim(0, max(100, max(r[y]["high"] for r in rows)))
        ax.set_title(title, fontsize=11)
        ax.grid(axis="y", alpha=.25)
    axes[-1].set_xlabel(xlabel)
    if panels[0][1] != "method":
        axes[0].legend(handles=[handles[m] for m in STYLES if m in handles], ncol=2, loc="lower center",
                       bbox_to_anchor=(.5, 1.16), frameon=False, fontsize=9)
    fig.suptitle("Topoloji kümelerine göre %95 güven aralığı", fontsize=10)
    for suffix in ("png", "svg"):
        fig.savefig(out / f"{name}.{suffix}", dpi=200)


def figures(out, d):
    def draw(name, panels, xlabel, step=False):
        panels = [(title, x, y, [r for r in data if r.get(y)]) for title, x, y, data in panels]
        panels = [p for p in panels if p[3]]
        if panels:
            render(out, name, panels, xlabel, step)

    draw("kararlilik", [("Saldırı sırasında teslim (%)", "method", "apdr", d["stability"])], "Yöntem")
    draw("hareket", [(title, "speed", metric, [r for r in d["mobility"] if r["kind"] == kind])
                     for kind, metric, title in [("yok", "pdr", "Saldırısız · PDR (%)"), ("bh", "apdr", "Kara delik · APDR (%)"),
                                                 ("gh25", "apdr", "Gri delik %25 · APDR (%)")]], "Hız (m/s)")
    curve = [dict(method=r["method"], time=p["time"], survival=p) for r in d["escape"] for p in r["curve"]]
    draw("kacis", [("Saldırganı hâlâ kullanan akışların oranı", "time", "survival", curve)], "İlk temastan sonra (s)", True)
    draw("gecikme", [("Saldırı sırasında teslim (%)", "lag", "apdr", d["gecikme"]),
                      ("Gecikmesiz koşuya göre kayıp (puan)", "lag", "loss", d["gecikme"])], "Yapay gecikme (s)")
    for name, metric, title in [("kayip", "lost", "Saniyede kaybedilen paket"), ("toparlanma", "delivery", "Teslim oranı (%)")]:
        draw(name, [(title, "time", metric, d["series"])], "Saldırı başlangıcına göre zaman (s)")
    for exp in ("uzun", "olcek"):
        draw(exp, [("Teslim (%) · saldırıda APDR, saldırısız PDR", "scenario", "delivery", d[exp]),
                   ("Yol uzunluğu (atlama)", "scenario", "path_len", d[exp])],
             "Düğüm ve koşul · K kara delik, G25 gri delik %25" +
             ("\nS sabit, H3 hareketli (3 m/s)" if exp == "olcek" else ""))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rows", nargs="+", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    d = analyze(*read_rows(args.rows))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "sonuc.json").write_text(json.dumps(d, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    (args.out / "tablolar.md").write_text(report(d), encoding="utf-8")
    print("Bozuk satır:", d["skipped"], "Verisiz:", ", ".join(d["absent"]) or "-")
    for r in d["coverage"]:
        if r["failed"] or r["missing"]:
            print(r["exp"], r["n"], r["case"], r["policy"], "hata", r["failed"], "eksik", r["missing"])
    figures(args.out, d)


if __name__ == "__main__":
    main()
