"""MAPPO training of the fuzzy evidence routing policy on small networks (16-25 nodes).

python egit.py fuzzy|mlp|beta --out DIR [--iters 40] [--workers 10] [--seed 1]
Actions per on-path decision: next hop (soft choice over link * (1 - D) * V) and what to do with the packet
(hand over / resend elsewhere when not heard / also copy). Reward: delivered packets minus a price per extra transmission.
Every estimator starts from the same hand-set behaviour, so the comparison is about what learning adds to each.
Centralised training only: attack state in the critic, attacker labels in the counterfactual and calibration terms.
Seeds: 10000+ training, 5000+ validation. Layouts 601+ and 701+ are never used here.
"""
import argparse
import json
import multiprocessing as mp
import random
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.rl_ai import env, train as T  # noqa: E402
from experiments.yayin import ortam  # noqa: E402
from experiments.yayin.bellman import GRID, Bellman, estimate, initial, shared  # noqa: E402

COST, WIDTH, LEASH = .03, 15, .02


def start(kind, seed=0):
    """Starting weights. The MLP is fitted to the hand-set rules first, so all three begin with equal knowledge."""
    w = initial(.1)
    if kind == "fuzzy":
        return w
    r = np.random.default_rng(seed)
    z = np.concatenate([r.random((4000, 3)), np.stack([r.beta(.4, 2, 4000), r.beta(.4, 2, 4000), r.random(4000)], 1)])
    d, act = estimate(w, z, "fuzzy")
    if kind == "beta":
        one = np.stack([np.ones(len(z)), z[:, 1], z[:, 2]], 1)
        return dict(ab=np.log(np.array([.2, 1.8])), M=np.linalg.lstsq(one, act, rcond=None)[0], **shared())
    import torch
    torch.manual_seed(seed)
    net = torch.nn.Sequential(torch.nn.Linear(3, WIDTH), torch.nn.Tanh(), torch.nn.Linear(WIDTH, 4))
    opt = torch.optim.Adam(net.parameters(), lr=1e-2); x = torch.tensor(z, dtype=torch.float32); dd, aa = (torch.tensor(v, dtype=torch.float32) for v in (d, act))
    for _ in range(3000):
        o = net(x); loss = ((torch.sigmoid(o[:, 0]) - dd) ** 2).mean() * 10 + ((o[:, 1:] - aa) ** 2).mean()
        opt.zero_grad(); loss.backward(); opt.step()
    print("mlp start error", loss.item())
    W = lambda t: t.detach().numpy().astype(float)
    return dict(W1=W(net[0].weight.T), b1=W(net[0].bias), W2=W(net[2].weight.T), b2=W(net[2].bias), **shared())


def forward(w, b, kind, torch):
    """Torch twin of Bellman.logits. Returns log-probability of (hop, mode) and the drop belief logits."""
    x = b["x"]; link, sudden, f, amount, queue, value, prev = (x[..., i] for i in range(7))
    z = torch.stack([sudden, f, amount], -1)
    if kind == "mlp":
        out = torch.tanh(z @ w["W1"] + w["b1"]) @ w["W2"] + w["b2"]; d, act = torch.sigmoid(out[..., 0]), out[..., 1:]
    elif kind == "beta":
        n = 4 * amount / (1 - amount).clamp(min=1e-9); a, c = torch.exp(w["ab"])
        d = (f * n + a) / (n + a + c); act = torch.stack([torch.ones_like(d), d, amount], -1) @ w["M"]
    else:
        grid = torch.tensor(GRID); mu = torch.exp(-(z.unsqueeze(-1) - w["centers"]) ** 2 / (2 * torch.exp(2 * w["log_sigma"])))
        fire = mu[..., 0, grid[:, 0]] * mu[..., 1, grid[:, 1]] * mu[..., 2, grid[:, 2]]; fire = fire / (fire.sum(-1, keepdim=True) + 1e-12)
        d, act = torch.sigmoid(fire @ w["theta"]), fire @ w["mode"]
    u = (link * .98).clamp(1e-4, 1) * (1 - d) * torch.exp(-torch.nn.functional.softplus(w["jam"]) * queue) * value
    score = torch.exp(w["kappa"]) * torch.log(u + 1e-6) + w["stick"] * prev
    lp = torch.log_softmax(score.masked_fill(~b["mask"], -1e9), -1)
    c = b["c"][:, None]; pick = lambda t: t.gather(1, c).squeeze(1)
    other = u.masked_fill(~b["mask"], 0).scatter(1, c, 0).max(1).values
    ctx = torch.stack([pick(queue), pick(value), (other / (pick(u) + 1e-9)).clamp(0, 1.5)], -1)
    g = act.gather(1, c[..., None].expand(-1, 1, 3)).squeeze(1) + ctx @ w["lin"].T
    lm = torch.log_softmax(g, -1); m = pick(x[..., 7]).long()
    ent = -(lp.exp() * lp.clamp(min=-30)).sum(-1) - (lm.exp() * lm).sum(-1)
    return pick(lp) + lm.gather(1, m[:, None]).squeeze(1), ent, d.clamp(1e-5, 1 - 1e-5)


