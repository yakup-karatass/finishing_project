"""MAPPO training in ns-3: shared actor, centralised critic, team reward.

python train.py rl|ai --until 02:45 --workers 5 --out DIR
Only agents on an active path receive gradient. The critic sees global training
data (attack state, attackers on the previous path); the actor never does.
Advantage = team GAE + a counterfactual (COMA-style) term: the expected minus the
actual chance of handing the packet to an attacker. That term uses labels, so it
exists only during centralised training.
Topologies 10000+ train, 5000+ validate; the evaluation uses 1-99.
"""
import argparse
import datetime as dt
import json
import multiprocessing as mp
import os
import random
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.rl_ai import env, policies as P  # noqa: E402

GAMMA, LAM, CLIP, G, CF = .95, .9, .2, 10, 1.0


def deadline(text):
    """Next occurrence of HH:MM as a timestamp."""
    now = dt.datetime.now(); h, m = map(int, text.split(":"))
    t = now.replace(hour=h, minute=m, second=0, microsecond=0)
    return (t if t > now else t + dt.timedelta(days=1)).timestamp()


def train_scenario(seed):
    r = random.Random(seed)
    on = r.uniform(9, 14)
    attack = r.choices(["none", "blackhole", "grayhole"], [.12, .42, .46])[0]
    return env.scenario(r.choice([16, 25, 25]), 10000 + seed, attack=attack, drop=r.uniform(.2, .9), frac=r.uniform(.12, .3),
                        flows=1, rate=r.choice([100, 100, 200, 400]), speed=r.choice([0, 0, 1, 3, 5]), hops=(2, 5),
                        warm=7, on=on, off=on + r.uniform(8, 13), stop=27, dur=28)


def rollout(job):
    kind, weights, seed, collect, blind = job
    for k in range(50):
        try:
            sc = train_scenario(seed + k * 1_000_003) if collect else env.scenario(
                36, 5000 + seed, attack=["blackhole", "grayhole", "grayhole", "blackhole"][seed % 4], drop=[1, .5, .25, 1][seed % 4],
                speed=3 if seed % 8 >= 4 else 0, flows=2, hops=(3, 6),
                warm=8, on=12, off=26, stop=28, dur=29)
            break
        except ValueError:
            if not collect:
                raise
    return env.episode(sc, 1 + seed % 100000, P.Policy(kind, weights, sample_seed=seed if collect else None, blind=blind), collect=collect)


def batchify(trajs, kind, critic, torch):
    """Team GAE per episode, then one padded batch over all on-path decisions."""
    rows, adv, ret, gs, rs = [], [], [], [], []
    for tr in trajs:
        if len(tr) < 2:
            continue
        g = np.stack([s["g"] for s in tr]); r = np.array([s["r"] for s in tr], np.float32)
        with torch.no_grad():
            v = critic(torch.tensor(g)).squeeze(-1).numpy()
        a = np.zeros(len(r), np.float32); run = 0.0
        for t in reversed(range(len(r))):
            nxt = v[t + 1] if t + 1 < len(r) else v[t]
            run = r[t] + GAMMA * nxt - v[t] + GAMMA * LAM * run; a[t] = run
        gs.append(g); rs.append(a + v)
        for s, ad in zip(tr, a):
            for row in s["rows"]:
                rows.append(row); adv.append(ad)
    n, k = len(rows), max(len(r["x"]) for r in rows)
    b = dict(x=np.zeros((n, k, rows[0]["x"].shape[1]), np.float32), mask=np.zeros((n, k), bool), y=np.zeros((n, k), np.float32))
    if kind == "ai":
        b.update(hist=np.zeros((n, k, P.HIST, P.F), np.float32), cnt=np.zeros((n, k), np.int64), h0=np.zeros((n, k, P.H), np.float32))
    for i, r in enumerate(rows):
        m = len(r["x"]); b["mask"][i, :m] = True
        for name in b:
            if name != "mask":
                b[name][i, :m] = r[name]
    b = {a: torch.tensor(v) for a, v in b.items()}
    adv = np.array(adv, np.float32)
    b.update(c=torch.tensor([r["c"] for r in rows]), lp=torch.tensor([r["lp"] for r in rows], dtype=torch.float32),
             adv=torch.tensor((adv - adv.mean()) / (adv.std() + 1e-6) + CF * np.array([r["cf"] for r in rows], np.float32)))
    return b, torch.tensor(np.concatenate(gs)), torch.tensor(np.concatenate(rs))


