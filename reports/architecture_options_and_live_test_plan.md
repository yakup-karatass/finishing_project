# Architecture Options and Live Virtual-Node Test Report

> **Historical baseline report:** These are the earlier 45 runs that compared a weighted-score proxy, ETX and geographic forwarding. They did not use a complete Mamdani fuzzy inference system in all options and did not include RL. For the project-aligned three-fuzzy-architecture rerun, use `reports/turkce_karar_raporu.md` and `data/fuzzy_architecture_summary.csv`; the earlier ETX recommendation below is superseded.

## Executive result

The full matrix completed successfully: 3 forwarding architectures × 5 metric bundles × 3 repeats = 45 runs. Each run lasted 20 seconds, used five isolated Linux containers, and sent live UDP beacons, route discovery, data and acknowledgements over Docker networking. The strongest low-overhead candidate in this experiment is **compact ETX with M2 (PRR/RTT plus local send backlog)**. Its pooled end-to-end ACK delivery ratio was 98.12%, tied with geographic M4, while it used 104,003 average control transmit bytes per run versus 137,939 for geographic M4 and held 1,979 versus 2,560 average neighbor-state bytes across all nodes. This makes ETX+M2 a reasonable SRS prototype baseline, subject to the limitations below.

The current fuzzy design with M1 delivered 95.62% pooled and had the lowest mean delay (2.221 ms) and lower control traffic (99,925 bytes) than ETX+M2. If delay and simplicity matter more than delivery ratio, it remains a useful baseline. The differences come from this small deterministic topology and three timing repetitions; they do not establish general wireless-network superiority.

## Architectures compared

1. **Fuzzy staged design (current architecture):** locally measured neighbor delivery evidence and RTT, bounded neighbor state, queue/resource indicators, AODV-like route discovery, then weighted fuzzy suitability scoring. The current prototype does not implement watchdog/2ACK attack detection.
2. **Compact ETX + queue + progress:** direct-link delivery/RTT, application send backlog, and route progress feed a weighted next-hop score. It stores only bounded per-neighbor summaries.
3. **Geographic opportunistic forwarding:** forward to a reachable neighbor with positive destination progress and acceptable link quality; bounded discovery is used where the geographic choice cannot progress.

## Metric bundles

- **M1:** observed neighbor packet reception ratio (PRR) and RTT.
- **M2:** M1 plus the local application send backlog.
- **M3:** M2 plus process CPU time and cgroup memory.
- **M4:** M3 plus sequence-gap link-stability evidence.
- **M5:** M4 plus cumulative data-byte counters.

Metrics are updated locally and exchanged as compact control summaries. No node retains full packet histories from all peers. M5 is deliberately the broadest bundle; its additional counters increase both state and protocol bytes.

## Results

Pooled PDR is source ACKs divided by source-generated packets summed over three repeats. Mean delay and mean run p95 are averages of the three per-run statistics. Control bytes count actual application-level control datagram payload bytes transmitted by all five nodes; IP/UDP headers are excluded. State is the sum of serialized neighbor summaries at all nodes at run end. A small number of packets can remain in flight at the end of the fixed run window, so ACK PDR is the comparable success measure.

