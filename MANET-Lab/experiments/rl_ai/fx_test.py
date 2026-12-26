"""Fuzzy-MAPPO v3 (fx) test on fresh topologies. Rule: PLAN.md "Değişiklik 6", written before any fx test result.

python fx_test.py run --models DIR --out FILE --until HH:MM [--workers 7]
python fx_test.py analyze FILE [--json OUT]
DIR holds rl_{1,2,3}/best.npz (Ubuntu-trained) and fx_{1,2,3}/best.npz.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

TOPOS = range(501, 525)
LEARNED = {"rl": (1, 2, 3), "fx": (1, 2, 3)}
POLICIES = ("fz", *(f"{k}@{s}" for k, seeds in LEARNED.items() for s in seeds), "fx0@1")
ATTACK = ("sabit_bh", "sabit_gh50", "sabit_gh25", "hareketli1_bh", "hareketli3_bh", "hareketli5_bh", "hareketli3_gh25")
CLEAN = ("sabit_yok", "hareketli3_yok")


def jobs():
    from experiments.rl_ai.suites import STAB
    for t in TOPOS:  # one topology block after another, so a partial night still yields complete topologies
        for case in ATTACK + CLEAN:
            for p in POLICIES:
                yield dict(exp="fx_test", case=case, n=50, attack=STAB[case].get("attack", "none"), topo=t, seed=t, policy=p,
                           opt={"energy": 2000.0, **STAB[case]}, lag=0.0)


def analyze(rows, draws=10000):
    """Topology-clustered bootstrap over complete topologies; applies the pre-registered rule when all 24 are complete."""
    rows = [r for r in rows if "error" not in r]
    val = {(r["topo"], r["case"], r["policy"]): (r["apdr"] if r["case"] in ATTACK else r["pdr"]) for r in rows
           if (r.get("apdr") if r["case"] in ATTACK else r.get("pdr")) is not None}
    churn = {}
    for r in rows:
        if r["case"] in ATTACK and r.get("churn") is not None:
            churn.setdefault(r["policy"], []).append(r["churn"])
    full = [t for t in TOPOS if all((t, c, p) in val for c in ATTACK + CLEAN for p in POLICIES)]
    out = dict(yerlesim=len(full), tam=len(full) == len(TOPOS), karar="eksik")
    if not full:
        return out
    att = {p: np.array([[val[t, c, p] for c in ATTACK] for t in full]) for p in POLICIES}   # topology x case
    clean = {p: np.array([[val[t, c, p] for c in CLEAN] for t in full]).mean(1) for p in POLICIES}
    pick = np.random.default_rng(1).integers(0, len(full), (draws, len(full)))

    def stat(v):
        lo, hi = np.percentile(v[pick].mean(1), [2.5, 97.5])
        return dict(value=round(float(v.mean()), 3), low=round(float(lo), 3), high=round(float(hi), 3))

    seed_means = {p: float(att[p].mean()) for p in POLICIES}
    worst = {k: min((f"{k}@{s}" for s in seeds), key=seed_means.get) for k, seeds in LEARNED.items()}
    rep = {"fz": "fz", **worst}
    out["tohum_ortalamalari"] = {p: round(m, 3) for p, m in seed_means.items()}
    out["temsilci"] = rep
    out["saldirisiz_pdr"] = {p: round(float(clean[p].mean()), 3) for p in POLICIES}
    out["on_kosul_fx_kaybi"] = stat(clean["fz"] - clean[worst["fx"]])
    out["degisim_akis_saniye"] = {p: round(float(np.mean(v)), 3) for p, v in churn.items()}
    pairs = {"fx-fz": (worst["fx"], "fz"), "fx-rl": (worst["fx"], worst["rl"]), "rl-fz": (worst["rl"], "fz"), "fx-fx0": ("fx@1", "fx0@1")}
    for name, part in [("hepsi", None), *[(c, i) for i, c in enumerate(ATTACK)]]:
        cut = (lambda p: att[p].mean(1)) if part is None else (lambda p, i=part: att[p][:, i])
        out[name] = dict(teslim={k: stat(cut(p)) for k, p in rep.items()},
                         fark={n: stat(cut(a) - cut(b)) for n, (a, b) in pairs.items()},
                         fx_onde_rl=int((cut(worst["fx"]) > cut(worst["rl"])).sum()), fx_onde_fz=int((cut(worst["fx"]) > cut("fz")).sum()))
    if out["tam"]:
        ok = out["on_kosul_fx_kaybi"]["value"] <= 1.0
        beats_fz = out["hepsi"]["fark"]["fx-fz"]["low"] > 0
        not_worse = out["hepsi"]["fark"]["fx-rl"]["low"] > -1
        out["kural"] = dict(on_kosul=ok, fx_fz_ustun=beats_fz, fx_rl_esdeger_veya_iyi=not_worse)
        out["karar"] = "fx" if ok and beats_fz and not_worse else "rl"
    return out


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("run"); a.add_argument("--models", type=Path, required=True); a.add_argument("--out", type=Path, required=True)
    a.add_argument("--until", required=True); a.add_argument("--workers", type=int, default=7)
    b = sub.add_parser("analyze"); b.add_argument("file", type=Path); b.add_argument("--json", type=Path)
    a = ap.parse_args()
    if a.cmd == "run":
        from experiments.rl_ai.evaluate import SEC_PER_NODE, schedule
        from experiments.rl_ai.suites import run
        from experiments.rl_ai.train import deadline
        todo = [j | {"models": str(a.models)} for j in jobs()]
        schedule(run, todo, a.out, a.workers, deadline(a.until), lambda j: SEC_PER_NODE * j["n"])
        return
    text = json.dumps(analyze(map(json.loads, a.file.open(encoding="utf8"))), ensure_ascii=False, indent=1)
    print(text)
    if a.json:
        a.json.write_text(text, encoding="utf8")


if __name__ == "__main__":
    main()
