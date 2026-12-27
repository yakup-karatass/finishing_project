"""fr (fuzzy-anchored residual): starts as Fuzzy-only, numpy and torch agree, advertisement gap and penalty behave."""
import numpy as np
import pytest

from experiments.rl_ai import policies as P


def rows(n, rng, fwd=None):
    x = rng.uniform(0, 1, (n, P.FR)).astype(np.float32)
    x[:, 7] = fwd if fwd is not None else rng.choice([0.0, 1.0], n)
    return x


def test_untrained_fr_picks_the_fuzzy_choice():
    rng = np.random.default_rng(0); w = P.init_params("fr", 0)
    for _ in range(200):
        n = int(rng.integers(2, 8)); x = rows(n, rng)
        z = P.fr_logits(w, x, [n])
        f = x[:, 6] * (1 - x[:, 5]); pool = x[:, 7] > 0
        if not pool.any():
            pool[:] = True
        assert int(np.argmax(z)) == int(np.argmax(np.where(pool, f, -1)))
        assert np.allclose(P.fr_residual(w, x), 0)


def test_advert_gap_flags_the_over_good_claim():
    x = np.zeros((4, P.FR), np.float32); x[:, 8] = [.5, .6, .5, .1]   # one neighbour claims 1 hop, the others 5-6
    g = P.advert_gap(x)
    assert g[3] == pytest.approx(.4) and g[:3].max() <= .1 + 1e-6
    assert P.advert_gap(x[:1]).tolist() == [0.0]


def test_numpy_and_torch_agree_and_penalty_is_zero_at_start():
    torch = pytest.importorskip("torch")
    from experiments.rl_ai import train as T
    rng = np.random.default_rng(1); w = P.init_params("fr", 0)
    w["theta"] = rng.normal(0, .3, w["theta"].shape); w["stick"] = np.array(.7)
    sizes = [3, 5, 2]; xs = [rows(k, rng) for k in sizes]
    z = P.fr_logits(w, np.concatenate(xs), sizes)
    b = dict(x=torch.zeros((3, 5, P.FR)), mask=torch.zeros((3, 5), dtype=torch.bool))
    for i, x in enumerate(xs):
        b["x"][i, :len(x)] = torch.tensor(x); b["mask"][i, :len(x)] = True
    tw = {k: torch.tensor(np.asarray(v), dtype=torch.float32) for k, v in w.items()}
    base, d = T.fr_parts(tw, b, torch)
    got = torch.cat([(base + d)[i, :k] for i, k in enumerate(sizes)]).numpy()
    assert np.allclose(got, z, atol=1e-4)
    w0 = {k: torch.tensor(np.asarray(v), dtype=torch.float32) for k, v in P.init_params("fr", 0).items()}
    assert float(T.residual_penalty(w0, b, torch)) == pytest.approx(0, abs=1e-9)
    assert float(T.residual_penalty(tw, b, torch)) > 0
