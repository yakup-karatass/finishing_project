"""Figures and numbers for the 17 Dec 2026 Fuzzy-MAPPO v3 advisor report.

python fx_rapor.py --models ~/fxrun/models --ubuntu ../../results/stabilite_20261217/models --birlesim ~/fxrun/birlesim.jsonl --out DIR
Writes DIR/sekil/*.png and DIR/veri.json. The HTML/PDF is built by fx_rapor_html.py from veri.json.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.rl_ai import policies as P  # noqa: E402
from experiments.rl_ai import hizli_birlesim as HB  # noqa: E402

INK, MUTED, GRID = "#1f2933", "#6b7785", "#e3e7ec"
C_FZ, C_RL, C_FX = "#8a94a3", "#d08a2e", "#2f6db5"
C_FUSE = {"af@3": "#9b6bb5", "ca@3": "#4e9a8a", "ov@3": "#c4584a"}
plt.rcParams.update({"font.family": "Helvetica", "font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": .6, "axes.axisbelow": True})


def val_curve(path):
    rows = [json.loads(x) for x in Path(path).open()]
    v = [r for r in rows if "val" in r]
    return [r["it"] for r in v], [r["val"] for r in v], [100 * r["val_pick"] for r in v], [100 * r["val_agree"] for r in v]


def fig_training(models, ubuntu, out):
    fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.7))
    data = {}
    for k, base, color in (("rl", ubuntu, C_RL), ("fx", models, C_FX)):
        for s in (1, 2, 3):
            f = Path(base) / f"{k}_{s}" / "train.jsonl"
            if not f.exists():
                continue
            it, val, pick, agree = val_curve(f)
            if not it:
                continue
            data[f"{k}_{s}"] = dict(it=it, val=val, pick=pick, agree=agree)
            lab = ("Eski Fuzzy-MAPPO (rl, Ubuntu)" if k == "rl" else "Fuzzy-MAPPO v3 (fx, bu çalışma)") if s == 1 else None
            ax[0].plot(it, val, "-o", color=color, ms=3, lw=1.4, alpha=.9, label=lab)
            ax[1].plot(it, pick, "-o", color=color, ms=3, lw=1.4, alpha=.9)
    ax[0].set(xlabel="Eğitim turu", ylabel="Doğrulama teslim oranı (%)", xticks=[20, 40, 60, 80])
    ax[1].set(xlabel="Eğitim turu", ylabel="Saldırganı seçme oranı (%)", xticks=[20, 40, 60, 80])
    fig.legend(frameon=False, fontsize=7.5, loc="upper center", ncol=2)
    fig.tight_layout(rect=(0, 0, 1, .9)); fig.savefig(out / "egitim.png", dpi=220); plt.close(fig)
    return data


def fig_membership(models, out):
    names = ["Anlık güven", "Kesinlik", "Kötü kanıt payı", "En yüksek güvensizlik"]
    w0 = P.init_params("fx", 0)
    fig, ax = plt.subplots(1, 4, figsize=(7.2, 1.9), sharey=True)
    u = np.linspace(0, 1, 200); learned = {}
    for i, name in enumerate(names):
        ax[i].plot(u, 1 / (1 + np.exp(-(u - w0["c1"][i]) / math.exp(w0["s1"][i]))), "--", color=MUTED, lw=1.2, label="Başlangıç")
        for s in (1, 2, 3):
            f = Path(models) / f"fx_{s}" / "best.npz"
            if f.exists():
                w = dict(np.load(f))
                learned.setdefault(s, dict(c1=w["c1"].round(3).tolist(), slope=np.exp(w["s1"]).round(3).tolist(), stick=float(w["stick"])))
                ax[i].plot(u, 1 / (1 + np.exp(-(u - w["c1"][i]) / math.exp(w["s1"][i]))), color=C_FX, lw=1.3, alpha=.55 + .15 * s,
                           label="Öğrenilen" if s == 1 else None)
        ax[i].set_title(name, fontsize=8.5, color=INK); ax[i].set_xticks([0, .5, 1])
    ax[0].set_ylabel("“Yüksek” üyeliği")
    ax[0].legend(frameon=False, fontsize=7, loc="upper left")
    ax[0].axvline(.70, color=C_RL, lw=.8, ls=":"); ax[0].text(.67, .55, "grayhole\n0,70", fontsize=6.5, color=C_RL, ha="right")
    fig.tight_layout(); fig.savefig(out / "uyelik.png", dpi=220); plt.close(fig)
    return learned


def fusion(path, out, draws=10000):
    rows = [json.loads(x) for x in Path(path).open() if "error" not in x]
    rows = [r for r in rows if r.get("apdr") is not None]
    v = {(r["topo"], r["case"], r["policy"]): r for r in rows}
    full = [(t, c) for t in HB.TOPOS for c in HB.CASES if all((t, c, p) in v for p in HB.POLICIES)]
    tops = sorted({t for t, _ in full})
    pick = np.random.default_rng(1).integers(0, len(tops), (draws, len(tops)))

    def per_topo(p):
        return np.array([np.mean([v[t, c, p]["apdr"] for c in HB.CASES if (t, c) in full]) for t in tops])
    res = dict(hucre=len(full), yerlesim=len(tops), yontem={}, kosul={})
    for p in HB.POLICIES:
        a = per_topo(p)
        d = {}
        for ref in ("fz", "rl@3"):
            x = a - per_topo(ref); lo, hi = np.percentile(x[pick].mean(1), [2.5, 97.5]); d[ref] = [float(x.mean()), float(lo), float(hi)]
        res["yontem"][p] = dict(apdr=float(np.mean([v[k + (p,)]["apdr"] for k in full])),
                               agree=100 * sum(v[k + (p,)]["agree"] for k in full) / max(1, sum(v[k + (p,)]["contested"] for k in full)),
                               churn=float(np.mean([v[k + (p,)]["churn"] for k in full])), fark=d,
                               ms=float(np.mean([v[k + (p,)]["infer_ms"] for k in full if v[k + (p,)].get("infer_ms") is not None])))
    for c in HB.CASES:
        res["kosul"][c] = {p: float(np.mean([v[t, c, p]["apdr"] for t, cc in full if cc == c])) for p in HB.POLICIES}
    label = {"fz": "fz", "rl@3": "rl", "af@3": "AF", "ca@3": "CA", "ov@3": "ÖV"}
    color = {"fz": C_FZ, "rl@3": C_RL, **C_FUSE}
    fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.4))
    ps = list(HB.POLICIES)
    ax[0].bar([label[p] for p in ps], [res["yontem"][p]["apdr"] for p in ps], color=[color[p] for p in ps], width=.6)
    ax[0].set(ylabel="Saldırı altında teslim (%)", ylim=(50, 75))
    ax[1].bar([label[p] for p in ps], [res["yontem"][p]["churn"] for p in ps], color=[color[p] for p in ps], width=.6)
    ax[1].set(ylabel="Komşu değişimi / akış / s")
    for a in ax:
        a.grid(axis="x", visible=False)
    fig.tight_layout(); fig.savefig(out / "birlesim.png", dpi=220); plt.close(fig)
    return res


def ceiling(ubuntu_results):
    rows = [json.loads(x) for x in (ubuntu_results / "dogrulama.jsonl").open()]
    v = {(r["topo"], r["case"], r["policy"]): r["apdr"] for r in rows if r.get("apdr") is not None}
    cases = sorted({k[1] for k in v}); topos = sorted({k[0] for k in v})
    pairs = [(v[t, c, "fz"], v[t, c, "rl@3"], c) for t in topos for c in cases if (t, c, "fz") in v and (t, c, "rl@3") in v]
    fz = np.mean([a for a, _, _ in pairs]); rl = np.mean([b for _, b, _ in pairs]); run = np.mean([max(a, b) for a, b, _ in pairs])
    per = np.mean([max(np.mean([a for a, _, cc in pairs if cc == c]), np.mean([b for _, b, cc in pairs if cc == c])) for c in cases])
    return dict(fz=float(fz), rl=float(rl), kosul=float(per), kosu=float(run), n=len(pairs))


def main():
    ap = argparse.ArgumentParser()
    for k in ("--models", "--ubuntu", "--birlesim", "--out"):
        ap.add_argument(k, type=Path, required=True)
    a = ap.parse_args(); fig = a.out / "sekil"; fig.mkdir(parents=True, exist_ok=True)
    data = dict(egitim=fig_training(a.models, a.ubuntu, fig), uyelik=fig_membership(a.models, fig),
                birlesim=fusion(a.birlesim, fig), tavan=ceiling(a.ubuntu.parent))
    (a.out / "veri.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({k: data[k] for k in ("uyelik", "tavan")}, ensure_ascii=False))
    print(json.dumps(data["birlesim"]["yontem"], ensure_ascii=False))


if __name__ == "__main__":
    main()
