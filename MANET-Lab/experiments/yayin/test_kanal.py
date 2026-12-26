"""kanal.py: a lone dropper is distrusted; when every neighbour misses (bad channel) nobody is, and congestion is high."""
import sys
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.yayin.kanal import KanalBulanik  # noqa: E402


def obs(queue=5, prr=.95):
    return NS(queue_length=queue, queue_capacity_packets=100, simulation_time_s=10.0,
              neighbors=[NS(outgoing_prr=prr) for _ in range(4)])


def evidence(rows):  # (neighbour, heard, missed) for observer 1
    return {"evidence": [[1, n, h, m, 0] for n, h, m in rows]}


def test_lone_dropper_is_distrusted():
    k = KanalBulanik()
    k.update(evidence([(2, 40, 1), (3, 38, 2), (4, 41, 1), (9, 3, 30)]), 10.0)
    risk, cong = k.judge(1, obs())
    assert k.distrusted(1) == {9}
    assert risk[9] > .8 and max(risk[n] for n in (2, 3, 4)) < .2
    assert cong < .4
    row = k.plan(dict(node_id=1, tries=3))
    assert row["distrust"] == [9] and row["tries"] == 3 and row["node_rate"] > 15


def test_bad_channel_blames_nobody_and_throttles_recovery():
    k = KanalBulanik()
    k.update(evidence([(2, 20, 18), (3, 19, 20), (4, 22, 17), (9, 18, 21)]), 10.0)
    risk, cong = k.judge(1, obs(queue=70, prr=.5))
    assert k.distrusted(1) == set()
    assert cong > .7
    row = k.plan(dict(node_id=1, tries=3))
    assert row["distrust"] == [] and row["tries"] == 1 and row["node_rate"] < 9


def test_gate_moves_off_a_distrusted_hop():
    k = KanalBulanik()
    k.update(evidence([(2, 40, 1), (3, 38, 2), (4, 41, 1), (9, 3, 30)]), 10.0)
    out = {(1, 7): dict(obs=obs(), hop=9, order=[9, 3, 2])}
    k.gate(out, None)
    assert out[(1, 7)]["hop"] == 3 and out[(1, 7)]["order"] == [3, 2, 9]


def test_bad_channel_clears_neighbours_of_the_count_rule():
    k = KanalBulanik()
    k.update(evidence([(2, 20, 18), (3, 19, 20), (4, 22, 17), (9, 18, 21)]), 10.0)
    k.judge(1, obs(queue=70, prr=.5))
    assert k.plan(dict(node_id=1, tries=3))["trust"] == [2, 3, 4, 9]


def test_sinkhole_lone_neighbour_is_not_mistaken_for_congestion():
    k = KanalBulanik()  # all traffic drawn to one neighbour that drops it: no other neighbour to compare with
    k.update(evidence([(9, 4, 40)]), 10.0)
    risk, cong = k.judge(1, obs())
    assert cong < .4 and k.trusted(1) == set() and k.distrusted(1) == {9}
    assert k.plan(dict(node_id=1, tries=3))["tries"] == 3
