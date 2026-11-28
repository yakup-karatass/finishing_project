# Security validation — 2026-11-26

Functional validation, not a multi-seed algorithm benchmark. The verified
working tree is `687f750` plus pre-existing user work and this security package.
See [reproducibility](REPRODUCIBILITY.md).

## Standalone probability tests

Each row used 20,000 eligible reception decisions. Replay, per-node stream
independence and changed-seed checks passed.

| Target p | Dropped | Realized fraction |
|---|---:|---:|
| 0 | 0 | 0 |
| 0.25 | 5,069 | 0.25345 |
| 0.50 | 10,020 | 0.50100 |
| 0.75 | 14,988 | 0.74940 |
| 1 | 20,000 | 1 |

## Static chain integration

Each run attempted 585 application datagrams. The attack was active at 10–20 s
within a 30 s run. Whole-run PDR includes pre/post-attack delivery, so blackhole
whole-run PDR is not expected to be zero.

| Case | Eligible receptions | Security drops | Delivered | Whole-run PDR |
|---|---:|---:|---:|---:|
| No attack | 0 | 0 | 585 | 100% |
| Blackhole | 244 | 244 | 341 | 58.29% |
| Grayhole p=0 | 244 | 0 | 585 | 100% |
| Grayhole p=0.25 | 244 | 69 | 516 | 88.21% |
| Grayhole p=0.50 | 244 | 143 | 442 | 75.56% |
| Grayhole p=0.75 | 244 | 191 | 394 | 67.35% |
| Grayhole p=1 | 244 | 244 | 341 | 58.29% |
| Grayhole p=0.50, two attackers | 345 | 192 | 393 | 67.18% |

All final ledgers had pending=0 in these controlled runs. Pre-attack delivery,
post-attack recovery, HELLO continuity and packet identities passed. p=0 matched
baseline application counters; p=1 matched blackhole. Repeated p=0.5 reproduced
all phase counters. Mild Random Waypoint/Random Walk/Gauss–Markov cases each
had 244 eligible, 143 drops and 442 delivered, and passed their checks.

## Regression and evidence

- Python: 165 passed in 1.17 s on Ubuntu; Windows cross-check also 165 passed.
- C++: all four build targets and security/routing/mobility tests passed.
- Security: all 12 integration runs passed.
- AODV, OLSR, Random, ETX, custom ACTION validation, stage-7 telemetry, all 16
  mobility/algorithm combinations and route expiration passed.
- No skipped/inconclusive checks found in the final log.

Raw evidence in the task output bundle:
`manet-security-20261126T105347Z.log` and
`manet-security-results-20261126T105347Z.json`.

## Static multihop benchmark

