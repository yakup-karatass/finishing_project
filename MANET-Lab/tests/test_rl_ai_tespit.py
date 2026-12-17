"""Synthetic checks, no simulator or model training required."""
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.models.observation import NeighborObservation, NodeObservation
from experiments.rl_ai import policies as P, tespit as T


def obs(t, dest, trust):
    neighbors = [NeighborObservation(node_id=i, incoming_prr=.95, outgoing_prr=.9, link_stability=.9,
                                     trust_score=trust if i == 2 else .9, trust_confidence=.8,
                                     route_progress=1 if i == 2 else 0, advertised_hops=2,
                                     forwarding_observation_age_s=.1, forwarding_observation_count=180)
                 for i in (2, 3)]
    return NodeObservation(simulation_time_s=t, node_id=1, destination_id=dest, neighbors=neighbors)


@pytest.mark.parametrize("kind", T.POLICIES)
def test_recorder_keeps_policy_and_merges_destinations(kind):
    w = P.init_params(kind, 3) if kind in ("ai", "rl") else None
    plain, rec = P.Policy(kind, w), T.Recorder(kind, w)
    rec.raw = [dict(observer_id=1, neighbor_id=2, unobserved=31, overheard=149)]
    for t in (0, .1, .5, .6, 1.):
        observations = [obs(t, d, t / 2) for d in (9, 3)]
        a, b = plain.decide(observations), rec.decide(observations)
        for key in a:
            assert a[key]["hop"] == b[key]["hop"]
            np.testing.assert_equal(a[key]["x"], b[key]["x"])
            np.testing.assert_equal(a[key]["attack"], b[key]["attack"])
    r = rec.rows().view(np.recarray)
    assert len(r) == 6 and r.dtype.itemsize == 4 * len(T.FIELDS)
    np.testing.assert_equal(r.time, [0, 0, .5, .5, 1, 1])
    assert (r.total[0], r.count[0], r.missed[0], r.heard[0]) == (180, 1, 31, 149)
    assert r.hop[-1]
    if kind == "ai":
        assert r.prob[-2] == pytest.approx(max(i["attack"][0] for i in a.values()))
    else:
        assert np.isnan(r.prob).all()


@pytest.mark.parametrize("k,kind", [(0, "fw"), (1, "ai")])
def test_karma_extremes_and_gru_memory(k, kind):
    w = P.init_params("ai", 2)
    hybrid, pure, ai = T.Karma(w, k), P.Policy(kind, w), P.Policy("ai", w)
    for t in (0, .1, .5, .9, 1., 2.):
        observations = [obs(t, d, .05 + t / 3) for d in (9, 3)]
        a, b = hybrid.decide(observations, keep=True), pure.decide(observations)
        ai.decide(observations)
        assert [i["hop"] for i in a.values()] == [i["hop"] for i in b.values()]
        for key in ai.mem:
            np.testing.assert_equal(hybrid.mem[key], ai.mem[key])


def sample():
    m = dict(n=7, src=[0], dst=[6], bad=[1, 2], eligible=[0, 12, 0, 0, 0, 0, 0], on=2, off=5)
    r = np.zeros(10, T.DTYPE).view(np.recarray)
    r.time = [1, 2, 2, 2.5, 3, 3, 4, 4.5, 5, 6]
    r.observer = [0, 0, 0, 2, 0, 0, 0, 0, 0, 0]
    r.node = [3, 1, 3, 4, 1, 3, 1, 4, 4, 2]
    r.total[:8] = [1, 4, 5, 2, 4, 6, 5, 2]
    r.missed[r.node == 1] = [4, 4, 5]
    r.heard = r.total - r.missed
    r.age[:8] = 1
    r.risk = [.9, .1, .2, .8, .9, .9, .8, .2, .9, 1]
    r.prob, r.trust, r.confidence, r.prr = r.risk, 1 - r.risk, .9, 1
    return m, r