def scene(seed, collect):
    """25 nodes with many attackers, movement and load. Easier networks are solved by the hand-set rules (zorluk.py)."""
    r = random.Random(seed if collect else 777 + seed)
    attack = r.choices(["none", "blackhole", "grayhole"], [.08, .42, .5])[0] if collect else ["blackhole", "grayhole"][seed % 2]
    on = r.uniform(9, 11)
    sc = env.scenario(25, (10000 if collect else 5000) + seed, attack=attack, drop=r.uniform(.25, .8), frac=r.uniform(.2, .36), flows=2, rate=r.choice([100, 200, 200, 300]),
                      speed=r.choice([0, 2, 3, 3, 5]), spacing=r.choice([.5, .5, .6]), hops=(3, 7), warm=7, on=on, off=on + 11, stop=on + 12, dur=on + 13)
    return sc, collect and r.random() < .25  # a quarter of the episodes: attackers also advertise perfect paths


def rollout(job):
    kind, w, seed, collect = job
    for k in range(50):
        try:
            sc, lie = scene(seed + k * (1_000_003 if collect else 100), collect); break
        except ValueError:
            continue
    pol = Bellman(w, sample_seed=seed if collect else None, estimator=kind); pol.modes = True
    at = sc["attack"]; bad = at.get("malicious_node_ids", []); drop = at.get("packet_drop_probability", 0.0)
    pol.on, pol.off = at["start_time_s"], at["end_time_s"]; pol.liars = frozenset(bad) if lie else frozenset()
    r, traj = ortam.episode(sc, 1 + seed % 100000, pol, collect=collect)
    if traj:
        fl = sc["traffic"]["flows"]; per = fl[0]["data_rate_kbps"] * 1000 * .1 / 8 / 512 * len(fl)
        seen = [(t, n) for t, n in pol.extra if t >= fl[0]["start_time_s"]]  # the counter is read before each step
        extra = [b[1] - a[1] for a, b in zip(seen, seen[1:])][:len(traj)]
        assert len(extra) == len(traj)
        for s, e in zip(traj, extra):
            s["r"] -= COST * min(20.0, float(e) / per)
            for row in s["rows"]:
                row["cf"] *= drop; row["y"] = row["y"] * drop  # target of the belief is the drop rate, not the label
    r.pop("series", None); r.pop("react", None)
    return r, traj


