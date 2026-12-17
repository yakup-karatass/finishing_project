"""The confirmation rule of PLAN.md, "Değişiklik 4"."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from experiments.rl_ai import dogrulama as D


def rows(gain, topos=D.TOPOS):
    return [dict(topo=t, case=c, policy=p, apdr=60 + t % 5 + (gain(t) if p == "ai@1" else 0))
            for t in topos for c in D.CASES for p in D.POLICIES]


def test_plan_matches_stab_attack_cases():
    from experiments.rl_ai.suites import STAB
    jobs = list(D.jobs())
    assert set(D.CASES) == {c for c, o in STAB.items() if o.get("attack")}
    assert len(jobs) == 504 and {j["topo"] for j in jobs} == set(range(401, 425))


def test_decision_needs_interval_above_zero():
    assert D.analyze(rows(lambda t: 3 + t % 2))["karar"] == "ai"
    assert D.analyze(rows(lambda t: 8 if t % 2 else -6))["karar"] == "rl"
    assert D.analyze(rows(lambda t: -4))["karar"] == "rl"


def test_incomplete_data_decides_nothing():
    data = rows(lambda t: 5)
    data[0] = dict(topo=401, case=D.CASES[0], policy="fz", error="kesildi")
    out = D.analyze(data)
    assert out["karar"] == "eksik" and out["yerlesim"] == 23
