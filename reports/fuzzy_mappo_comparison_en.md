# Fuzzy Logic Inside MAPPO: Comparison of the First and Updated Methods

**Date:** 26 November 2026
**Project:** Security and Dynamic Traffic-Aware, Fuzzy Logic and Reinforcement Learning Based Distributed Routing and Resource Allocation in Wireless Networks
**Section scope:** adding fuzzy logic inside the MAPPO decision layer, testing it against cyber attacks, and choosing the method for the final project.
**Full Turkish report with all tables:** [fuzzy_mappo_karsilastirma_raporu.md](fuzzy_mappo_karsilastirma_raporu.md)

---

## 1. Summary

| Question | Answer |
|---|---|
| What changed? | Fuzzy logic was moved from "before MAPPO only" to "inside MAPPO": an ANFIS fuzzy actor and a fuzzy risk gate. |
| Overall PDR (live, 189 runs) | Fuzzy-only 88.3%, first method (MAPPO) 86.9%, **new method (Fuzzy-MAPPO) 89.5%** |
| PDR under drop attacks (blackhole + grayhole) | Fuzzy-only 72.7%, MAPPO 63.3%, **Fuzzy-MAPPO 74.4%** |
| Worst case | MAPPO 0.0% (total collapse), **Fuzzy-MAPPO 55.1%** |
| Mean delay | Fuzzy-only 29.6 ms, MAPPO 39.2 ms, Fuzzy-MAPPO 30.0 ms |
| Recommended for the project | **Fuzzy-MAPPO (ANFIS actor + fuzzy risk gate)** on the `fuzzy_main` and `fuzzy_compact` architectures |

The new method is the best of the three on average, and it removes most of the first method's blackhole weakness. The lead is small and does not hold in every attack case (see §5 and §7).

---

## 2. What We Did in This Section

### 2.1 Starting point: the first method

```
Measurements -> Mamdani security block -> risk        \
                Mamdani network block  -> suitability  -> Linear MAPPO actor -> (next hop, resource level)
```

- Fuzzy logic ran only **before** MAPPO. It produced a risk score and a suitability score for each neighbor.
- The MAPPO actor was a linear layer: 29 observations to 12 actions (4 neighbors × 3 resource levels).
- The reward was a hand-tuned linear sum of delay, risk and resource cost.
- The training simulator dropped packets at a malicious node, but it did not model the fake route reply (RREP) that a real blackhole sends to attract traffic.

### 2.2 The three options we tested

| Option | Idea | Result |
|---|---|---|
| 1. Fuzzy reward | A 10-rule Mamdani system scores each hop (delay, risk, cost, urgency) instead of the linear reward. | **Rejected.** PDR fell by 2–3 points and delay rose by 20–30 ms. |
| 2. Fuzzy action gate | Before the softmax, each neighbor's score is lowered by `4 × μ_high(risk)`. The gate is soft, so a risky neighbor can still be used if no other route exists. | **Kept.** Little effect alone; best result together with option 3. |
| 3. ANFIS fuzzy actor | The linear actor is replaced by 27 Takagi-Sugeno fuzzy rules over risk × suitability × urgency. PPO trains the rule outputs and the membership functions. | **Kept.** Largest reduction in traffic sent through attackers. |

The final method, `fmappo_anfis_gate`, uses options 2 and 3.

### 2.3 Training environment update

The simulator now models the attacks seen in the live testbed:

- In 30% of training episodes, node 2 or node 3 is malicious.
- Half of these are a **route-attracting blackhole**: a fake RREP makes the attacker look one hop from the destination.
- The other half are a **grayhole** that drops 30–80% of packets.

The linear MAPPO was also retrained in this new environment (`mappo_v2`). This shows how much of the gain comes from the environment and how much comes from the fuzzy layer.

### 2.4 Tests

1. **Synthetic test:** 2000 held-out episodes per architecture, on a seed not used for training or for choosing the variant.
2. **Live Docker test:** 5 UDP nodes, 3 architectures × 7 attacks × 3 policies × 3 repeats = **189 runs**. All runs used the same Docker image in one session.

