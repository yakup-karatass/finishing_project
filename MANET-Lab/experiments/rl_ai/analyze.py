"""Paired MANET evaluation with topology-level resampling."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np


GROUP = ("exp", "case", "n", "attack", "policy")
KEY = ("exp", "case", "n", "attack", "topo", "seed")
METRICS = {"pdr": "PDR", "apdr": "Saldırı PDR", "delay": "Gecikme (ms)"}
SUMMARY = (*GROUP, "runs", "failed", "agreement", "precision", "recall", "f1", "fpr")
PAIRED = (*GROUP, "baseline", "metric", "pairs", "dropped", "topologies",
          "mean", "base_mean", "delta", "low", "high", "p", "holm",
          "wins", "ties", "losses", "mean_low", "mean_high", "base_low", "base_high")


def read_rows(paths):
    runs, failures, skipped = {}, Counter(), 0
    for path in paths:
        with path.open("rb") as stream:
            for line in stream:
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    skipped += 1
                    continue
                if not isinstance(row, dict):
                    skipped += 1
                elif "error" in row:
                    failures[tuple(row.get(k, "?") for k in GROUP)] += 1
                elif any(row.get(k) is None for k in (*KEY, "policy", "pdr")):
                    skipped += 1
                else:
                    key = tuple(row[k] for k in KEY)
                    runs[key, row["policy"]] = row
    return runs, failures, skipped


def pooled(rows):
    def ratio(a, b):
        return a / b if b else None

    counts = Counter()
    for row in rows:
        counts.update(row.get("det") or {})
    tp, fp, fn, tn = (counts[k] for k in ("tp", "fp", "fn", "tn"))
    measured = [r for r in rows if r.get("agree") is not None and r.get("contested")]
    return dict(agreement=ratio(sum(r["agree"] for r in measured),
                                sum(r["contested"] for r in measured)),
                precision=ratio(tp, tp + fp), recall=ratio(tp, tp + fn),
                f1=ratio(2 * tp, 2 * tp + fp + fn), fpr=ratio(fp, fp + tn))


def bootstrap(totals, sizes):
    """Sample whole clusters, retaining the original row weights within each."""
    rng = np.random.default_rng(42)
    samples = []
    for _ in range(20):
        ids = rng.integers(len(sizes), size=(500, len(sizes)))
        samples.append(totals[ids].sum(axis=1) / sizes[ids].sum(axis=1)[:, None])
    return np.percentile(np.vstack(samples), [2.5, 97.5], axis=0)


def sign_flip(deltas):
    rng = np.random.default_rng(42)
    threshold = abs(deltas.sum())
    hits = 0
    for _ in range(40):
        signs = rng.choice([-1, 1], size=(500, len(deltas)))
        hits += np.count_nonzero(abs((signs * deltas).sum(axis=1)) >= threshold)
    return (hits + 1) / 20001


def compare(pairs, metric):
    valid = [(r["topo"], r[metric], b[metric]) for r, b in pairs
             if r.get(metric) is not None and b.get(metric) is not None]
    result = dict(metric=metric, pairs=len(valid), dropped=len(pairs) - len(valid),
                  topologies=0)
    if not valid:
        return result
    topo, policy, base = zip(*valid)
    _, ids, sizes = np.unique(topo, return_inverse=True, return_counts=True)
    delta = np.subtract(policy, base)
    values = np.column_stack((policy, base, delta))
    totals = np.zeros((len(sizes), 3))
    np.add.at(totals, ids, values)
    low, high = bootstrap(totals, sizes)
    score = -delta if metric == "delay" else delta
    margin = 0 if metric == "delay" else 0.5
    result.update(topologies=len(sizes), mean=np.mean(policy), base_mean=np.mean(base),
                  delta=delta.mean(), low=low[2], high=high[2], p=sign_flip(totals[:, 2]),
                  mean_low=low[0], mean_high=high[0], base_low=low[1], base_high=high[1],
                  wins=np.sum(score > margin), ties=np.sum(abs(score) <= margin),
                  losses=np.sum(score < -margin))
    return result


def holm(tests):
    previous = 0
    for i, test in enumerate(sorted(tests, key=lambda t: t["p"])):
        previous = min(1, max(previous, (len(tests) - i) * test["p"]))
        test["holm"] = previous


def analyze(runs, failures, baseline):
    groups = defaultdict(list)
    for (key, policy), row in sorted(runs.items()):
        groups[key[:4] + (policy,)].append((row, runs.get((key, baseline))))
    summary, comparisons = [], []
    def order(group):
        exp, case, n, attack, policy = group
        return exp, case, attack, n if isinstance(n, int) else -1, policy

    for group in sorted(groups.keys() | failures.keys(), key=order):
        info = dict(zip(GROUP, group))
        rows = [r for r, _ in groups[group]]
        summary.append(dict(info, runs=len(rows), failed=failures[group], **pooled(rows)))
        if rows and group[-1] != baseline:
            pairs = [(r, b) for r, b in groups[group] if b is not None]
            for metric in METRICS:
                comparisons.append(dict(info, baseline=baseline, **compare(pairs, metric)))
    holm([t for t in comparisons if t["metric"] != "delay" and t["pairs"]])
    return summary, comparisons


def conclusion(low, high, topologies, delay=False):
    if delay:
        low, high = -high, -low
    label = "daha iyi" if low > 0 else "daha kötü" if high < 0 else "fark gösterilemedi"
    return label + (", örneklem küçük" if topologies < 5 else "")


def fmt(x):
    return "–" if x is None else f"{x:.4g}"


def scenario(row):
    return f"{row['exp']} / {row['case']} / {row['attack']}".replace("|", "\\|")


def report(summary, comparisons, baseline, skipped):
    lines = ["# Ağ büyüdükçe politika etkisi", "",
             f"Fark = politika − {baseline}. rl etkin RL, ai hafif yapay zekâ, fz yalnız bulanık mantık.",
             "PDR ve saldırı PDR farkları yüzde puandır. Gecikmede düşük değer iyidir.",
             "Topolojiler yeniden örneklenerek %95 güven aralığı (GA) hesaplandı.",
             "p değerleri için farkların işareti topoloji bazında rastgele çevrildi.",
             "Holm düzeltmesi tüm PDR ve saldırı PDR testlerini kapsar.",
             "G/B/M galibiyet, beraberlik ve mağlubiyettir. PDR için ±0,5 puan beraberliktir.",
             f"Eksik veya bozuk satır sayısı {skipped}.", "",
             "Deney / durum / saldırı|n|Politika|Ölçüt|Çift|Eksik ölçümden elenen|Topoloji|Ortalama|Referans|Fark|%95 GA|p|Holm p|G/B/M|Sonuç",
             "|".join(["---"] * 15)]
    for t in comparisons:
        cells = [scenario(t), t["n"], t["policy"], METRICS[t["metric"]],
                 t["pairs"], t["dropped"], t["topologies"]]
        if t["pairs"]:
            cells.extend([fmt(t["mean"]), fmt(t["base_mean"]), fmt(t["delta"]),
                          f'[{fmt(t["low"])}, {fmt(t["high"])}]', fmt(t["p"]),
                          fmt(t.get("holm")), f'{t["wins"]}/{t["ties"]}/{t["losses"]}',
                          conclusion(t["low"], t["high"], t["topologies"], t["metric"] == "delay")])
        else:
            cells.extend(["–"] * 7 + ["eşleşme yok"])
        lines.append("|".join(map(str, cells)))
    if not any(t["pairs"] for t in comparisons):
        lines.extend(["", "Eşleşmiş veri yok."])
    lines.extend(["", "## Uyum ve tespit", "",
                  "Deney / durum / saldırı|n|Politika|Bulanık mantıkla uyum|Kesinlik|Duyarlılık|F1|Yanlış pozitif oranı",
                  "|".join(["---"] * 8)])
    failed = Counter()
    for r in summary:
        if r["failed"]:
            failed[r["policy"], r["n"]] += r["failed"]
        if r["runs"]:
            agreement = "ölçülemedi" if r["agreement"] is None else fmt(r["agreement"])
            lines.append("|".join([scenario(r), str(r["n"]), r["policy"], agreement,
                                   *(fmt(r[k]) for k in SUMMARY[-4:])]))
    lines.extend(["", "## Başarısız koşular", ""])
    lines.extend([f"- {p}, n={n} → {count}" for (p, n), count in failed.items()] or ["Yok."])
    return "\n".join(lines) + "\n"


def chart_data(summary, comparisons):
    charts = defaultdict(lambda: defaultdict(list))
    for r in summary:
        if r["agreement"] is not None:
            charts[scenario(r), "uyum"][r["policy"]].append((r["n"], r["agreement"], None, None))
    for t in comparisons:
        if not t["pairs"] or t["metric"] == "delay":
            continue
        title = f'{scenario(t)} · {t["policy"]} ve {t["baseline"]}'
        chart = charts[title, t["metric"]]
        chart[t["policy"]].append((t["n"], t["mean"], t["mean_low"], t["mean_high"]))
        chart[t["baseline"]].append((t["n"], t["base_mean"], t["base_low"], t["base_high"]))
        charts[title, "fark"][t["metric"]].append((t["n"], t["delta"], t["low"], t["high"]))

    return charts


def figures(out, summary, comparisons):
    charts = chart_data(summary, comparisons)
    if not charts:
        return
    from matplotlib.figure import Figure

    colors = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#000000", "#E69F00", "#56B4E9"]
    labels = dict(pdr="PDR (%)", apdr="Saldırı sırasında PDR (%)",
                  uyum="Bulanık mantıkla uyum oranı", fark="Eşleşmiş fark (yüzde puan)")
    for i, ((title, kind), series) in enumerate(charts.items()):
        fig = Figure(figsize=(8, 4.5))
        ax = fig.subplots()
        if kind == "fark":
            ax.axhline(0, color="gray", linestyle="--")
        for j, (name, points) in enumerate(series.items()):
            x, y, lo, hi = zip(*sorted(points))
            color = colors[j % len(colors)]
            ax.plot(x, y, marker="os^DvPX"[j % 7], color=color, label=METRICS.get(name, name))
            if kind != "uyum":
                ax.vlines(x, lo, hi, color=color)
                for ends in (lo, hi):
                    ax.plot(x, ends, "_", color=color)
        ax.set(title=title, xlabel="Düğüm sayısı", ylabel=labels[kind])
        ax.legend()
        fig.savefig(out / f"{kind}_{i}.png", dpi=150, bbox_inches="tight")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", nargs="+", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--baseline", default="fz")
    args = parser.parse_args(argv)
    runs, failures, skipped = read_rows(args.results)
    summary, paired = analyze(runs, failures, args.baseline)
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    for name, fields, rows in [("ozet", SUMMARY, summary), ("eslesmis", PAIRED, paired)]:
        with (out / f"{name}.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
    (out / "rapor.md").write_text(report(summary, paired, args.baseline, skipped), encoding="utf-8")
    figures(out, summary, paired)


if __name__ == "__main__":
    main()
