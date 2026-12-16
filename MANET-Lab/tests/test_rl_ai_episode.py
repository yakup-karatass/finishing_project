"""Deterministic campaign checks without ns-3, a trained network or real sleeps."""
import json
import math
import sys
from collections import deque
from types import SimpleNamespace

import numpy as np
import pytest

from core.models.observation import NeighborObservation, NodeObservation
from experiments.rl_ai import env, evaluate, policies as P, suites


def link(hop, *ids, hot=()):
    return dict(hop=hop, ids=ids, flags=[i in hot for i in ids])


def flags(info):
    return info["flags"]


@pytest.mark.parametrize("route, escape, remaining, entries, exposed", [
    ("BHH", .5, 1.5, 1, .5),     # exactly one clean second before attack ends
    ("HHBBHH", 1, 2, 1, 1),      # clock starts at first contact
    ("BHHBB", .5, 2.5, 2, 1.5),  # relapse preserves first escape
    ("BBB", None, 1.5, 1, 1.5),
    ("BHLHH", 1.5, 2.5, 1, .5),  # loop interrupts the clean interval
    ("BHLLH", None, 2.5, 1, .5),
])
def test_reaction(route, escape, remaining, entries, exposed):
    r = env.Reaction({1}, [(0, 3)], 10, 10 + len(route) / 2)
    for i, state in enumerate(route):
        dec = {(0, 3): link(1 if state == "B" else 2, 1, 2),
               (1, 3): link(3, 3), (2, 3): link(0, 0) if state == "L" else link(3, 3)}
        if state == "L":
            assert env.walk(dec, 0, 3) == ([0, 2], False)
        r.step(10 + i / 2, .5, dec, flags)
    assert r.result() == dict(flows_hit=1, esc=[escape], esc_max=[remaining], entries=[entries],
                              exposed=[exposed], pairs=1, pair_lat=[], honest=int("H" in route) + int("L" in route),
                              honest_flagged=0)


def test_late_flag_from_former_relay_and_honest_false_alarm():
    r = env.Reaction({1, 5}, [(0, 4)], 0, 3)
    dec = {(0, 4): link(2, 2, 3), (2, 4): link(1, 1, 5),
           (1, 4): link(4, 4), (3, 4): link(4, 4)}
    r.step(0, 1, dec, flags)
    dec[0, 4] = link(3, 2, 3, hot=(3,))
    dec[2, 4] = link(4, 1, 4, 5, hot=(1, 5))
    for t in (1, 2):
        r.step(t, 1, dec, flags)
    # Only the previously used link 2->1 qualifies, never the unused 2->5.
    assert r.result() == dict(flows_hit=1, esc=[1], esc_max=[3], entries=[1], exposed=[1],
                              pairs=1, pair_lat=[1], honest=2, honest_flagged=1)


def test_walk_long_route_and_missing_relay():
    dec = {(i, 45): link(i + 1, i + 1) for i in range(45)}
    assert env.walk(dec, 0, 45) == (list(range(45)), True)
    del dec[2, 45]
    assert not env.walk(dec, 0, 45)[1]
    r = env.Reaction({1}, [(0, 45)], 0, 1)
    r.step(0, 1, dec, flags)
    assert r.result()["exposed"] == [1]


def network(bad=1, two=False, dt=.5):
    sc = env.scenario(6, 101, corner=True, flows=1, warm=0, on=1, off=4, stop=5, dur=6)
    sc["long"] = False
    sc["simulation"]["decision_interval_s"] = dt
    flows = sc["traffic"]["flows"]
    flows[0]["destination_id"] = 3
    if two:
        flows.append(dict(flows[0], flow_id=1, source_id=4, destination_id=5))
    for node in sc["nodes"]:
        i = node["node_id"]
        node["role"] = ("malicious" if i == bad else "source" if i in ([0, 4] if two else [0])
                        else "destination" if i in ([3, 5] if two else [3]) else "normal")
    if bad is not None:
        sc["attack"].update(attack_type="blackhole", malicious_node_ids=[bad], start_time_s=1,
                            end_time_s=4, packet_drop_probability=1)
    return sc


