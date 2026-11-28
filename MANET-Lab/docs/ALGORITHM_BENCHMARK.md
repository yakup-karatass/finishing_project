# Add an algorithm and run a benchmark

1. Place the team's Python implementation in an importable module, for
   example `algorithms/team_hybrid.py`. Keep the model and inference code
   behind a zero-argument `BaseAlgorithm` subclass with a distinct
   `algorithm_id` and a readable `name`.
2. Load configuration or a checkpoint in `initialize(config)`.
   The benchmark supplies `seed` and `simulator_id`. Use `reset()` for state
   specific to one run and `close()` for any opened resources.
3. Return one `AlgorithmAction` per supplied `NodeObservation`. Set the
   observer and destination IDs from that observation. Use the variable
   neighbor list to choose an observed next hop. With custom ns-3, return
   FORWARD for an observed neighbor or DROP to remove the route. The backend
   currently rejects HOLD, DISCOVER, and resource actions. Do not infer a
   fixed input size from this API; model encoding and masks can live in your
   wrapper. `algorithms/benchmark_example.py` demonstrates the contract.

Use plug-ins whose code you trust. Importing their module executes Python
code with the benchmark process's permissions. `--plugin` accepts only
explicitly named modules and classes and includes each plug-in in that run.

```bash
source .venv/bin/activate
python run_benchmark.py --demo --seeds 42 43 44 --range-m 110 \
  --plugin algorithms.benchmark_example:ExampleDirectAlgorithm
```

Use `--scenario path/to/scenario.json` for a saved scenario. The backend comes
from that scenario and can be overridden with `--simulator`. Specify
`--algorithms aodv olsr etx_routing` to select baselines. Pass
`--plugin algorithms.team_hybrid:TeamHybrid` to evaluate your implementation.
For checkpoint paths and model parameters, provide `--algorithm-configs`
pointing to a JSON object keyed by algorithm ID, such as
`{"team_hybrid":{"checkpoint":"models/team.pt"}}`.

The CLI runs one evaluation for each algorithm and seed with a fresh
simulator and policy instance. The scenario, offered traffic settings,
range limit and duration are shared. `benchmark.json` stores the scenario,
selected seeds, configuration, Git commit and dirty state when available,
per-run results and mean/sample standard deviation per algorithm.
`runs.csv` contains one row per run. Missing metrics remain empty or null.
Unsupported combinations are labeled with a reason. A runtime failure is
reported per run and produces a nonzero CLI exit status. Output is written
to a fresh directory under `results/` or to `--output`.

Treat this as an evaluation harness. ns-3 native and custom routing still
have different application packet accounting and traffic implementations.
Check `accounting_scope` and the packet counts when interpreting PDR or losses.
The reported mean delay uses the current simulator metric. Routing overhead
is incomplete, and means across a few seeds do not establish superiority.
For attack tests, choose custom algorithms for a matched comparison.
Training, dynamic TX power, parallel jobs and benchmark GUI are separate work.

## Shared UDP accounting and repeatable campaigns

After rebuilding `manet-ipc`, add `--shared-app` to use the same CBR UDP
sender, send schedule and packet identity ledger on native and custom ns-3.
PDR and loss use unique application datagrams, goodput counts unique
received payload bytes, and mean delay measures send attempt to sink
reception. Pending datagrams remain distinct from confirmed drops.
Routing behavior, route discovery and radio contention remain protocol
specific. Jitter and the hop estimate still use FlowMonitor.

```bash
./build_ns3.sh all
python run_benchmark_campaign.py scenarios/benchmark_campaign.json \
  --output results/shared_campaign
```

The manifest runs four layouts by four algorithms and five paired seeds.
Each layout keeps its own CSV/JSON. The top-level paired CSV and JSON
compare first-minus-second deltas on seeds with measurements for both
algorithms. The sign test excludes ties. Its p-values are unadjusted
and the five-seed pilot has modest power. Optional `--plugin` and
`--algorithm-configs` apply to each layout. Each layout executes in its
own Python process to isolate plug-in registration and state.

## Optional inputs for a team model

`core.models.routing_space.RoutingActionSpace.from_observation` exposes the
current ordered neighbors and a no-route action. For a fixed-width model
pass `max_neighbors`. Padding slots are masked and overflow is reported
explicitly. `core.models.observation_encoding.encode_observation` provides
normalized local features, neighbor rows aligned with action indices, and
separate presence flags so measured zero and missing data remain distinct.
The model can also consume the original typed observations directly.
Feature scales are defaults; use the same scales in training and evaluation.

Pass `--destination-progress` on ns-3 and rebuild the IPC binary to expose
destination estimates to external policies. An enabled destination advertises
itself in HELLO messages. Each relay advertises the shortest path learned
from fresh neighbors, preserving the origin timestamp. A node discards a path
that contains itself or repeats any node. Limits are eight destinations,
sixteen nodes per path, and twelve seconds from the origin timestamp. The actor
receives hop counts, measurement age, and signed progress (local estimate
minus the neighbor estimate). Unavailable estimates remain null. This is
local routing evidence. It is optional and current algorithms do not use it.
An episode using it can exhibit transient forwarding cycles during convergence.

`core.services.routing_environment.RoutingEnvironment` provides
`reset(seed=...)` and `step(actions)` for external policies. Agent keys are
`(node_id, destination_id)`. A step yields the next local observations,
optional rewards, metrics and the time-limit truncation flag. Supply a reward
callback to score a transition for every acting agent. The default omits
rewards. `training_snapshot()` is an explicit opt-in for centralized training
diagnostics, separate from the local actor input. Use the environment as a
context manager to release simulator resources.