def test_causal_even_with_unchanged_overlapping_counts():
    _, r = sample()
    future = r.copy()
    future.risk[6:] = future.trust[6:] = future.prob[6:] = 0
    future.missed[6:] += 20
    a, x = T.signals(r, True, np.ones(13))
    b, y = T.signals(future, True, np.ones(13))
    np.testing.assert_equal(x[:6], y[:6])
    for name in a:
        np.testing.assert_equal(a[name][:6], b[name][:6])
        np.testing.assert_equal(a[name][:6] >= .5, b[name][:6] >= .5)
    np.testing.assert_allclose(a["sprt/0.1/0.5"][[1, 4, 6]], np.log(5) * np.array([4, 4, 5]))


def test_node_counts_idle_attacker_dishonest_observer_and_time_limits():
    m, r = sample()
    rates, delays = T.score(m, r, r.risk >= .6)
    assert rates == {"tespit": (1, 1), "tümü": (1, 2), "yanlış": (1, 2), "tüm_dürüst": (1, 5),
                     "doğruluk": (3, 5), "kanıtlı_doğruluk": (2, 3), "kesinlik": (1, 2),
                     "kanıtlı_tespit": (1, 1), "önce": (1, 5), "saldırısız": (0, 0)}
    assert delays == [1]
    stats = T.summarize({301: [(rates, delays)]})
    assert stats["dengeli"]["değer"] == .75
    assert stats["yüzde_90"]["değer"] == 1
    clean, _ = T.score(m | dict(bad=[]), r, r.risk >= .6)
    assert clean["saldırısız"] == (4, 7) and clean["tespit"] == (0, 0)


def test_cap_then_recall_then_simplicity_and_fallback():
    a = dict(name="esik", recall=.8, fpr=.05)
    b = dict(name="sprt/0.1/0.25", recall=.8, fpr=.01)
    c = dict(name="ogrenilmis", recall=1., fpr=.051)
    assert T.select([b, c, a]) == dict(a, over_cap=False)
    assert T.select([c, a | dict(fpr=.1)]) == dict(c, over_cap=True)


def test_tune_rejects_test_in_journal_and_record(monkeypatch):
    m = next(T.jobs("test", 1)) | dict(pdr=80)
    monkeypatch.setattr(T, "read", lambda path: dict(count=1, ks=[], pick={}))
    monkeypatch.setattr(Path, "exists", lambda path: True)
    monkeypatch.setattr(Path, "read_bytes", lambda path: json.dumps(m).encode())
    with pytest.raises(RuntimeError, match="Test"):
        T.tune(Path("."))
    buf = io.BytesIO()
    np.savez_compressed(buf, part="test", topo=301, rows=sample()[1])
    monkeypatch.setattr(T, "record_path", lambda out, m: io.BytesIO(buf.getvalue()))
    with pytest.raises(ValueError, match="Test"):
        T.load_record(Path("."), next(T.jobs("fit", 1)))


def test_resume_skips_only_finished_jobs(monkeypatch):
    from experiments.rl_ai import evaluate
    plan = dict(count=1, ks=[], pick={})
    a, b, c = list(T.jobs("fit", 1))[:3]
    data = [a | dict(pdr=85, apdr=80, pick={}, bytes=100), b | dict(error="kesildi"),
            c | dict(pdr=85, apdr=80, pick={}, bytes=300)]
    monkeypatch.setattr(Path, "exists", lambda path: True)
    monkeypatch.setattr(Path, "read_bytes", lambda path: ("\n".join(map(json.dumps, data)) + '\n{"foo":').encode())
    with patch.object(T, "record_path", return_value=MagicMock()) as path, patch.object(T, "save") as save:
        path.return_value.stat.return_value.st_size = 100
        assert T.finished(Path("."), "fit", plan, repair=True) == [data[0]]
        journal = save.call_args.args[1]
        assert json.loads(journal) == data[0]
        log = MagicMock()
        log.open.return_value = io.BytesIO(journal.encode())
        with patch.object(evaluate.mp, "get_context") as pool:
            evaluate.schedule(T.run, [a], log, 1, np.inf)
            pool.assert_not_called()
        with pytest.raises(ValueError, match="1/18"):
            T.finished(Path("."), "fit", plan)


