"""P08: PyTorch Fuzzy-MAPPO training pipeline inside ns-3 (RoutingEnvironment).

Starts from the Docker-trained fmappo_anfis_gate model, fine-tunes the ANFIS
actor with PPO on ns-3 episodes (training seeds disjoint from evaluation
seeds), and writes versioned checkpoints with SHA-256 and a training log.
Shared team reward per decision interval:
    r = (d_delivered - 0.5 * d_confirmed_drops) / max(1, d_attempted)
"""
import argparse, hashlib, json, sys, time
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from algorithms.team_fmappo import (FuzzyMappoAlgorithm, RESOURCES, RULES, RULE_INPUTS, build_vector,  # noqa: E402
                                    neighbor_features, select_candidates)
from core.models.scenario import ScenarioConfig  # noqa: E402
from core.services.algorithm_factory import AlgorithmFactory  # noqa: E402
from core.services.routing_environment import RoutingEnvironment  # noqa: E402
from simulators.ns3.simulator import NS3Simulator  # noqa: E402

torch.set_default_dtype(torch.float64)
R_IDX = torch.tensor([[a, b, c] for a, b, c in RULES])


class TorchFMAPPO(torch.nn.Module):
    def __init__(self, model):
        super().__init__()
        p = model["params"]
        self.theta = torch.nn.Parameter(torch.tensor(p["theta"]))
        self.centers = torch.nn.Parameter(torch.tensor(p["centers"]))
        self.log_sigmas = torch.nn.Parameter(torch.log(torch.tensor(p["sigmas"])))
        self.beta = float(p.get("gateBeta", 4))
        self.meta = {k: v for k, v in model.items() if k not in ("params", "critic", "criticBias", "training", "ruleTable")}

    def logits(self, v, n):  # v: (29,) tensor, n candidates
        out = torch.full((12,), -1e9)
        sig = self.log_sigmas.exp().clamp(.06, .5)
        for s in range(n):
            o = 5 + 6 * s
            phi = torch.cat([torch.ones(1), v[o:o + 6], v[0:3]])
            x = phi[list(RULE_INPUTS)]
            mu = torch.exp(-((x[:, None] - self.centers) ** 2) / (2 * sig ** 2))
            firing = mu[0, R_IDX[:, 0]] * mu[1, R_IDX[:, 1]] * mu[2, R_IDX[:, 2]]
            w = firing / firing.sum().clamp_min(1e-12)
            anfis = torch.einsum("r,rsk,k->s", w, self.theta, phi)
            r = float(v[o + 3])
            high = 0.0 if r < .6 else (1.0 if r >= .82 else (r - .6) / .22)
            out[s * RESOURCES:(s + 1) * RESOURCES] = anfis - self.beta * high
        return out

    def export(self):
        return {**self.meta, "algorithm": "FMAPPO-anfis-actor-fuzzy-gate", "version": 3,
                "params": {"theta": self.theta.detach().tolist(), "centers": self.centers.detach().clamp(0, 1).tolist(),
                           "sigmas": self.log_sigmas.exp().clamp(.06, .5).detach().tolist(), "gateBeta": self.beta}}