All 40 ns-3 runs completed for the [chain and diamond scenarios](ALGORITHM_BENCHMARK.md#static-multihop-baselines).
Every algorithm and seed recorded 585 transmitted packets. Aggregate means
across seeds 42–46 follow. Delay is measured for delivered packets.

| Topology | Algorithm | PDR (%) | Delay (ms) | Goodput (kbps) |
|---|---|---:|---:|---:|
| Chain | AODV | 98.97 | 4.34 | 79.05 |
| Chain | OLSR | 77.40 | 2.73 | 61.82 |
| Chain | Random | 83.90 | 151.62 | 67.01 |
| Chain | Greedy ETX | 25.71 | 1297.52 | 20.53 |
| Diamond | AODV | 98.43 | 3.22 | 78.62 |
| Diamond | OLSR | 100.00 | 1.81 | 79.87 |
| Diamond | Random | 100.00 | 1.82 | 79.87 |
| Diamond | Greedy ETX | 100.00 | 1.80 | 79.87 |

On the chain, Greedy ETX PDR ranged from 3.08% to 51.97%. The native and
custom measurement scopes remain distinct. Raw and summarized outputs are in
`multihop-20261126T115032Z/` in the task output bundle.

### Greedy ETX chain traces

All five traced reruns reproduced the original delivery counts. The source
and first relay chose each other in 1,011 of the 1,200 decision steps during
traffic. Of 2,925 application datagrams, 2,420 showed a loop in consecutive
acknowledged Wi-Fi hops. Of these, 2,079 did not reach the sink and 855 had
an explicit IPv4 TTL drop. A total of 341 looped datagrams did reach the sink.

The first relay picked the source 1,014 times. It saw lower reverse ETX in
515 decisions, missing onward ETX in 442, and tied ETX in 57. In the first
decision with traffic for seed 42 both candidates had ETX 1. The relay
chose the lower ID and the first datagram accumulated 64 acknowledged
MAC hops before a TTL drop. Unconfirmed outcomes remain pending.

Trace evidence: `etx-chain-trace-20261126T115704Z/` in the task output bundle.

## Moving multihop benchmark

All 40 runs completed using the same workloads as the static pilot and
Random Walk at 0.15–0.30 m/s. Seeds were paired from 42 to 46. Every run
had 585 packet sends and 585 IPv4 diagnostic tags. The static ETX control
reproduced 169 TTL drops. Ubuntu pytest passed all 195 tests.

| Topology | Algorithm | Mean PDR (%) | Mean delay (ms) | Mean goodput (kbps) | Loop packets | TTL drops |
|---|---|---:|---:|---:|---:|---:|
| Chain | AODV | 98.12 | 4.96 | 78.37 | 0 | 0 |
| Chain | OLSR | 76.85 | 2.72 | 61.39 | 0 | 0 |
| Chain | Random | 83.83 | 70.78 | 66.96 | 1536 | 428 |
| Chain | Greedy ETX | 18.97 | 905.26 | 15.16 | 2350 | 860 |
| Diamond | AODV | 79.21 | 2.69 | 63.27 | 0 | 0 |
| Diamond | OLSR | 100.00 | 1.79 | 79.87 | 0 | 0 |
| Diamond | Random | 100.00 | 1.79 | 79.87 | 0 | 0 |
| Diamond | Greedy ETX | 100.00 | 1.78 | 79.87 | 0 | 0 |

Loop and TTL counts are totals over five seeds. Delay excludes trials with
no delivery. AODV on diamond seed 43 delivered 0 of 585 packets without
detected loops or TTL drops. The other AODV diamond seeds achieved
96.07–100% PDR. These counters do not establish the cause of seed 43.
Raw and summarized outputs are in `mobile-multihop-20261126T120359Z/`.

## Fixed-power radio energy benchmark

The ns-3.47 static three-hop chain ran all 40 combinations of four
algorithms, two initial radio power levels and seeds 42–46. Both levels
used the same 80 m range, shared UDP accounting, 585 offered datagrams
per run and 100 J initial battery energy per node. The radio energy totals
include all four nodes. Differences below are 12 dBm minus 20 dBm.

| Algorithm | PDR at 12 dBm (%) | PDR at 20 dBm (%) | Energy at 12 dBm (J) | Energy at 20 dBm (J) | Energy difference (J) |
|---|---:|---:|---:|---:|---:|
| AODV | 98.97 | 98.97 | 98.91 | 100.45 | −1.54 |
| OLSR | 77.40 | 77.40 | 98.78 | 100.02 | −1.23 |
| Random | 84.03 | 83.90 | 102.35 | 112.97 | −10.62 |
| Greedy ETX | 21.71 | 25.71 | 104.66 | 120.52 | −15.86 |

Mean energy per delivered bit decreased at 12 dBm for all four baselines.
Greedy ETX's mean PDR decreased by 4.00 percentage points, with a paired
standard deviation of 13.11 points over five seeds. These measurements
describe the static chain and its configured load.

Evidence: `manet-energy-20261126T145248Z.log` and
`fixed-power-energy-20261126T145248Z/power_comparison.csv` in the task output bundle.

## Static chain with background load

All 40 ns-3.47 trials completed with four algorithms, seeds 42–46, and
matched 80 m chain scenarios. Every trial attempted 585 foreground datagrams.
The loaded condition also attempted 1,953 separate background datagrams per
trial (800 kbps during seconds 10–20). Both ledgers reconciled deliveries,
confirmed drops and pending datagrams. The foreground payload counts and
IPv4 instrumentation coverage were audited independently from the CSV files.

| Algorithm | Control PDR (%) | Loaded PDR (%) | Paired difference (points) | Loop packets, control → loaded | TTL drops, control → loaded |
|---|---:|---:|---:|---:|---:|
| AODV | 98.97 | 98.97 | 0.00 | 0 → 0 | 0 → 0 |
| OLSR | 77.40 | 75.59 | −1.81 | 0 → 0 | 0 → 0 |
| Random | 83.90 | 82.39 | −1.50 | 1621 → 1791 | 468 → 242 |
| Greedy ETX | 25.71 | 33.50 | +7.79 | 2389 → 1882 | 855 → 325 |

The Greedy ETX PDR differences ranged from −50.77 to +65.30 points across
the five matched seeds. The observed mean describes this load and topology
and is sensitive to the seed. Loop and TTL counts are sums across five seeds.

Evidence: `manet-workbench-20261126T155937Z.log` and
`background-20261126T155937Z/load_comparison.csv` in the task output bundle.