def fr_parts(w, b, torch):
    """Torch twin of policies.fr_logits on a padded batch: (fuzzy base, learned residual)."""
    x, mask = b["x"], b["mask"]
    fwd = (x[..., 7] > 0) & mask
    pool = torch.where(fwd.any(-1, keepdim=True), fwd, mask).float()
    base = x[..., 6] * (1 - x[..., 5]) / P.FR_TAU + P.FR_POOL * pool
    u = x[..., [3, 4, P.F, P.F + 2, P.F + 3]]
    hi = torch.sigmoid((u - w["c1"]) / torch.exp(w["s1"]))
    mu1 = torch.stack([1 - hi, hi], -1)                                       # (..., 5, 2)
    r32 = torch.tensor(P.RULES32)
    fire1 = mu1[..., 0, r32[:, 0]] * mu1[..., 1, r32[:, 1]] * mu1[..., 2, r32[:, 2]] * mu1[..., 3, r32[:, 3]] * mu1[..., 4, r32[:, 4]]
    fire1 = fire1 / (fire1.sum(-1, keepdim=True) + 1e-9)
    a = torch.stack([fire1 @ torch.sigmoid(w["q1"]), x[..., 6], x[..., 7]], -1)
    rules = torch.tensor(P.RULES)
    phi = torch.cat([torch.ones_like(x[..., :1]), x], -1)
    mu = torch.exp(-(a.unsqueeze(-1) - w["centers"]) ** 2 / (2 * torch.exp(2 * w["log_sigma"])))
    fire = mu[..., 0, rules[:, 0]] * mu[..., 1, rules[:, 1]] * mu[..., 2, rules[:, 2]]
    fire = fire / (fire.sum(-1, keepdim=True) + 1e-9)
    return base, ((fire @ w["theta"]) * phi).sum(-1) + w["stick"] * x[..., 9]


def residual_penalty(w, b, torch):
    """Price for leaving the fuzzy base: mean square of the residual, centred per decision over its candidates."""
    _, d = fr_parts(w, b, torch)
    m = b["mask"].float()
    c = d - (d * m).sum(-1, keepdim=True) / m.sum(-1, keepdim=True).clamp(min=1)
    return ((c ** 2) * m).sum() / m.sum().clamp(min=1)