class FakeSimulator:
    """Diamond 0 -> (1 or 2) -> 3, with an optional independent 4 -> 5."""
    def __init__(self):
        self.current_time_s = 0.
        self.actions = {}
        self.sent = self.recv = 0
        self.moving = self.single = self.stopped = False
        self.gaps = set()

    def configure(self, config):
        self.config = config
        self.native = config.simulation.algorithm_id == "aodv"

    def start(self):
        self.limits = (env.NS3ObservationBuilder.MAX_DESTINATION_PATH_NODES,
                       env.NS3ObservationBuilder.DESTINATION_ROUTE_TIMEOUT_S)

    def is_finished(self):
        return self.current_time_s >= 6 - 1e-9

    def stop(self):
        self.stopped = True

    def get_observations(self):
        assert not self.native
        t = round(self.current_time_s, 8)
        if t in self.gaps:
            return []
        ids = [1, 2]
        if self.single:
            ids = [1] if t < 2 else [2]
        elif self.moving and t >= 2.5:
            ids = [2]
        edges = {(0, 3): ids, (1, 3): [3], (2, 3): [3]}
        if len(self.config.traffic.flows) == 2:
            edges[4, 5] = [5]
        return [NodeObservation(node_id=v, destination_id=d, simulation_time_s=t, neighbors=[
            NeighborObservation(node_id=n, route_progress=1, trust_confidence=1, incoming_prr=.95,
                                outgoing_prr=.95, trust_score=.05 if n == 1 and t >= 2 else .95)
            for n in ns]) for (v, d), ns in edges.items()]

    def apply_actions(self, actions):
        assert not self.native
        self.actions[round(self.current_time_s, 8)] = {
            (a.routing.node_id, a.routing.destination_id): a.routing.next_hop_id for a in actions}

    def advance(self, dt):
        t = round(self.current_time_s, 8)
        if t < 5:
            sent = 10 * len(self.config.traffic.flows)
            hop = self.actions.get(t, {}).get((0, 3))
            self.sent += sent
            self.recv += sent - (6 if 1 <= t < 4 and hop == 1 else 0)
        self.current_time_s += dt

    def get_metrics(self):
        return SimpleNamespace(packets_sent=self.sent, packets_received=self.recv,
                               average_delay_ms=8, goodput_kbps=42, energy_consumed_j=12)


@pytest.fixture
def simulate(monkeypatch):
    def run(policy, *, sc=None, lag=0, collect=False, **settings):
        sim = FakeSimulator()
        vars(sim).update(settings)
        monkeypatch.setattr(env, "NS3Simulator", lambda **kw: sim)
        result, traj = env.episode(sc or network(), 77, policy, lag=lag, collect=collect)
        assert sim.stopped
        assert "error" not in result, result
        return result, sim, traj
    return run


class TrustPolicy(P.Policy):
    def __init__(self):
        super().__init__("fz")

    def decide(self, observations, keep=False):
        dec = super().decide(observations, keep)
        for info in dec.values():
            info["hop"] = max(info["obs"].neighbors, key=lambda n: n.trust_score).node_id
        return dec

    def suspicion(self, info):
        return info["x"][:, 3] < .5


@pytest.mark.parametrize("lag, moving, switch, recv", [(0, False, 2, 88), (1, False, 3, 76), (1, True, 2.5, 82)])
def test_episode_lag_and_disappearing_neighbor(simulate, lag, moving, switch, recv):
    r, sim, traj = simulate(TrustPolicy(), lag=lag, moving=moving)
    assert traj is None
    assert [a[0, 3] for a in sim.actions.values()] == [1 if i / 2 < switch else 2 for i in range(12)]
    assert r["sent"] == 100 and r["recv"] == r["pdr"] == recv
    assert r["apdr"] == pytest.approx(100 * (recv - 40) / 60)
    assert r["series"] == [[-1, 20, 20], [0, 20, 8], [1, 20, recv - 68], [2, 20, 20], [3, 20, 20]]
    assert r["react"] == dict(flows_hit=1, esc=[switch - 1], esc_max=[3], entries=[1],
                              exposed=[switch - 1], pairs=1, pair_lat=[1], honest=1, honest_flagged=0)
    assert r["pick"] == pytest.approx((switch - 1) / 3)
    assert (r["path_len"], r["churn"], r["energy"], r["decisions"]) == (2, .2, 12, 36)
    assert r["contested"] == (5 if moving else 10)
    assert r["det"] == dict(tp=1 if moving else 2, fn=1, fp=0 if moving else 1, tn=4)


def test_missing_observation_does_not_extend_lag(simulate):
    r, sim, _ = simulate(TrustPolicy(), lag=1, gaps={2.5})
    assert sim.actions[3][0, 3] == 2
    assert r["react"]["esc"] == [2]


