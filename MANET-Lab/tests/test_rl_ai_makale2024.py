"""Offline checks of the 2024 paper setup: scenario, analysis and report page."""
import json

from experiments.rl_ai import makale2024 as m, rapor


def test_scenario_keeps_layout_and_nests_attackers():
    from core.models.scenario import ScenarioConfig
    clean, few, many = (m.scenario(75, 29001, **o) for o in ({}, dict(attack="blackhole", share=.05), dict(attack="grayhole", share=.2)))
    place = lambda d: ([v["position"] for v in d["nodes"]], d["traffic"]["flows"])
    assert place(clean) == place(few) == place(many)
    bad = [set(d["attack"]["malicious_node_ids"]) for d in (clean, few, many)]
    assert bad[0] == set() and len(bad[1]) == 4 and len(bad[2]) == 15 and bad[1] < bad[2]
    ends = {v for f in many["traffic"]["flows"] for v in (f["source_id"], f["destination_id"])}
    assert len(ends) == 2 * m.FLOWS and not ends & bad[2]
    assert few["attack"]["packet_drop_probability"] == 1 and many["attack"]["packet_drop_probability"] == .5
    s = ScenarioConfig.model_validate(many)
    assert s.mobility.area_width_m == 320 and abs(s.mobility.max_speed_mps - 6.4) < 1e-9 and abs(s.traffic.flows[0].data_rate_kbps - 40.96) < 1e-9


def rows(layouts, value):
    return [dict(case=c, topo=t, n=50, policy=p, pdr=value(p, c, t), delay=10.0, path_len=3.0, sent=100)
            for t in layouts for c in m.CASES for p in ("fz", "ai@1")]


def test_analysis_uses_complete_layouts_only_and_pairs_them():
    data = rows((501, 502, 503), lambda p, c, t: 50 + (t - 500) + 10 * (p == "ai@1"))
    data = [r for r in data if not (r["topo"] == 503 and r["case"] == "gh20" and r["policy"] == "fz")]
    out = m.analyze(data, policies=("fz", "ai@1"))
    assert out["layouts"] == [501, 502] and out["pdr"]["fz"]["bh"]["value"] == 51.5
    assert out["diff"]["ai@1 - fz"]["gh"] == dict(value=10.0, low=10.0, high=10.0, layouts=2)
    assert m.analyze([])["complete"] == 0 and m.analyze(data)["complete"] == 0  # rl@1 and aodv are missing


def test_report_page_marks_partial_results_and_keeps_sources_apart(tmp_path):
    out = json.loads(json.dumps(m.analyze(rows((501, 502), lambda p, c, t: 80.0), policies=("fz", "ai@1"))))
    page = rapor.paper_setup(out)
    assert "Ara sonuç" in page and "(bizim ölçüm)" in page and "Makalenin hibrit yöntemi (makaleden)" in page and "80,0" in page
    assert "Ara sonuç" not in rapor.paper_setup(dict(out, complete=12))


def test_memory_budget_fits_every_job_and_the_plan_is_complete():
    plan = list(m.jobs(12, 501, m.POLICIES))
    assert len(plan) == 308 and len({(j["case"], j["topo"], j["policy"]) for j in plan}) == 308
    assert max(map(m.need, plan)) <= 6.2 and m.need(dict(policy="ai@1", n=75)) < m.need(dict(policy="aodv", n=75))


def test_aodv_is_compared_only_where_it_ran():
    data = rows((501, 502), lambda p, c, t: 70.0 if t == 501 else 50.0)
    data = [dict(r, n=100 if r["topo"] == 502 else 50, policy={"fz": "aodv"}.get(r["policy"], r["policy"])) for r in data]
    data = [r for r in data if not (r["policy"] == "aodv" and r["topo"] == 502)]
    out = m.analyze(data, policies=("ai@1", "aodv"))
    assert out["layouts"] == [501, 502] and out["pdr"]["ai@1"]["bh"]["value"] == 60 and out["pdr"]["aodv"]["bh"]["value"] == 70
    assert out["small"]["ai@1"]["bh"]["value"] == 70 and out["diff"]["ai@1 - aodv"]["bh"]["value"] == 0
    assert "50 ve 75 düğümlü" in rapor.paper_setup(out)
