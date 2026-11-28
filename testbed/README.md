# Live Virtual Node Testbed

This testbed runs five isolated Linux containers with real UDP sockets and the Linux network stack. It sends actual beacon, route-discovery, data and acknowledgement datagrams over a Docker bridge. The configured graph limits which node agents exchange or forward messages. It is a virtual-node application-level emulation, not an IEEE 802.11 radio or ns-3 PHY/MAC simulation.

## Prerequisites

- Docker Desktop for Windows with its Linux engine running.
- Network access on the first run to pull the `node:24-alpine` image.
- PowerShell 5.1 or later.

## Run the comparison

To run the architecture-aligned fuzzy comparison from the repository root:

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\testbed\run-fuzzy-matrix.ps1
```

The matrix compares three architectures that all use both security and network Mamdani fuzzy inference, using M2–M5 metric bundles and three 20-second repetitions per cell (36 runs). For a short smoke run, specify `-RunSeconds 5 -Repeats 1 -MetricSets M2`.

Raw per-node JSONL and console logs are written to `data/`; no logs are removed by the runner. Each run uses a unique ID. The runner removes only the containers and bridge network it created for that run.

After the matrix finishes, summarize the raw records with:

```powershell
node .\testbed\summarize.js
```

This writes `data/summary.csv`, with one row per completed run. Preserve raw JSONL with the CSV so the reported values can be audited.

The earlier non-fuzzy baseline comparison is kept in `data/full_matrix_runs.csv` and `data/architecture_summary.csv`. The fuzzy-enabled matrix writes `data/fuzzy_matrix_runs.csv` (one row per run) and `data/fuzzy_architecture_summary.csv` (one row per architecture/metric combination) after running `node .\testbed\summarize-fuzzy.js`. The architecture report is `reports/turkce_karar_raporu.md`.

## Measured fields

- Control and data application bytes and datagram counts, counted from actual UDP sends and receives.
- Per-node application PDR from end-to-end acknowledgements, delivery count, hop count and measured delay.
- Direct-neighbor PRR from actual hello/ack exchanges; RTT from timestamps in those exchanges.
- Node process CPU time and container cgroup memory use.
- Forwarding send backlog as an application queue proxy.
- Per-neighbor record count and serialized state bytes.

Container coordinates and the logical neighbor graph are configured experimental topology. They are not measured data. A Docker bridge does not reproduce wireless interference, SINR, channel-busy ratio, radio PHY rate, mobility, or passive 802.11 watchdog overhearing. Results must be described as live network-stack emulation. Use ns-3 or physical Wi-Fi nodes for radio-level conclusions.

The three new policies are `fuzzy_main`, `fuzzy_compact`, and `fuzzy_geo`; all invoke the same Mamdani security-risk and network-suitability inference module. The module uses fuzzy membership functions, a min-max rule base, and centroid defuzzification. The variants differ in neighbor-state representation and progress calculation. M2–M5 vary advertised/retained local metrics. The Docker bridge cannot measure wireless CBR, SINR, PHY rate, passive overhearing, or physical mobility; these are not fabricated. Trust is based on observed ACK success/failure, and report consistency compares a neighbor's claimed link estimate with local beacon sequence-gap observations. A benign Docker run does not validate attack detection; use ns-3 or physical Wi-Fi with controlled adversarial traffic for that claim.
## Language comparison

Run the same five-node Mamdani fuzzy M2 flow with Node.js 24, Python 3.12, and C++20: `powershell.exe -ExecutionPolicy Bypass -File .\testbed\run-language-matrix.ps1 -Language all -RunSeconds 20 -Repeats 3`. Summarize with `npm run summarize:language`. Results are written to `data/language_matrix_runs.csv` and `data/language_summary.csv`; detailed Turkish interpretation and SRS decision: `reports/dil_teknoloji_karsilastirma_raporu.md`. JSONL is used for logs; the test nodes exchange the same compact ASCII test messages over UDP.

## MAPPO + Fuzzy end-to-end prototype

Train the three parameter-shared linear MAPPO actors with `npm run train:mappo` (default: 1,024 PPO updates per architecture), evaluate each against a Fuzzy-only policy with `npm run evaluate:mappo`, then run nine five-node Docker UDP actor tests using `npm run test:mappo:live -- -Architecture all -RunSeconds 20 -Repeats 3`. Aggregate the latest Fuzzy-only and MAPPO live runs with `npm run summarize:mappo:live`. The reward includes a configurable urgency-dependent resource cost; it is a simulator reward, not measured radio energy. Longer training selected all three resource levels, but performance varied by architecture and the compact variant regressed in live PDR. Full methodology, results, and limitations: `reports/mappo_fuzzy_tam_sistem_raporu.md`.

## Controlled attack matrix

Run `npm run test:attacks -- -Architecture all -Policy all -Attack all -RunSeconds 20 -Repeats 3` to compare the three Mamdani variants with Fuzzy-only and trained MAPPO policies across benign, Blackhole, Greyhole, Sinkhole, Wormhole, Flooding, and DDoS conditions. Blackhole sends a fabricated attractive route reply and then drops every forwarded data packet; Greyhole drops a deterministic 50% of forwarded packets; Sinkhole advertises a false best queue/link/position summary while forwarding; Wormhole creates a configured tunnel edge between nodes 2 and 5; Flooding injects bounded RREQ and data traffic at one attacker; DDoS repeats the same controlled flood at nodes 2, 3, and 4. The attack node defaults to node 2. Each flooding source uses 10 RREQ/s plus 10 data packets/s by default; the Grayhole fraction and flood rate are configurable in `run-attack-matrix.ps1`.

Aggregate completed runs with `npm run summarize:attacks`; create/update the advisor and full-system reports with `npm run report:attacks`. Results are written to `results/attack_matrix_runs.csv`, `results/attack_matrix_summary.csv`, and JSON. PDR and latency are for legitimate source traffic; attack detection is evaluated from per-candidate security risk at a predeclared threshold of 0.60, with precision, recall, F1, and false-positive rate. Attack success is separately defined by behavior (dropped share, malicious route attraction, wormhole tunnel use, or injected flood volume). This is controlled Docker UDP application-level emulation: it does not validate 802.11 watchdog overhearing, radio interference, GPS spoofing, or cryptographic defenses. Wormhole is an overlay shortcut abstraction, not a physical radio tunnel; DDoS is a bounded three-node application flood and does not saturate a physical wireless channel.
