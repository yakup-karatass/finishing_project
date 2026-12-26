"""The torch copy used for training must equal the numpy policy used for decisions."""
import numpy as np
import pytest

torch = pytest.importorskip("torch")
from experiments.yayin import egit  # noqa: E402
from experiments.yayin.bellman import Bellman, alternative  # noqa: E402


@pytest.mark.parametrize("kind", ["fuzzy", "mlp", "beta"])
def test_twin(kind):
    w = egit.start(kind); w["lin"] = np.arange(9.).reshape(3, 3) / 9; r = np.random.default_rng(0); pol = Bellman(w, estimator=kind)
    for _ in range(20):
        k, c, m = r.integers(2, 7), 1, int(r.integers(3)); x = r.random((k, 7)) * .98
        z, q, d, act = pol.logits(x); u = q * x[:, 5]; g = act[c] + w["lin"] @ np.array([x[c, 4], x[c, 5], alternative(u, c)])
        lp = z[c] - np.log(np.exp(z - z.max()).sum()) - z.max() + g[m] - np.log(np.exp(g).sum())
        b = dict(x=torch.tensor(np.concatenate([x, np.full((k, 1), m)], 1), dtype=torch.float64)[None], mask=torch.ones(1, k, dtype=bool), c=torch.tensor([c]))
        got, _, dd = egit.forward({a: torch.tensor(np.asarray(v, float)) for a, v in w.items()}, b, kind, torch)
        assert got.item() == pytest.approx(lp, abs=1e-5) and np.allclose(dd[0].numpy(), d, atol=1e-4)


def test_delivery_uses_pdr_without_attack():
    from experiments.yayin.ozet_gecikme import deger
    assert deger({"case": "hareketli3_yok", "pdr": 98.0, "apdr": 0.0}, "teslim") == 98.0
    assert deger({"case": "sabit_bh", "pdr": 98.0, "apdr": 95.0}, "teslim") == 95.0
    assert deger({"case": "sabit_bh", "delay": None}, "delay") == 0.0
