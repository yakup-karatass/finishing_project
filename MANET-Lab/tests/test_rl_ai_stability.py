"""Synthetic suite rows only. No simulator, training files or network access."""
import json
import struct

import pytest

from experiments.rl_ai import stability as s


def row(policy, apdr=60, topo=101, case="sabit_bh", **fields):
    attack = "none" if case.endswith("yok") else "grayhole" if "gh" in case else "blackhole"
    return dict(dict(exp="stab", case=case, n=50, topo=topo, seed=topo, policy=policy, attack=attack,
                     apdr=apdr if attack != "none" else None, pdr=90, churn=.25, delay=8,
                     recv=10, energy=1, path_len=5), **fields)


def trial(scores, clean=None):
    return [r for p, values in scores.items() for i, v in enumerate(values, 101)
            for r in (row(p, v, i), row(p, topo=i, case="sabit_yok", pdr=(clean or {}).get(p, 90)))]


def test_worst_seed_is_global_and_average_is_a_separate_decision():
    rows = trial({"fz": [51, 51], "fm": [55, 55], "rl@1": [99, 50], "rl@2": [40, 64], "ai@1": [40, 40]})
    result = s.analyze(rows)
    worst, avg = result["worst"], result["average"]
    assert worst["candidates"]["rl"]["policies"] == ["rl@2"]
    assert worst["choice"] == "fm"
    assert worst["ranking"] == ["fm", "rl", "fz", "ai"]
    assert worst["gap"] == dict(value=3, low=-9, high=15, topologies=2)
    assert avg["choice"] == "rl"
    assert avg["candidates"]["rl"]["score"]["value"] == 63.25
    table = {r["method"]: r for r in result["stability"]}
    assert table["fz"]["sd"] is None
    assert table["rl"]["sd"] == pytest.approx(22.5 / 2**.5)
    assert table["rl"]["p10"] == 43


@pytest.mark.parametrize("simple,complex_", [("fz", "fm"), ("fm", "rl@1"), ("rl@1", "ai@1")])
def test_zero_endpoint_selects_simpler_of_top_two(simple, complex_):
    rows = trial({"fz": [20, 20], simple: [50, 50], complex_: [50, 60]})
    result = s.analyze(rows)["worst"]
    assert result["gap"]["low"] == 0
    assert result["choice"] == simple.split("@")[0]
    assert "daha basit" in result["reason"]


def test_precondition_inclusive_and_matched_to_fuzzy():
    rows = trial({"fz": [50], "rl@1": [90], "fm": [70]}, {"rl@1": 88.9, "fm": 89})
    rows += [row("rl@1", topo=102, case="sabit_yok", pdr=100)]
    result = s.analyze(rows)["worst"]
    assert result["choice"] == "fm"
    assert result["candidates"]["rl"]["passed"] is False
    assert result["candidates"]["fm"]["loss"]["value"] == 1
    assert s.analyze([row("fz"), row("fm")])["worst"]["choice"] is None


def test_topology_clusters_preserve_row_weights_and_simulation_seeds():
    samples = [(1, -10, 1), (1, 10, 1)] * 20 + [(2, 20, 1)]
    expected = dict(value=20 / 41, low=0, high=20, topologies=2)
    assert s.estimate(samples) == expected == s.estimate(reversed(samples))
    rows = trial({"fz": [51, 51], "fm": [61, 61]})
    rows += [row("fm", 0, seed=999), row("fz", 100, seed=998)]
    assert s.analyze(rows)["worst"]["gap"]["value"] == 10


def test_censoring_tied_times_and_unreached_median():
    curve, median = s.kaplan_meier([(1, 1, True), (2, 1, False), (2, 2, True), (3, 5, False)])
    assert [p["risk"] for p in curve] == [4, 4, 2, 1]
    assert [p["value"] for p in curve] == [1, .75, .375, .375]
    assert median == 2
    d = s.analyze([row("fz", react=dict(esc=[1, None, None], esc_max=[6, 2, 6]))])
    escape, = d["escape"]
    assert escape["median"] is None and escape["censored"] == 2
    assert [escape[k] for k in ("s1", "s2", "s5")] == pytest.approx([1/3] * 3)
    assert "pencerede ulaşılmadı" in s.report(d)