Live inference was checked against training: 800 decisions, 0 mismatches.

---

## 3. Metrics

The same metrics as the first method were used. The new method needs no new messages and no new telemetry fields.

| Metric | Meaning |
|---|---|
| PDR | Delivered legitimate packets / generated packets |
| Delay | End-to-end mean and p95 (ms) |
| Attacker selection | How often the source picks the attacker as next hop |
| Attacker path (synthetic) | Share of packets whose path passes through the attacker |
| Detection F1 / FPR | Accuracy of the risk ≥ 0.60 flag against the true attacker label |

---

## 4. Results Against Cyber Attacks (Live Docker)

PDR per attack, averaged over the three architectures (3 runs per cell):

| Attack | Fuzzy-only | MAPPO (first) | Fuzzy-MAPPO (new) | Best |
|---|---|---|---|---|
| No attack | **97.4%** | 95.7% | 95.8% | Fuzzy-only |
| Blackhole | **73.2%** | 44.0% | 67.7% | Fuzzy-only |
| Grayhole | 72.1% | **82.6%** | 81.1% | MAPPO |
| Sinkhole | 93.2% | **95.7%** | 94.4% | MAPPO |
| Wormhole | **98.1%** | 95.2% | 92.9% | Fuzzy-only |
| Flooding | 85.8% | **96.8%** | 96.2% | MAPPO |
| DDoS | **98.3%** | 98.1% | 98.1% | tie |
| **All attacks** | 88.3% | 86.9% | **89.5%** | **Fuzzy-MAPPO** |

No single policy wins every attack. Fuzzy-MAPPO wins overall because it never fails badly:

- **Fuzzy-only** is strong against blackhole and wormhole, but weak against grayhole (72.1%) and flooding (85.8%; one `fuzzy_compact` run fell to 0%).
- **MAPPO (first method)** is strong against grayhole and flooding, but it collapses under blackhole (44.0%). On `fuzzy_compact` it delivered 0% in all 3 runs: it locked onto the fake route.
- **Fuzzy-MAPPO** stays within about 1.5 points of the best policy on grayhole, sinkhole, flooding and DDoS. It recovers most of the blackhole loss (44.0% to 67.7%).

### 4.1 Drop attacks by architecture (blackhole / grayhole PDR)

| Architecture | Fuzzy-only | MAPPO (first) | Fuzzy-MAPPO (new) |
|---|---|---|---|
| fuzzy_main | 75.3% / 70.3% | 83.1% / 84.0% | **85.7% / 84.4%** |
| fuzzy_compact | 52.7% / 82.1% | 0.0% / 77.3% | **55.1% / 86.0%** |
| fuzzy_geo | **91.7%** / 64.0% | 49.0% / **86.6%** | 62.2% / 73.0% |

- On **fuzzy_main**, the new method is best on both drop attacks. It also selects the blackhole node less often (14.7% to 10.5%).
- On **fuzzy_compact**, the new method is best on both. The blackhole cell is still unstable: 2 runs delivered 81–85%, and 1 run collapsed to 0%.
- On **fuzzy_geo**, the new method is not the best. Geographic progress is already immune to the fake RREP, so Fuzzy-only handles blackhole better.

### 4.2 Synthetic test (held-out seed 9300000)

| Architecture | Policy | PDR | Blackhole | Grayhole | Attacker path |
|---|---|---|---|---|---|
| fuzzy_main | MAPPO (first) | 60.3% | 48.7% | 54.1% | 27.2% |
| fuzzy_main | MAPPO retrained (v2) | 61.6% | 54.2% | 56.2% | 20.7% |
| fuzzy_main | **Fuzzy-MAPPO** | 61.5% | **55.9%** | **57.4%** | **15.7%** |
| fuzzy_compact | MAPPO (first) | 59.7% | 48.1% | 54.0% | 26.8% |
| fuzzy_compact | **Fuzzy-MAPPO** | **61.3%** | **57.2%** | **57.6%** | **14.2%** |
| fuzzy_geo | MAPPO (first) | **61.3%** | **51.5%** | 56.0% | 22.3% |
| fuzzy_geo | Fuzzy-MAPPO | 59.6% | 50.6% | 56.0% | 19.5% |