## Static multihop baselines

Run both versioned scenarios with the same 80 m radio range and paired seeds.
The chain requires three hops and offers one route. The diamond requires two
hops and offers two alternatives. The source and destination are outside
direct range in both. The run uses static nodes, zero attacks, a 512-byte UDP
CBR flow at 100 kbps from 5 to 29 s, and a 30 s simulation.

```bash
for layout in chain diamond; do
  python run_benchmark.py --scenario "scenarios/benchmark_${layout}.json" \
    --algorithms aodv olsr random_routing etx_routing --range-m 80 \
    --seeds 42 43 44 45 46
done
```

Compare within each topology. The same offered traffic settings are supplied
to all algorithms, and the JSON records per-run realized packet counts.
Native traffic uses OnOff and FlowMonitor, and custom traffic uses a UDP
sender and application accounting. Compare those scopes with care.

## Moving multihop baselines

Use `scenarios/benchmark_mobile_chain.json` and
`scenarios/benchmark_mobile_diamond.json` with the same baseline command,
80 m range and seeds 42–46. Both start at the static scenario positions and
use Random Walk at 0.15–0.30 m/s. The endpoints cannot get within direct
range during the 30 s run even at the maximum speed. Movement is deliberately
mild and these cases do not characterize high-mobility route failures.

Rebuild `manet-ipc` to produce the new route diagnostics in CSV and JSON.
`route_trace_packets` is the number of unique UDP data datagrams tagged at
IPv4 SendOutgoing; it is the coverage denominator, since rejected custom
sends may never reach IPv4. A tagged datagram with more than one IPv4
reception at the same Wi-Fi node counts once in `route_loop_packets`.
This is an observed revisit indicator. A network-level duplicate can also
produce a revisit, and a datagram that returns only to its origin once may
end before a repeat reception is observed. `ttl_drop_packets` counts unique
tagged datagrams with an explicit IPv4 TTL drop. The two counts can overlap.
No actor reads the tracing metadata. Mock, older ns-3 binaries and workloads
with payloads above 1400 bytes report null for these diagnostics.

## Inspect a failed route

Rebuild the IPC executable, then run the chain diagnostic for the same five
seeds used in the pilot.

```bash
./build_ns3.sh manet-ipc
python run_etx_chain_trace.py --output results/etx_chain_trace
```

The diagnostic runs the existing Greedy ETX decisions and writes their local
ETX and PRR inputs to `decisions-SEED.jsonl`. The `packets-SEED.jsonl` stream
records installed routes, tagged MAC transmission outcomes, tagged attempts,
sink deliveries and IPv4 drop reasons. Packet identifiers are simulator
metadata and are only exported when application tracing is enabled.

An observed loop requires contiguous acknowledged hops for the same datagram
that return to a previously observed node. A Wi-Fi ACK establishes link
reception, while sink telemetry establishes application delivery. A datagram
can loop and still be delivered following a route change. Some loops can
remain unobserved if their MAC hops lack acknowledgements. The summary keeps
rejections, TTL expiration, pending datagrams and observed loops distinct.

## Campaign workspace

Open Benchmark in the desktop app and select a campaign manifest. Enter any
trusted team plug-in references and choose its optional algorithm configuration
JSON. The campaign runs in a separate process. Open Results → Campaigns to
compare per-seed means and sample standard deviations, export a PNG, or open the
raw JSON and CSV files. Settings controls results and ns-3 directories for new runs.

The CLI uses the same manifests. For example:

```bash
python run_benchmark_campaign.py scenarios/benchmark_campaign.json --output results/paired-baselines
python run_benchmark_campaign.py scenarios/benchmark_campaign.json --output results/paired-baselines --resume
```

Resume checks the resolved manifest, scenario file hashes and algorithm options
and retains completed scenarios. An interrupted or failed scenario runs from
its first seed, with its earlier output archived under `previous_attempts/`.
Each child report records its software provenance. To run several independent
scenarios concurrently, set Concurrent scenarios in Benchmark or pass
`--workers 2` to the CLI. Per-trial runtime in parallel runs reflects shared
host load.

## Generate matched workloads

```bash
python generate_benchmark_scenario.py scenarios/grid20.json --node-count 20 \
  --seed 42 --range-m 80 --mobility random_walk --max-speed 0.3 --flow-count 2
python run_benchmark.py --scenario scenarios/grid20.json --range-m 80 \
  --shared-app --seeds 42 43 44 45 46
```

The generator uses a separate topology seed. Vary `--spacing-fraction` to change
initial density, and pass the same `--range-m` to the benchmark runner. Choose
offered rates and flow counts independently. The supported traffic form is UDP
CBR. A forwarding attack scenario uses honest endpoints and samples attackers
from eligible intermediate nodes. Native baselines require attack-free scenarios.

For simulated resource contention, run `scenarios/benchmark_background_campaign.json`.
It pairs a clean chain with the same chain carrying an additional 800 kbps
UDP load during seconds 10–20. Background attempts, deliveries, drops and
pending packets appear in their own counters. Foreground PDR, goodput, loop
and TTL counters use the original flow. When energy tracking is enabled,
radio energy includes both workloads.
Rebuild the IPC binary and run `run_ns3_background_check.py` to verify the
accounting and coverage before using the load campaign for research.
