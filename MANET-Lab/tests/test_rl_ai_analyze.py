import csv
import json

import numpy as np
import pytest

from experiments.rl_ai import analyze as a


def row(policy, seed=1, **kwargs):
    return dict(dict(exp="scale", case="a", n=20, attack="none", topo=1,
                     seed=seed, policy=policy, pdr=75), **kwargs)


def write(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def test_paired_files_and_report(tmp_path, monkeypatch):
    first = write(tmp_path / "one", [
        row("fz", delay=None, apdr=60), row("fz", 2, pdr=90, delay=10),
        row("fz", 3, pdr=0), row("fz", 4, pdr=10, topo=2),
        row("fz", 5, pdr=0, case="b"), row("fz", 6, attack="grayhole"),
        row("fz", 7, exp="robust"), row("fz", 8, n=40)])
    failure = row("rl", 3, error="timeout")
    del failure["pdr"]
    second = write(tmp_path / "two", [
        row("rl", pdr=75.5, apdr=50, delay=7, agree=0, contested=0),
        row("rl", 2, pdr=80, delay=8), failure, dict(failure, case="b"),
        *(row("rl", i, pdr=100) for i in range(4, 10))])
    with second.open("ab") as stream:
        stream.write(b'{"exp":"sca')
    out = tmp_path / "out"
    monkeypatch.setattr(a, "figures", lambda *args: None)
    a.main([str(first), str(second), "--out", str(out)])
    with (out / "eslesmis.csv").open(encoding="utf-8") as stream:
        pdr, apdr, delay = csv.DictReader(stream)
    assert (pdr["pairs"], pdr["base_mean"], pdr["mean"]) == ("2", "82.5", "77.75")
    assert (pdr["wins"], pdr["ties"], pdr["losses"]) == ("0", "1", "1")
    assert apdr["pairs"] == "1" and apdr["delta"] == "-10.0"
    assert pdr["holm"] and apdr["holm"] and not delay["holm"]
    assert (delay["pairs"], delay["dropped"], delay["wins"]) == ("1", "1", "1")
    report = (out / "rapor.md").read_text(encoding="utf-8")
    assert "rl, n=20 → 2" in report and "satır sayısı 1" in report
    assert "ölçülemedi" in report and "örneklem küçük" in report
    with (out / "ozet.csv").open(encoding="utf-8") as stream:
        assert sum(int(r["failed"]) for r in csv.DictReader(stream)) == 2


def test_seeds_stay_together_for_bootstrap_and_sign_flips():
    pairs = [(row("rl", i, pdr=65 if i % 2 else 85), row("fz", i)) for i in range(40)]
    stats = a.compare(pairs, "pdr")
    assert stats["low"] == stats["high"] == stats["delta"] == 0
    pairs += [(row("rl", 41, topo=2, pdr=95), row("fz", 41, topo=2))]
    stats = a.compare(pairs, "pdr")
    assert stats["delta"] == pytest.approx(20 / 41)
    assert (stats["low"], stats["high"]) == (0, 20)
    assert stats == a.compare(pairs, "pdr")
    assert a.sign_flip(np.array([10, 10])) == pytest.approx(0.5, abs=0.02)


def test_holm_preserves_order_and_monotonicity():
    tests = [{"p": p} for p in (0.8, 0.02, 0.021, 0.9)]
    a.holm(tests)
    assert [t["holm"] for t in tests] == pytest.approx([1, 0.08, 0.08, 1])


@pytest.mark.parametrize("lo,hi,label", [
    (1, 2, "daha iyi"), (-2, -1, "daha kötü"),
    (-1, 1, "fark gösterilemedi"), (0, 1, "fark gösterilemedi"),
    (-1, 0, "fark gösterilemedi")])
def test_conclusion(lo, hi, label):
    assert a.conclusion(lo, hi, 5) == label
    assert a.conclusion(-hi, -lo, 4, delay=True) == label + ", örneklem küçük"


def test_ratios():
    assert all(v is None for v in a.pooled([{"contested": 0, "agree": 0}]).values())
    rows = [dict(agree=1, contested=1, det=dict(tp=1, fp=0, fn=0, tn=0)),
            dict(agree=0, contested=9, det=dict(tp=1, fp=2, fn=1, tn=6))]
    assert a.pooled(rows) == pytest.approx(dict(agreement=0.1, precision=0.5,
                                                recall=2/3, f1=4/7, fpr=0.25))


@pytest.mark.parametrize("rows", [[], [row("ai")], [row("fz")]])
def test_no_comparisons(tmp_path, rows):
    path = write(tmp_path / "input", rows)
    a.main([str(path), "--out", str(tmp_path)])
    assert not list(tmp_path.glob("*.png"))
    assert "Eşleşmiş veri yok" in (tmp_path / "rapor.md").read_text(encoding="utf-8")


def test_chart_data_uses_only_matched_means(tmp_path):
    path = write(tmp_path / "input", [
        row("ai", apdr=90, agree=2, contested=3), row("ai", 2, pdr=0),
        row("fz", pdr=78, apdr=85), row("fz", n=100, pdr=60),
        row("ai", n=100, pdr=70)])
    runs, failed, _ = a.read_rows([path])
    summary, paired = a.analyze(runs, failed, "ai")
    charts = {kind: data for (_, kind), data in a.chart_data(summary, paired).items()}
    assert charts["pdr"]["ai"] == [(20, 75, 75, 75), (100, 70, 70, 70)]
    assert charts["apdr"]["fz"] == [(20, 85, 85, 85)]
    assert charts["fark"]["pdr"] == [(20, 3, 3, 3), (100, -10, -10, -10)]
    assert charts["uyum"]["ai"][0][1] == pytest.approx(2/3)


def test_png_and_custom_baseline(tmp_path):
    pytest.importorskip("matplotlib")
    path = write(tmp_path / "input", [row("ai", apdr=90, agree=2, contested=3),
                                      row("fz", pdr=78, apdr=85)])
    a.main([str(path), "--out", str(tmp_path), "--baseline", "ai"])
    for kind in ("pdr", "apdr", "uyum", "fark"):
        png, = tmp_path.glob(f"{kind}_*.png")
        assert png.read_bytes().startswith(b"\x89PNG")
    assert "politika − ai" in (tmp_path / "rapor.md").read_text(encoding="utf-8")
