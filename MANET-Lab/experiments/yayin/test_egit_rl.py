"""Wide-attack training scenes (egit_rl --genis): deterministic, validation covers every attack, seeds stay off 601+/701+."""
from experiments.yayin import egit_rl as E


def test_validation_cycles_attacks():
    names = [E.scene_genis(i, False)[0]["attack"]["attack_type"] for i in range(len(E.GENIS) - 1)]
    assert sorted(names) == sorted(g[0] for g in E.GENIS if g[0] != "none")


def test_scenes_repeat_and_jam_has_one_attacker():
    a, b = E.scene_genis(5, False)[0], E.scene_genis(5, False)[0]
    assert a == b
    jam = next(E.scene_genis(i, False)[0] for i in range(7) if E.scene_genis(i, False)[0]["attack"]["attack_type"] == "jam")
    assert len(jam["attack"]["malicious_node_ids"]) == 1