def test_fractional_attack_time_uses_distinct_relative_seconds(simulate):
    sc = network()
    sc["attack"].update(start_time_s=1.5, end_time_s=3.5)
    r, _, _ = simulate(TrustPolicy(), sc=sc)
    assert r["series"] == [[-2, 10, 10], [-1, 20, 14], [0, 20, 14],
                           [1, 20, 20], [2, 20, 20], [3, 10, 10]]
    assert r["apdr"] == 85 and r["react"]["esc"] == [.5]


def test_two_flows_one_hit(simulate):
    r, _, _ = simulate(TrustPolicy(), sc=network(two=True))
    assert r["react"]["flows_hit"] == 1 and r["react"]["esc"] == [1]
    assert (r["churn"], r["path_len"], r["apdr"], r["pdr"]) == (.1, 1.5, 90, 94)


@pytest.mark.parametrize("native", [False, True])
def test_attack_free_series_and_aodv(simulate, native):
    r, sim, _ = simulate(None if native else TrustPolicy(), sc=network(None, dt=.1))
    assert sim.native == native
    assert r["apdr"] is r["react"] is r["pick"] is None
    assert r["series"] == [[i - 1, 100, 100 if native or i != 1 else 40] for i in range(5)]
    if native:
        assert not sim.actions and r["decisions"] == r["churn"] == 0
        assert r["path_len"] is r["infer_ms"] is None
        assert r["pdr"] == 100
    else:
        assert r["det"] == dict(tp=0, fn=0, fp=3, tn=5)


def test_long_builder_settings_are_scoped(simulate):
    _, long, _ = simulate(TrustPolicy(), sc=dict(network(), long=True))
    _, small, _ = simulate(TrustPolicy())
    assert (long.executable, long.limits) == (env.EXE_LONG, (64, 40))
    assert (small.executable, small.limits) == (env.EXE, (16, 12))


@pytest.mark.parametrize("kind, blind", [("fz", False), ("fm", False), ("rl", False),
                                         ("ai", False), ("ai", True)])
def test_same_measurements_and_label_free_decisions(simulate, kind, blind):
    def replay(bad):
        weights = P.init_params(kind, 7) if kind in ("rl", "ai") else None
        policy = P.Policy(kind, weights, blind=blind)
        inputs = []
        decide = policy.decide

        def record(observations, *, keep):
            assert not keep
            inputs.append([o.model_dump() for o in observations])
            return decide(observations, keep=keep)

        policy.decide = record
        r, sim, _ = simulate(policy, sc=network(bad), single=True)
        return r, inputs, sim.actions

    # The same forced route changes from relay 1 to relay 2 at t=2.
    first, inputs, actions = replay(1)
    second, other_inputs, other_actions = replay(2)
    assert len(inputs) == 12 and inputs == other_inputs
    assert actions == other_actions
    assert [a[0, 3] for a in actions.values()] == [1] * 4 + [2] * 8
    for r in (first, second):
        assert (r["decisions"], r["churn"], r["path_len"], r["apdr"]) == (36, .2, 2, 80)
        assert (r["react"]["flows_hit"], r["react"]["pairs"], r["react"]["honest"]) == (1, 1, 1)
        assert sum(r["det"].values()) == 4
    assert first["pick"] == 1 / 3 and second["pick"] == 2 / 3
    assert first["react"]["esc"] == [1] and second["react"]["esc"] == [None]
    assert first["react"]["exposed"] == [1] and second["react"]["exposed"] == [2]


@pytest.mark.parametrize("kind", ["rl", "ai"])
def test_training_targets_change_but_actor_inputs_do_not(simulate, kind):
    def rollout(bad):
        policy = P.Policy(kind, P.init_params(kind, 3), sample_seed=12)
        _, sim, traj = simulate(policy, sc=network(bad), collect=True)
        return sim.actions, traj

    actions, a = rollout(1)
    other, b = rollout(2)
    assert actions == other and len(a) == len(b) == 10
    for i, (one, two) in enumerate(zip(a, b)):
        x, y = one["rows"][0], two["rows"][0]
        for key in ("x", "c", "lp") + (("hist", "cnt", "h0") if kind == "ai" else ()):
            np.testing.assert_array_equal(x[key], y[key])
        active = 2 <= i < 8
        assert list(x["y"]) == [int(active), 0] and list(y["y"]) == [0, int(active)]
        assert x["cf"] == pytest.approx(-y["cf"])