The synthetic PDR is lower than the live PDR because the simulator models lossy links and long queues. Compare the rows with each other, not with the live tables.

- **Environment effect:** retraining on the new attack model alone raised blackhole PDR from 48.7% to 54.2% on fuzzy_main.
- **Fuzzy layer effect:** the fuzzy actor and gate cut the attacker path further, from 20.7% to 15.7%. On fuzzy_compact the cut is from 26.8% to 14.2%.

### 4.3 What the fuzzy rules learned

PPO moved the "medium risk" membership center from 0.50 to about 0.73 in all three architectures. The model learned that a "medium" Mamdani risk score is already close to dangerous.

One of the most negative rules is "risk high AND suitability high". A blackhole looks very suitable because of its fake RREP, but its trust drops as it drops packets. This rule penalizes that pattern directly.

---

## 5. PDR and Delay Summary

| Policy | All-attack PDR | Drop-attack PDR | Worst cell | No-attack PDR | Mean delay |
|---|---|---|---|---|---|
| Fuzzy-only | 88.3% | 72.7% | 52.7% | 97.4% | 29.6 ms |
| MAPPO (first) | 86.9% | 63.3% | 0.0% | 95.7% | 39.2 ms |
| **Fuzzy-MAPPO (new)** | **89.5%** | **74.4%** | **55.1%** | 95.8% | 30.0 ms |

Compared with the first method, the new method gives:

- +2.6 points overall PDR;
- +11.1 points PDR under blackhole and grayhole;
- 9.2 ms lower mean delay (5–15 ms per architecture);
- no total collapse across all 3 runs of any cell.

The cost: with no attack, both learning policies deliver about 1.6 points less than Fuzzy-only.

---

## 6. Which Method Fits the Finishing Project

**Recommendation: use Fuzzy-MAPPO (ANFIS actor + fuzzy risk gate) as the project's main method, on the `fuzzy_main` architecture.**

Reasons:

1. **It matches the project title.** The project promises fuzzy logic *and* reinforcement learning working together. In Fuzzy-MAPPO, fuzzy rules form the policy itself, and PPO trains them. The first method only fed fuzzy scores into a linear network.
2. **It has the best overall live results:** the highest all-attack PDR (89.5%), the highest drop-attack PDR (74.4%) and the best worst case (55.1%).
3. **It is the safest against the main threat.** The first method's blackhole collapse is a serious defect for a security-focused project. The new method largely fixes it.
4. **It is explainable.** The learned rule table and membership functions can be shown and discussed in the thesis (§4.3). A linear weight matrix cannot be explained this way.
5. **It costs nothing in the network.** It needs no new control messages, and its delay is about the same as Fuzzy-only.

Keep the other two as baselines in the thesis:

- **Fuzzy-only** is the lower bound and a fallback. It is still the best choice for `fuzzy_geo` under blackhole and for wormhole.
- **MAPPO (first method)** shows why the change was needed: the blackhole collapse.

Do not use the fuzzy reward (option 1). Report it as a tested and rejected design choice.

---

## 7. Limitations

1. **Small sample:** only 3 runs per cell, and some cells vary widely (for example 0–84.5%). Per cell, the new method beats the first method 8 times, loses 6 times and ties 7 times. Run 10 repeats per cell with confidence intervals before making a strong claim.
2. **Weak cells remain:** `fuzzy_geo` under blackhole (62.2% vs Fuzzy-only 91.7%) and `fuzzy_geo` under wormhole (83.5% PDR, 0.69 false-positive rate).
3. **Not comparable with the 5 November results:** the node code changed before this session and the Docker image was rebuilt. Compare only within the 26 November matrix.
4. **Docker is not a radio channel:** there is no wireless PHY/MAC, interference or real mobility. An ns-3 study is the recommended next step.

## 8. Next Steps

1. Increase to 10 repeats per cell.
2. Improve the rules and features for wormhole and `fuzzy_geo`.
3. Retry the fuzzy reward with queue and interference inputs.
4. Port the method to ns-3 for 802.11 PHY/MAC and mobility tests.