| Architecture | Metrics | Pooled PDR | Mean delay (ms) | Mean run p95 (ms) | Mean control TX (B/run) | Control B/delivered | Mean neighbor state (B/run) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fuzzy | M1 | 95.62% | 2.221 | 3.0 | 99,925 | 1,144 | 1,879 |
| Fuzzy | M2 | 88.93% | 2.207 | 3.0 | 101,128 | 1,259 | 1,990 |
| Fuzzy | M3 | 92.42% | 2.272 | 3.0 | 124,075 | 1,526 | 2,572 |
| Fuzzy | M4 | 95.79% | 2.313 | 3.0 | 137,002 | 1,644 | 2,611 |
| Fuzzy | M5 | 95.29% | 2.470 | 4.0 | 148,726 | 1,697 | 2,844 |
| ETX | M1 | 91.09% | 2.633 | 5.333 | 97,918 | 1,245 | 1,902 |
| **ETX** | **M2** | **98.12%** | **2.332** | **4.333** | **104,003** | **1,195** | **1,979** |
| ETX | M3 | 87.40% | 2.423 | 5.0 | 122,038 | 1,599 | 2,504 |
| ETX | M4 | 93.23% | 2.389 | 4.333 | 137,440 | 1,663 | 2,549 |
| ETX | M5 | 97.75% | 2.344 | 4.667 | 149,146 | 1,714 | 2,855 |
| Geo | M1 | 97.76% | 2.378 | 4.333 | 100,106 | 1,146 | 1,862 |
| Geo | M2 | 94.21% | 2.374 | 4.333 | 102,424 | 1,259 | 1,962 |
| Geo | M3 | 97.40% | 2.370 | 4.0 | 126,034 | 1,443 | 2,564 |
| **Geo** | **M4** | **98.12%** | **2.248** | **4.0** | **137,939** | **1,586** | **2,560** |
| Geo | M5 | 97.83% | 2.317 | 4.0 | 150,198 | 1,669 | 2,805 |

The results are not monotonic as metrics are added: more measurements did not consistently improve delivery. The experiment therefore supports starting with the smallest useful local summary and measuring each extra field's incremental benefit. ETX+M2 and Geo+M4 had equal pooled PDR; ETX+M2 sent about 24.6% fewer control payload bytes and kept about 22.7% less neighbor state than Geo+M4. Geo+M4 had 0.084 ms lower mean delay. With only three repeats, the delay difference should not be treated as statistically established.

## Technology and data recommendation for the SRS

- **Prototype implementation:** Node.js 24 on Linux, UDP sockets, Docker Desktop Linux containers and Docker Compose. These were selected for fast iteration, inspectable protocol messages, low setup cost and five reproducible isolated node processes.
- **Initial algorithm/data:** ETX-style direct-link PRR and RTT plus the node's own send-queue backlog (M2); keep a bounded neighbor table containing only latest/short-window aggregate values, freshness timestamp and next-hop score. Do not retain peer packet payloads or full histories.
- **Evaluation:** preserve JSON Lines raw records, summarize with Node.js into CSV, and report end-to-end ACK PDR, delay, control bytes per delivered packet, state bytes and forwarding success. Keep the fuzzy M1 implementation as the lower-delay comparison baseline.
- **Next validation:** use ns-3 or physical Wi-Fi nodes before making claims about radio contention, mobility or attack detection. The current study does not test an adversarial Blackhole/Greyhole node or the full security architecture.

Node.js/Docker is a prototype choice, not a claim that it is the fastest production stack. If the SRS requires constrained embedded deployment, port the selected packet format and routing policy to C/C++ after behavior is stable, then compare CPU, memory and latency on target hardware.

## Method and limits

Each container ran an independent node process and Linux network stack, exchanging actual UDP datagrams through a Docker bridge. The application restricted valid peers to a configured five-node logical graph. Offered traffic, topology and run duration were held constant; repeated runs mainly expose startup/timing variation, not independent radio fading. Inputs include measured process CPU usage, cgroup memory, real socket byte counts, timestamps, beacon/ack PRR and sequence gaps. Coordinates and logical neighbor reachability are configured test topology, not measurements from physical radios.

This is live network-stack emulation, not wireless PHY/MAC simulation. It does not model RF interference, SINR, channel contention, 802.11 retransmissions, realistic mobility, passive watchdog overhearing, or hostile packet dropping. It validates the packet exchange and bounded-state prototype path through route discovery / candidate next-hop selection, but does not validate the full security layer or MARL.

## Reproducibility and artifacts

- Runner: `testbed/run-matrix.ps1` (default: 45 runs, 20 seconds each).
- Per-node raw JSONL and console logs: `data/`.
- Per-run table: `data/summary.csv`.
- Architecture/metric aggregate: `data/architecture_summary.csv`.
- Test instructions and metric caveats: `testbed/README.md`.

The earlier `results/step4_benchmark.json` is marked invalid for empirical comparison because it came from a synthetic graph model; it is not used in the results above.