def test_corner_scenario_has_two_long_reproducible_honest_routes():
    job = next(suites.suite("uzun", 1, {"rl": 1, "ai": 2}))
    sc = env.scenario(400, 101, **job["opt"] | {"frac": .1})
    assert sc == env.scenario(400, 101, **job["opt"] | {"frac": .1})
    assert sc["long"] and sc["network"]["energy_initial_j"] == 2000
    flows = [(f["source_id"], f["destination_id"]) for f in sc["traffic"]["flows"]]
    assert flows == [(0, 399), (19, 380)]
    bad = set(sc["attack"]["malicious_node_ids"])
    assert len(bad) == 40 and bad.isdisjoint({0, 19, 380, 399})
    assert bad == {n["node_id"] for n in sc["nodes"] if n["role"] == "malicious"}
    pos = {n["node_id"]: (n["position"]["x"], n["position"]["y"]) for n in sc["nodes"]}

    def distance(src, dst, blocked):
        queue = deque([(src, 0)])
        unseen = set(pos) - blocked - {src}
        while queue:
            v, hops = queue.popleft()
            if v == dst:
                return hops
            for n in list(unseen):
                if math.dist(pos[v], pos[n]) <= .97 * env.RANGE:
                    unseen.remove(n)
                    queue.append((n, hops + 1))
        pytest.fail("No route")

    for s, t in flows:
        hops = distance(s, t, set())
        assert 14 <= hops <= 19
        assert hops <= distance(s, t, bad) < 64


@pytest.fixture
def clock(monkeypatch):
    """Async results become ready as the scheduler polls, including at the deadline."""
    class Clock:
        now = 0

        def time(self):
            return self.now

        def sleep(self, seconds):
            self.now += seconds

        def strftime(self, _):
            return "00:00"

    timer = Clock()
    timer.submitted = []

    class Pool:
        def __init__(self, workers, maxtasksperchild):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def terminate(self):
            pass

        def apply_async(self, run, args):
            timer.submitted.append(args[0]["policy"])
            ready_at = timer.now + args[0].get("runtime", 0)
            return SimpleNamespace(ready=lambda: timer.now >= ready_at, get=lambda: run(*args))

    monkeypatch.setattr(evaluate, "time", timer)
    monkeypatch.setattr(evaluate.mp, "get_context", lambda method: SimpleNamespace(Pool=Pool))
    return timer


def test_schedule_deadline_collects_ready_jobs_only(clock, tmp_path):
    out = tmp_path / "runs.jsonl"
    jobs = [dict(j, runtime=d) for j, d in zip(evaluate.jobs([50], 1), [0, .5, 2])]

    def run(j):
        return j, []

    evaluate.schedule(run, jobs, out, 2, .5, lambda j: 1 if j["policy"] == "fz" else .5)
    assert clock.submitted == ["fw", "fm"]
    assert json.loads(out.read_text())["policy"] == "fw"
    assert clock.now == .5


def test_schedule_worker_error_does_not_lose_other_rows(clock, tmp_path):
    out = tmp_path / "runs.jsonl"
    jobs = list(evaluate.jobs([50], 1))[:3]

    def run(j):
        if j["policy"] == "fw":
            raise RuntimeError("worker broke")
        return dict(j, pdr=95), []

    evaluate.schedule(run, jobs, out, 2, 10, lambda j: 1)
    rows = [json.loads(line) for line in out.read_text().splitlines()]
    assert [r["policy"] for r in rows] == ["fz", "fw", "fm"]
    assert "worker broke" in rows[1]["error"]
    assert all(k in rows[1] for k in evaluate.KEYS)
    assert rows[0]["pdr"] == rows[2]["pdr"] == 95


@pytest.mark.parametrize("module", [evaluate, suites])
def test_resume_skips_success_retries_failure_after_torn_write(module, clock, monkeypatch, tmp_path):
    out = tmp_path / "runs.jsonl"
    args = ["test", "--out", str(out), "--until", "10:00", "--topos", "1", "--workers", "2"]
    if module == suites:
        args += ["gecikme", "--models", str(tmp_path), "--only", "gecikme0"]
    else:
        args += ["--weights", str(tmp_path), "--sizes", "50"]
    calls = []

    def run(j):
        calls.append(j["policy"])
        return {k: j[k] for k in evaluate.KEYS} | {"pdr": 90}, []

    monkeypatch.setattr(module, "run", run)
    monkeypatch.setattr(module, "deadline", lambda _: 1000)
    monkeypatch.setattr(sys, "argv", args)
    module.main()
    rows = out.read_text().splitlines()
    assert len(calls) == len(rows) >= 3
    retry = json.loads(rows[-1])
    retry["error"] = "failed"
    out.write_text("\n".join(rows[:-1] + [json.dumps(retry), '{"exp":']))
    calls.clear()
    module.main()
    assert calls == [retry["policy"]]
    calls.clear()
    module.main()
    assert not calls
