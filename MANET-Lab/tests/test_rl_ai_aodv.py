from experiments.rl_ai import aodv_attack as A


def test_jobs_are_the_stab_attack_cases_on_the_same_topologies():
    js = list(A.jobs(12))
    assert len(js) == 12 * 7 and {j["topo"] for j in js} == set(range(201, 213))
    assert all(j["attack"] in ("blackhole", "grayhole") and j["seed"] == j["topo"] for j in js)


def test_compare_pairs_topologies_and_averages_training_seeds():
    row = lambda p, t, v, c="sabit_bh": dict(case=c, topo=t, policy=p, apdr=v)
    stab = [row("ai@1", 1, 70), row("ai@2", 1, 80), row("ai@1", 2, 60), row("fz", 1, 50), row("fz", 3, 99)]
    out = A.compare(stab, [row("aodv", 1, 40), row("aodv", 2, 50)], draws=200)
    assert out["ai", "hepsi"]["n"] == 2 and out["ai", "hepsi"]["diff"] == 22.5
    assert out["fz", "hepsi"] | dict(lo=0, hi=0) == dict(n=1, method=50, aodv=40, diff=10, lo=0, hi=0)