def test_capture_uses_raw_counters_and_per_attacker_eligibility(monkeypatch):
    from experiments.rl_ai import env
    class Simulator:
        def get_observations(self):
            return [obs(2, 9, .8)]

        def stop(self):
            self.state = None

    def episode(sc, seed, policy):
        sim = env.NS3Simulator()
        nodes = [dict(node_id=i, eligible_packets=i + 10) for i in sc["attack"]["malicious_node_ids"]]
        raw = [dict(observer_id=1, neighbor_id=i, overheard=170, unobserved=10) for i in (2, 3)]
        sim.state = SimpleNamespace(snapshot=dict(security=dict(nodes=nodes), forwarding_evidence=raw))
        policy.decide(sim.get_observations())
        sim.stop()
        return dict(pdr=85, apdr=80), None

    monkeypatch.setattr(env, "NS3Simulator", Simulator)
    monkeypatch.setattr(env, "episode", episode)
    job = next(T.jobs("fit", 1)) | dict(pick={}, models=".", out=".")
    with patch.object(T, "record_path", return_value=MagicMock()) as path:
        buf = io.BytesIO()
        path.return_value.with_suffix.return_value.open.return_value.__enter__.return_value = buf
        m, _ = T.run(job)
        path.return_value = io.BytesIO(buf.getvalue())
        r = T.load_record(Path("."), m)
    assert env.NS3Simulator is Simulator
    assert m["bad"] and all(m["eligible"][i] == i + 10 for i in m["bad"])
    assert (r["missed"] == 10).all() and (r["heard"] == 170).all()


@pytest.mark.parametrize("cmd", ["tune", "karma-tune", "karma-test"])
def test_missing_prerequisite_exits_cleanly(cmd, monkeypatch, capsys):
    args = [] if cmd == "tune" else ["--models", ".", "--until", "07:00"]
    monkeypatch.setattr(sys, "argv", ["tespit.py", cmd, "--out", "missing", *args])
    with pytest.raises(SystemExit) as e:
        T.main()
    assert e.value.code == 1 and "Eksik adım" in capsys.readouterr().err


def test_fit_tune_and_report_with_synthetic_runs(monkeypatch):
    m, r = sample()
    files = {}
    def runs(out, part):
        ks = [1] if part == "karma-test" else []
        return [j | m | dict(apdr=80, pdr=85, bad=[] if j["case"] == "sabit_yok" else m["bad"])
                for j in T.jobs(part, 1, ks)]
    def save(path, data):
        files[path.name] = json.loads(json.dumps(data, allow_nan=False))
    monkeypatch.setattr(T, "complete", runs)
    monkeypatch.setattr(T, "load_record", lambda out, meta: r)
    monkeypatch.setattr(T, "save", save)
    monkeypatch.setattr(T, "read", lambda path: files[path.name])
    T.tune(Path("."))
    assert set(files["tespit_ayar.json"]) == set(T.POLICIES)
    assert all(cfg["fpr"] <= .05 for cfg in files["tespit_ayar.json"].values())
    # Exercise report aggregation and serialization without writing figures.
    mpl = MagicMock()
    mpl.pyplot.subplots.side_effect = iter([(MagicMock(), MagicMock(**{"plot.return_value": [MagicMock()]})),
                                          (MagicMock(), MagicMock()), (MagicMock(), [MagicMock(), MagicMock()])])
    with patch.dict(sys.modules, {"matplotlib": mpl, "matplotlib.pyplot": mpl.pyplot}):
        T.report(Path("."))
    assert files["tespit_sonuc.json"]["teslim"]["birlikte"]["karma"]["fark"]["değer"] == 0
    assert "Trafik almayan" in files["tespit_tablolar.md"]


def test_karma_selection_enforces_blackhole_limit():
    rows = [j | dict(apdr=(85 if j["case"] == "sabit_bh" else 99) if j["policy"] == "karma@0"
                     else 90 if j["policy"] == "karma@1" else 88 if j["case"] == "sabit_bh" else 94)
            for j in T.jobs("karma-tune", 1, T.KS)]
    assert T.choose_k(rows) == .85