def test_detection_ratio_of_sums_recovery_and_energy():
    a = row("fz", 19, react=dict(pair_lat=[1, 3], pairs=3, honest=20, honest_flagged=2),
            det=dict(tp=1, fn=4), series=[[-1, 10, 9], [0, 10, 6]])
    b = row("fz", 20, 102, react=dict(pair_lat=[], pairs=1, honest=5, honest_flagged=0),
            det=dict(tp=2, fn=3), series=[[0, 90, 84]], recv=0)
    d = s.analyze([a, b])
    det, = d["detection"]
    assert det["flagged"]["value"] == .5
    assert det["median"] == 2 and det["p90"] == pytest.approx(2.8)
    assert det["false_alarm"]["value"] == .08 and det["recall"]["value"] == .3
    before, after = d["series"]
    assert before["lost"] is None and after["lost"]["value"] == 5
    assert after["delivery"]["value"] == 90
    assert d["energy"][0]["energy"]["value"] == 2 / (10 * 512 * 8)
    assert d["stability"][0]["collapse"]["value"] == .5


def test_paired_controls_by_training_seed_case_and_simulation_seed():
    rows = [row("rl@1", 55), row("rl0@1", 50), row("rl@2", 99), row("ai@1", 70),
            row("ainf@1", 61), row("ai@2", 40), row("ainf@2", 90, seed=2), row("ai@4", 90), row("ainf@4", 80),
            row("ai@3", 52, case="sabit_gh25"), row("ainf@3", 51, case="sabit_gh25")]
    effects = {(e["effect"], e["case"]): e for e in s.analyze(rows)["effects"]}
    assert effects["Öğrenme", "Tümü"]["delta"]["value"] == 5
    assert effects["Bulanık katkı", "sabit_bh"]["delta"]["value"] == 9
    assert effects["Bulanık katkı", "Tümü"]["pairs"] == 2
    assert effects["Bulanık katkı", "Tümü"]["delta"]["value"] == 5


def test_missing_failures_retry_and_partial_cli(tmp_path, monkeypatch, capsys):
    a, b = tmp_path / "a", tmp_path / "b"
    rows = trial({"fz": [60, 60], "fm": [70]}) + [row("fm", topo=102, error="timeout")]
    a.write_text("".join(json.dumps(r) + "\n" for r in rows) + "{broken")
    b.write_text(json.dumps(row("fz", error="retry")) + "\n" + json.dumps(rows[0]))
    monkeypatch.setattr(s, "figures", lambda *args: None)
    s.main([str(a), str(b), "--out", str(tmp_path)])
    d = json.loads((tmp_path / "sonuc.json").read_text(encoding="utf-8"))
    assert d["absent"] == ["olcek", "uzun", "gecikme"] and d["skipped"] == 1
    assert d["worst"]["gap"]["topologies"] == 1
    assert (d["matched"], d["unmatched"]) == (2, 1)
    coverage = {(r["case"], r["policy"]): r for r in d["coverage"]}
    assert coverage["sabit_bh", "fm"]["failed"] == 1 and coverage["sabit_bh", "fm"]["missing"] == 0
    assert coverage["sabit_bh", "fz"]["runs"] == 2 and coverage["sabit_bh", "fz"]["failed"] == 1
    assert coverage["sabit_yok", "fm"]["missing"] == 1
    assert "sabit_bh fm hata 1" in capsys.readouterr().out
    assert "trafik alan saldırganlar" in (tmp_path / "tablolar.md").read_text(encoding="utf-8")


def test_no_data_no_charts(tmp_path):
    path = tmp_path / "empty"
    path.write_bytes(b'\xff\n[]\n')
    s.main([str(path), "--out", str(tmp_path)])
    d = json.loads((tmp_path / "sonuc.json").read_text(encoding="utf-8"))
    assert d["skipped"] == 2 and d["worst"]["choice"] is None
    assert not list(tmp_path.glob("*.png")) and not list(tmp_path.glob("*.svg"))


def all_suites():
    return [row("fz", series=[[-1, 50, 48], [0, 50, 30]], react=dict(esc=[1, None], esc_max=[4, 5])),
            row("fz", case="hareketli3_gh25"), row("fz", case="sabit_yok"), row("aodv", case="sabit_yok"),
            row("fz", n=400, exp="uzun", case="uzun_bh", path_len=15),
            row("fz", n=200, exp="olcek", case="sabit_bh", path_len=9),
            row("ai@3", 90, exp="gecikme", case="gecikme0"), row("ai@3", 80, exp="gecikme", case="gecikme2"),
            row("ai@3", 40, topo=102, exp="gecikme", case="gecikme2")]