def batch(trajs, critic, torch):
    old = T.P.F; T.P.F = 8
    try:
        return T.batchify(trajs, "rl", critic, torch)
    finally:
        T.P.F = old


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("kind", choices=("fuzzy", "mlp", "beta")); ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--iters", type=int, default=40); ap.add_argument("--workers", type=int, default=10); ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--seed", type=int, default=1); ap.add_argument("--val-every", type=int, default=10); ap.add_argument("--val", type=int, default=32)
    ap.add_argument("--no-rl", action="store_true", help="labelled calibration of the beliefs only; shows what RL adds")
    a = ap.parse_args(); a.out.mkdir(parents=True, exist_ok=True)
    pool = mp.get_context("fork").Pool(a.workers, maxtasksperchild=10)  # fork before torch starts threads
    import torch
    torch.manual_seed(a.seed); torch.set_num_threads(1)
    w = {k: torch.tensor(np.asarray(v), dtype=torch.float32, requires_grad=True) for k, v in start(a.kind, a.seed).items()}
    first = {k: v.detach().clone() for k, v in w.items()}
    critic = torch.nn.Sequential(torch.nn.Linear(T.G, 32), torch.nn.Tanh(), torch.nn.Linear(32, 1))
    slow = {"kappa", "stick", "centers", "log_sigma", "ab"}
    opt = torch.optim.Adam([dict(params=[v for k, v in w.items() if k not in slow], lr=1e-2),
                            dict(params=[v for k, v in w.items() if k in slow], lr=4e-3), dict(params=critic.parameters(), lr=5e-3)])
    best, seed, it, ckpt = -1e9, a.seed * 10_000_019, 0, a.out / "ckpt.pt"
    if ckpt.exists():
        c = torch.load(ckpt, weights_only=False); best, seed, it = c["best"], c["seed"], c["it"]
        with torch.no_grad():
            for k, v in w.items():
                v.copy_(c["w"][k])
        critic.load_state_dict(c["critic"]); opt.load_state_dict(c["opt"]); torch.set_rng_state(c["rng"])
    log = open(a.out / "train.jsonl", "a", buffering=1); write = lambda **r: log.write(json.dumps(r) + "\n")
    print("parameters", sum(v.numel() for v in w.values()), flush=True)
    while True:
        torch.save(dict(best=best, seed=seed, it=it, w={k: v.detach() for k, v in w.items()}, critic=critic.state_dict(), opt=opt.state_dict(), rng=torch.get_rng_state()), str(ckpt) + ".tmp")
        Path(str(ckpt) + ".tmp").replace(ckpt)
        t0 = time.time(); now = {k: v.detach().numpy().astype(float).copy() for k, v in w.items()}
        if it % a.val_every == 0 or it >= a.iters:
            res = [r for r, _ in pool.map(rollout, [(a.kind, now, s, False) for s in range(a.val)], chunksize=1)]
            ok = [r for r in res if "error" not in r]; score = float(np.mean([r["apdr"] for r in ok])) if ok else -1e9
            write(it=it, val=score, extra=float(np.mean([r["extra"] or 0 for r in ok] or [0])), copies=float(np.mean([r["copies"] or 0 for r in ok] or [0])),
                  delay=float(np.mean([r["delay"] or 0 for r in ok] or [0])), failed=len(res) - len(ok), time=time.strftime("%H:%M"))
            if score > best and len(ok) >= .9 * len(res):
                best = score; np.savez(a.out / "best.npz", **now)
            np.savez(a.out / "last.npz", **now)
            if it >= a.iters:
                break
        res = pool.map(rollout, [(a.kind, now, seed + i, True) for i in range(a.batch)], chunksize=1); seed += a.batch
        trajs = [t for r, t in res if "error" not in r and t]
        if not any(s["rows"] for t in trajs for s in t):
            write(it=it, skipped=[r.get("error") for r, _ in res]); it += 1; continue
        b, gs, rets = batch(trajs, critic, torch); n = len(b["c"]); stat = []
        for _ in range(40 if it == 0 else 5):  # the critic learns first, then the actor moves
            for idx in torch.randperm(len(gs)).split(512):
                loss = ((critic(gs[idx]).squeeze(-1) - rets[idx]) ** 2).mean(); opt.zero_grad(); loss.backward(); opt.step()
        if it == 0:
            b, gs, rets = batch(trajs, critic, torch)
        for _ in range(4):
            for idx in torch.randperm(n).split(1024):
                mb = {k: v[idx] for k, v in b.items()}
                new, ent, d = forward(w, mb, a.kind, torch); ratio = torch.exp(new - mb["lp"])
                pg = -torch.min(ratio * mb["adv"], ratio.clamp(1 - T.CLIP, 1 + T.CLIP) * mb["adv"]).mean()
                y, p = mb["y"][mb["mask"]], d[mb["mask"]]
                cal = -(y * torch.log(p) + (1 - y) * torch.log(1 - p)).mean()
                near = sum(((v - first[k]) ** 2).mean() for k, v in w.items())
                loss = .5 * cal + LEASH * near + (0 if a.no_rl else pg - .003 * ent.mean())
                opt.zero_grad(); loss.backward(); torch.nn.utils.clip_grad_norm_(list(w.values()), .5); opt.step()
                stat.append((ent.mean().item(), (ratio - 1).abs().mean().item(), cal.item()))
        m = [r for r, _ in res if "error" not in r]; s = np.mean(stat, 0); mode = b["x"][:, 0, 7].numpy()
        write(it=it, pdr=float(np.mean([r["pdr"] for r in m])), apdr=float(np.mean([r["apdr"] for r in m if r["apdr"] is not None] or [0])), errors=len(res) - len(m), n=n,
              ent=float(s[0]), shift=float(s[1]), cal=float(s[2]), modes=[round(float((mode == k).mean()), 3) for k in range(3)], sec=round(time.time() - t0, 1))
        it += 1
    pool.close(); print("DONE", a.kind, "iters", it, "best", best)


if __name__ == "__main__":
    main()