def link(drop, loss=.05, seconds=20, on=10, rate=12, seed=1, observer=0, node=1):
    """One observer-neighbour link as the simulator shows it: 5 s sliding window, misses resolved .5 s late."""
    rng = np.random.default_rng(seed)
    sent = np.arange(0, seconds, .5 / rate)
    miss = rng.random(len(sent)) < np.where(sent >= on, loss + drop, loss)
    r = np.zeros(2 * seconds, T.DTYPE).view(np.recarray)
    r.time = np.arange(1, 2 * seconds + 1) / 2
    r.observer, r.node = observer, node
    for i, now in enumerate(r.time):
        live = (sent <= now) & (sent > now - 5)
        r.missed[i], r.heard[i] = (live & miss & (sent <= now - .5)).sum(), (live & ~miss).sum()
    r.total = r.missed + r.heard
    r.trust, r.confidence, r.prr, r.age = (1 + r.heard) / (2 + r.total), r.total / (r.total + 8), .95, 1
    r.risk = 1 - r.trust
    return r


def test_sprt_sees_new_packets_behind_a_full_window():
    for seed in range(5):
        honest = T.signals(link(0, seed=seed), False)[0]["sprt/0.1/0.25"]
        assert honest.max() < 6  # no upward drift although the window is always full
        r = link(.25, seed=seed)
        hot = T.signals(r, False)[0]["sprt/0.1/0.25"] >= 6
        assert not hot[r.time < 10].any() and hot[r.time >= 10].any()


def test_learned_detector_scores_attackers_above_honest():
    m = dict(n=4, src=[0], dst=[3], bad=[1], eligible=[0, 200, 0, 0], on=10, off=20)
    runs = [(m, np.concatenate([link(.5, seed=s), link(0, seed=s + 50, node=2)])) for s in range(4)]
    w = T.fit(runs, False)
    r = runs[0][1]
    s = T.signals(r, False, w)[0]["ogrenilmis"]
    late = r["time"] > 13
    assert s[(r["node"] == 1) & late].min() > s[(r["node"] == 2) & late].max()
    best = T.calibrate(runs, False, w)
    assert best["recall"] == 1 and best["fpr"] == 0


def test_alarm_standing_before_the_attack_is_not_a_detection():
    m, r = sample()
    r.node[0], r.risk[0] = 1, .9
    rates, delays = T.score(m, r, r.risk >= .6)
    assert rates["tespit"] == (0, 1) and rates["önce"][0] == 1 and not delays


def test_absent_trust_is_no_evidence():
    r = link(0)
    r.confidence, r.trust = .2, .5
    assert T.signals(r, False)[0]["birikim/0.02"].max() == 0


@pytest.mark.parametrize("base,kind", [("fz", "fw"), ("rl", "rl"), ("ai", "ai")])
def test_guard_avoids_an_alarmed_neighbour_and_returns_after_hold(base, kind):
    w = P.init_params("rl" if base == "rl" else "ai", 2)
    guard, pure = T.hybrid(w, f"{base}+5"), P.Policy(kind, w)
    sent = missed = 0
    used = {}
    for t in np.arange(0, 24, .5):
        observations = [obs(t, 9, .9)]
        missed, sent = (missed + 6, sent + 12) if 5 <= t < 8 else (missed, sent)
        guard.raw = [dict(observer_id=1, neighbor_id=2, unobserved=missed, overheard=sent - missed)] if 5 <= t < 8 else []
        hop = guard.decide(observations)[1, 9]["hop"]
        want = pure.decide(observations)[1, 9]["hop"]
        used[t] = hop
        if t < 5 or t > 18:
            assert hop == want == 2
    assert used[9.] == 3


def test_guard_without_evidence_equals_its_base():
    for base, kind in (("fz", "fw"), ("rl", "rl"), ("ai", "ai")):
        w = P.init_params("rl" if base == "rl" else "ai", 4)
        guard, pure = T.hybrid(w, f"{base}+5"), P.Policy(kind, w)
        for t in (0, .5, 1.):
            observations = [obs(t, d, .1 + t / 2) for d in (9, 3)]
            assert [i["hop"] for i in guard.decide(observations).values()] == [i["hop"] for i in pure.decide(observations).values()]