def team_reward(prev, cur, agents):
    sent = max(1, cur.packets_sent - prev.packets_sent)
    r = ((cur.packets_received - prev.packets_received) - 0.5 * (cur.packets_dropped - prev.packets_dropped)) / sent
    return {a: float(r) for a in agents}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", type=Path, required=True)
    ap.add_argument("--episodes", type=int, default=6)
    ap.add_argument("--seed0", type=int, default=1001)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    AlgorithmFactory.register_external(FuzzyMappoAlgorithm)
    torch.manual_seed(0); rng = np.random.default_rng(0)
    base_path = ROOT.parent / "models" / "fmappo" / "fmappo_anfis_gate" / "model-fuzzy_main.json"
    model = json.loads(base_path.read_text())
    net = TorchFMAPPO(model)
    ref = FuzzyMappoAlgorithm(); ref.initialize({"simulator_id": "ns3"})
    v = torch.rand(29)
    np_l = np.concatenate([ref.slot_logits(v.numpy(), s) for s in range(4)])
    assert np.allclose(net.logits(v, 4).detach().numpy(), np_l, atol=1e-9), "Torch actor differs from reference"
    opt = torch.optim.Adam([{"params": [net.theta], "lr": 3e-3}, {"params": [net.centers, net.log_sigmas], "lr": 5e-4}])
    a.out.mkdir(parents=True, exist_ok=True)
    log = a.out / "training_log.jsonl"
    scen = ScenarioConfig.model_validate({**json.loads(a.scenario.read_text())})
    scen.simulation.algorithm_id = "team_fmappo"
    for ep in range(a.episodes):
        seed = a.seed0 + ep
        t0 = time.time()
        env = RoutingEnvironment(NS3Simulator(communication_range_m=80, shared_application_traffic=True,
                                              destination_progress=True), scen, reward=team_reward)
        buf, rewards = [], []
        with env:
            obs = env.reset(seed=seed)
            done = False
            while not done:
                actions, step_items = {}, []
                for agent, o in obs.items():
                    if not o.neighbors:
                        actions[agent] = ref._drop(o); continue
                    feats = [neighbor_features(o, n, 100) for n in o.neighbors]
                    cands = select_candidates(o, feats)
                    vec = torch.tensor(build_vector(o, cands, 0.5))
                    with torch.no_grad():
                        dist = torch.distributions.Categorical(logits=net.logits(vec, len(cands)))
                        act = int(dist.sample()); logp = float(dist.log_prob(torch.tensor(act)))
                    actions[agent] = ref._forward(o, cands[act // RESOURCES]["node_id"])
                    step_items.append((agent, vec, len(cands), act, logp))
                step = env.step(actions)
                for agent, vec, n, act, logp in step_items:
                    buf.append(dict(vec=vec, n=n, act=act, logp=logp, r=step.rewards[agent], t=len(rewards)))
                rewards.append(np.mean(list(step.rewards.values())) if step.rewards else 0.0)
                obs, done = step.observations, step.truncated
            metrics = step.metrics
        # discounted return per decision interval, then advantage = return - mean
        G, g = np.zeros(len(rewards)), 0.0
        for t in reversed(range(len(rewards))):
            g = rewards[t] + 0.98 * g; G[t] = g
        adv = (G - G.mean()) / (G.std() + 1e-8)
        losses = []
        for _ in range(4):
            idx = rng.permutation(len(buf))
            for chunk in np.array_split(idx, max(1, len(buf) // 512)):
                loss = 0
                for i in chunk:
                    b = buf[i]
                    dist = torch.distributions.Categorical(logits=net.logits(b["vec"], b["n"]))
                    ratio = torch.exp(dist.log_prob(torch.tensor(b["act"])) - b["logp"])
                    A = float(adv[b["t"]])
                    loss = loss - torch.min(ratio * A, ratio.clamp(.8, 1.2) * A) - 0.01 * dist.entropy()
                loss = loss / len(chunk)
                opt.zero_grad(); loss.backward(); opt.step(); losses.append(float(loss))
        ck = net.export()
        ck["training"] = dict(episode=ep + 1, seed=seed, scenario=a.scenario.name, base_model=str(base_path.name),
                              reward="(dDelivered-0.5*dDropped)/dAttempted", ppo=dict(clip=.2, epochs=4, gamma=.98, lr=3e-3))
        raw = json.dumps(ck).encode()
        path = a.out / f"ckpt_ep{ep + 1:02d}.json"; path.write_bytes(raw)
        rec = dict(episode=ep + 1, seed=seed, samples=len(buf), mean_reward=float(np.mean(rewards)), pdr=metrics.pdr,
                   loss=float(np.mean(losses)), seconds=round(time.time() - t0, 1), checkpoint=path.name,
                   sha256=hashlib.sha256(raw).hexdigest())
        with log.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        print(json.dumps(rec), flush=True)
    final = a.out / "model-fuzzy_main-ns3.json"; final.write_bytes(raw)
    # Reload check: the saved checkpoint reproduces the torch actor through the inference plug-in.
    chk = FuzzyMappoAlgorithm(); chk.initialize({"simulator_id": "ns3", "model_path": str(final)})
    np_l = np.concatenate([chk.slot_logits(v.numpy(), s) for s in range(4)])
    assert np.allclose(net.logits(v, 4).detach().numpy(), np_l, atol=1e-6), "Reloaded checkpoint differs"
    print("RELOAD OK sha256", hashlib.sha256(final.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