def test_other_suites_and_paired_lag():
    d = s.analyze(all_suites())
    assert d["gecikme"][1]["apdr"]["value"] == 80
    assert d["gecikme"][1]["loss"]["value"] == 10
    assert d["gecikme"][1]["loss"]["topologies"] == 1
    assert d["uzun"][0]["path_len"]["value"] == 15 and d["olcek"][0]["path_len"]["value"] == 9
    assert any(r["speed"] == 3 and r["kind"] == "gh25" for r in d["mobility"])
    assert any(r["method"] == "aodv" and r["apdr"] is None for r in d["mobility"])
    assert "Köşeden köşeye" in s.report(d)
    json.dumps(d, allow_nan=False)


def test_delays_pair_methods_and_zero_by_simulation_seed():
    rows = [row(p, score, exp="gecikme", case=f"gecikme{lag}", seed=seed)
            for p in ("fz", "ai@1") for lag, score, seed in ((0, 70, 1), (2, 30, 1), (2, 90, 2))]
    rows.append(row("fz", 20, exp="gecikme", case="gecikme0", seed=2))
    d = s.analyze(rows)
    assert len(d["gecikme"]) == 4
    for r in d["gecikme"]:
        assert r["loss"]["value"] == (40 if r["lag"] else 0)
        assert r["apdr"]["value"] == (30 if r["lag"] else 70)


def test_figure_data_round_trip_and_missing_suites(monkeypatch):
    charts = {}

    def collect(out, name, panels, xlabel, step):
        charts[name] = panels
        for _, x, y, rows in panels:
            assert rows
            for r in rows:
                assert r[x] is not None and r["method"] in s.STYLES
                assert r[y]["topologies"] > 0 and r[y]["low"] <= r[y]["high"]

    monkeypatch.setattr(s, "render", collect)
    s.figures(None, json.loads(json.dumps(s.analyze(all_suites()), allow_nan=False)))
    assert set(charts) == {"gecikme", "kacis", "kararlilik", "hareket", "toparlanma", "kayip", "uzun", "olcek"}
    assert [panel[2] for panel in charts["uzun"]] == ["delivery", "path_len"]
    assert [r["time"] for r in charts["kayip"][0][-1]] == [0]
    charts.clear()
    s.figures(None, s.analyze([row("fz")]))
    assert set(charts) == {"kararlilik", "hareket"}


def test_cli_figures(tmp_path):
    pytest.importorskip("matplotlib")
    path = tmp_path / "rows"
    path.write_text("".join(json.dumps(r) + "\n" for r in all_suites()))
    s.main([str(path), "--out", str(tmp_path)])
    png = list(tmp_path.glob("*.png"))
    assert len(png) == len(list(tmp_path.glob("*.svg"))) == 8
    for chart in png:
        data = chart.read_bytes()
        assert data.startswith(b"\x89PNG")
        assert struct.unpack_from(">I", data, data.index(b"pHYs") + 4)[0] == 7874
        assert "<svg" in chart.with_suffix(".svg").read_text(encoding="utf-8")
    for method in ("fz", "aodv"):
        assert s.NAMES[method] in (tmp_path / "hareket.svg").read_text(encoding="utf-8")


def test_display_names_preserve_analysis_keys():
    d = s.analyze(trial({"fz": [50], "fm": [60], "rl@1": [70], "ai@2": [80]})
                  + [row("aodv", case="sabit_yok")])
    original = json.dumps(d)
    markdown = s.report(d)
    for name in ("Yalnız Fuzzy", "Eski Fuzzy-MAPPO", "Fuzzy-MAPPO (RL etkin)",
                 "Hafızalı Fuzzy-MAPPO (AI)", "AODV"):
        assert name in markdown
    assert "ai@2" not in markdown and "rl@1" not in markdown
    assert d["worst"]["choice"] == "ai" and json.dumps(d) == original


def test_revised_suite_coverage():
    d = s.analyze([row("fz", n=100, exp="uzun", case="uzun_bh"),
                   row("fz", n=200, exp="olcek", case="hareketli3_bh")])
    assert {r["n"] for r in d["coverage"] if r["exp"] == "uzun"} == {100}
    assert {r["case"] for r in d["coverage"] if r["n"] == 200} == {"hareketli3_bh", "hareketli3_gh25"}