def forward(w, b, kind, torch):
    """Torch twin of policies.anfis_logits / gru / ai_heads. Returns masked log-probs and attack logits."""
    x = b["x"]
    if kind == "fr":
        base, d = fr_parts(w, b, torch)
        z, attack = base + d, None
    elif kind == "fx":
        u = x[..., [3, 4, P.F, P.F + 2]]
        hi = torch.sigmoid((u - w["c1"]) / torch.exp(w["s1"]))
        mu1 = torch.stack([1 - hi, hi], -1)                                   # (..., 4, 2)
        r16 = torch.tensor(P.RULES16)
        fire1 = mu1[..., 0, r16[:, 0]] * mu1[..., 1, r16[:, 1]] * mu1[..., 2, r16[:, 2]] * mu1[..., 3, r16[:, 3]]
        fire1 = fire1 / (fire1.sum(-1, keepdim=True) + 1e-9)
        risk = fire1 @ torch.sigmoid(w["q1"])
        a = torch.stack([risk, x[..., 6], x[..., 7]], -1)
        rules = torch.tensor(P.RULES)
        phi = torch.cat([torch.ones_like(x[..., :1]), x], -1)
        mu = torch.exp(-(a.unsqueeze(-1) - w["centers"]) ** 2 / (2 * torch.exp(2 * w["log_sigma"])))
        fire = mu[..., 0, rules[:, 0]] * mu[..., 1, rules[:, 1]] * mu[..., 2, rules[:, 2]]
        fire = fire / (fire.sum(-1, keepdim=True) + 1e-9)
        z, attack = ((fire @ w["theta"]) * phi).sum(-1) + w["stick"] * x[..., 9], None
    elif kind == "rl":
        rules = torch.tensor(P.RULES)
        phi = torch.cat([torch.ones_like(x[..., :1]), x], -1)
        mu = torch.exp(-(x[..., list(P.RULE_IN)].unsqueeze(-1) - w["centers"]) ** 2 / (2 * torch.exp(2 * w["log_sigma"])))
        fire = mu[..., 0, rules[:, 0]] * mu[..., 1, rules[:, 1]] * mu[..., 2, rules[:, 2]]
        fire = fire / (fire.sum(-1, keepdim=True) + 1e-9)
        z, attack = ((fire @ w["theta"]) * phi).sum(-1), None
    else:
        h = b["h0"]
        for t in range(P.HIST):
            u = b["hist"][:, :, t]
            zt = torch.sigmoid(u @ w["Wx"][0].T + h @ w["Wh"][0].T + w["bh"][0])
            rt = torch.sigmoid(u @ w["Wx"][1].T + h @ w["Wh"][1].T + w["bh"][1])
            ct = torch.tanh(u @ w["Wx"][2].T + (rt * h) @ w["Wh"][2].T + w["bh"][2])
            h = torch.where((t < b["cnt"]).unsqueeze(-1), (1 - zt) * h + zt * ct, h)
        u = torch.cat([h, x], -1)
        attack = u @ w["A"] + w["a0"]
        z = torch.tanh(u @ w["P1"].T + w["p1"]) @ w["P2"] + x @ w["skip"]
    return torch.log_softmax(z.masked_fill(~b["mask"], -1e9), -1), attack


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("kind", choices=("rl", "ai", "fx", "fr")); ap.add_argument("--until", required=True)
    ap.add_argument("--workers", type=int, default=5); ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--batch", type=int, default=12); ap.add_argument("--max-iters", type=int, default=10 ** 6); ap.add_argument("--val-every", type=int, default=20)
    ap.add_argument("--seed", type=int, default=0); ap.add_argument("--blind", action="store_true", help="hide the fuzzy scores (ablation)")
    ap.add_argument("--res-l2", type=float, default=.05, help="fr: price per unit of squared residual (distance from the fuzzy base)")
    a = ap.parse_args(); end = deadline(a.until); a.out.mkdir(parents=True, exist_ok=True)
    pool = mp.get_context("fork").Pool(a.workers, maxtasksperchild=20)  # fork before torch starts threads
    import torch
    torch.manual_seed(a.seed); torch.set_num_threads(1)
    w = {k: torch.tensor(np.asarray(v), dtype=torch.float32, requires_grad=True) for k, v in P.init_params(a.kind, a.seed).items()}
    critic = torch.nn.Sequential(torch.nn.Linear(G, 32), torch.nn.Tanh(), torch.nn.Linear(32, 1))
    opt = torch.optim.Adam([dict(params=list(w.values()), lr=3e-3 if a.kind in ("rl", "fx", "fr") else 2e-3), dict(params=critic.parameters(), lr=3e-3)])
    save = lambda name: np.savez(a.out / name, **{k: v.detach().numpy() for k, v in w.items()})
    best, seed, it = -1e9, a.seed * 10_000_019, 0
    ckpt = a.out / "ckpt.pt"
    if ckpt.exists():  # continue after a shutdown
        c = torch.load(ckpt, weights_only=False); best, seed, it = c["best"], c["seed"], c["it"]
        with torch.no_grad():
            for k, v in w.items():
                v.copy_(c["w"][k])
        critic.load_state_dict(c["critic"]); opt.load_state_dict(c["opt"]); torch.set_rng_state(c["rng"])
    log = open(a.out / "train.jsonl", "a", buffering=1)
    while True:
        torch.save(dict(best=best, seed=seed, it=it, w={k: v.detach() for k, v in w.items()}, critic=critic.state_dict(), opt=opt.state_dict(),
                        rng=torch.get_rng_state()), str(ckpt) + ".tmp"); fd = os.open(str(ckpt) + ".tmp", os.O_RDONLY); os.fsync(fd); os.close(fd); os.replace(str(ckpt) + ".tmp", ckpt)
        t0 = time.time(); now = {k: v.detach().numpy().copy() for k, v in w.items()}
        if (it and it % a.val_every == 0) or time.time() > end - 240 or it >= a.max_iters:
            res = [r for r, _ in pool.map(rollout, [(a.kind, now, s, False, a.blind) for s in range(18)], chunksize=1)]
            ok = [r for r in res if "error" not in r]
            score = float(np.mean([r["pdr"] if r["apdr"] is None else r["apdr"] for r in ok])) if ok else -1e9
            log.write(json.dumps(dict(it=it, val=score, val_pick=float(np.mean([r["pick"] for r in ok if r["pick"] is not None] or [0])),
                                      val_agree=sum(r["agree"] for r in ok) / max(1, sum(r["contested"] for r in ok)), failed=len(res) - len(ok), time=time.strftime("%H:%M"))) + "\n")
            if score > best:
                best = score; save("best.npz")
            save("last.npz")
            if time.time() > end - 240 or it >= a.max_iters:
                break
        res = pool.map(rollout, [(a.kind, now, seed + i, True, a.blind) for i in range(a.batch)], chunksize=1); seed += a.batch
        trajs = [t for r, t in res if "error" not in r and t]
        if not any(s["rows"] for t in trajs for s in t):
            log.write(json.dumps(dict(it=it, skipped=[r.get("error") for r, _ in res])) + "\n"); it += 1; continue
        b, gs, rets = batchify(trajs, a.kind, critic, torch)
        n = len(b["c"]); ent_coef = max(.002, .01 * (1 - it / 200)); stat = []
        for _ in range(4):
            for idx in torch.randperm(n).split(1024):
                mb = {k: v[idx] for k, v in b.items()}
                lp, att = forward(w, mb, a.kind, torch)
                new = lp.gather(1, mb["c"][:, None]).squeeze(1); ratio = torch.exp(new - mb["lp"])
                pg = -torch.min(ratio * mb["adv"], ratio.clamp(1 - CLIP, 1 + CLIP) * mb["adv"]).mean()
                ent = -(lp.exp() * lp.clamp(min=-30)).sum(-1).mean()
                loss = pg - ent_coef * ent
                if att is not None:
                    loss = loss + .5 * torch.nn.functional.binary_cross_entropy_with_logits(att[mb["mask"]], mb["y"][mb["mask"]])
                if a.kind == "fr":
                    loss = loss + a.res_l2 * residual_penalty(w, mb, torch)
                vi = torch.randint(len(gs), (512,)); loss = loss + .5 * ((critic(gs[vi]).squeeze(-1) - rets[vi]) ** 2).mean()
                opt.zero_grad(); loss.backward(); torch.nn.utils.clip_grad_norm_(list(w.values()), .5); opt.step()
                stat.append((pg.item(), ent.item(), (ratio - 1).abs().mean().item()))
        m = [r for r, _ in res if "error" not in r]
        log.write(json.dumps(dict(it=it, pdr=float(np.mean([r["pdr"] for r in m])), apdr=float(np.mean([r["apdr"] for r in m if r["apdr"] is not None] or [0])),
                                  errors=len(res) - len(m), n=n, ent=float(np.mean([s[1] for s in stat])), shift=float(np.mean([s[2] for s in stat])), sec=round(time.time() - t0, 1))) + "\n")
        it += 1
    pool.close()
    print("DONE", a.kind, "iters", it, "best", best)


if __name__ == "__main__":
    main()
