# Development status — 2026-11-26

Starting commit: `687f750` (`complete network telemetry engine`). Routing and
mobility already contained uncommitted user changes. They were preserved;
validation applies to the working tree, not to that commit alone.

Before changes: ns-3 builds, 110 Python tests, custom routing, all four
algorithms, stage-7 telemetry, all 16 mobility/algorithm combinations and
standalone routing/mobility tests passed. Route expiration was verified.

## Completed package: 9.4–9.5

- Forwarding-only blackhole/grayhole for custom ns-3 routing.
- Half-open scheduling, validation and independent reproducible RNG streams.
- HELLO/local-delivery protection; explicit native-attack rejection.
- Evaluation-only aggregate/per-attacker telemetry, excluded from actors.
- Unique custom packet accounting with confirmed drop reasons and pending.
- Python telemetry models/accessor, C++ tests and 12 integration runs.
- Existing controller callback, factories, IPC timing and GUI preserved.

Final Ubuntu validation: **165 Python tests passed in 1.17 s**; all four C++
targets built; standalone security tests and **12 security integration runs
passed**; full routing/mobility/telemetry regression passed. No skipped or
inconclusive checks were found. A Windows Python cross-check also passed 165
tests; Ubuntu is the authoritative environment.

Evidence in the task output bundle: `manet-security-20261126T105347Z.log` and
`manet-security-results-20261126T105347Z.json`.
See [results](EXPERIMENT_RESULTS.md) and [limitations](KNOWN_LIMITATIONS.md).

Stage 9.7 adds a [local forwarding trust prototype](FORWARDING_TRUST.md)
using MAC ACK and passive PHY observations, with a rolling evidence window
and a Beta estimator. Ubuntu build, 171 Python tests, live trust checks,
12 security scenarios and four routing algorithms passed. During the stable
chain test, trust was 0.9918 for the honest relay, 0.7047 for grayhole, and
0.0402 for blackhole. After the attack the blackhole relay's score recovered
to 0.9857. The mobility test now checks that actor trust is backed by evidence
from the same directed neighbor link. All 16 mobility/algorithm combinations
and the route expiration check passed on the rerun.

Trust evidence: `manet-trust-verification.log`,
`manet-trust-security-results.json` and `manet-trust-mobility.log`
in the task output bundle.
Stage 9.8 adds [Link Stability](LINK_STABILITY.md) to ns-3 neighbor observations
using existing HELLO and PHY measurements. Ubuntu validation passed all 183
Python tests, all 16 mobility/algorithm combinations, route expiration and the
live Trust Engine checks. Per-run counts ranged from 1,481 to 3,466 valid
stability observations, including repeated samples of the same links.
Evidence: `manet-link-stability.log` in the task output bundle.
Stage 9.9 adds [Mobility/Security GUI controls](MOBILITY_SECURITY_GUI.md),
operator attack indicators, route and neighbor inspection, and lost-link
markers. Ubuntu Qt validation passed all three offscreen checks covering
configuration with the real topology editor, telemetry, and live map rendering.
The complete Python suite passed all 186 tests. Evidence:
`manet-mobility-security-gui.log` in the task output bundle.
The priority is now [team algorithm integration and benchmarks](ALGORITHM_BENCHMARK.md).
The first CLI slice pairs baseline and plug-in evaluations by seed and exports
JSON/CSV with explicit packet-accounting scope. The Windows Python suite passed
187 tests, including a real six-run Mock matrix with the example plug-in.
The Qt module was skipped on Windows. After explicit widget teardown was
added to the GUI tests, Ubuntu pytest exited cleanly with all 190 tests
passing. The ns-3 smoke matrix completed all ten runs across AODV, OLSR,
Random, Greedy ETX and the example plug-in with seeds 42 and 43. In this
110 m range demo each run delivered all 585 packets. This validates the
integration path on a fully connected topology. The next benchmark should
exercise multihop routing under matched conditions.

Evidence: `manet-benchmark-20261126T114626Z.log` and the JSON/CSV pair in
`benchmark-ns3-20261126T114626Z/` in the task output bundle.

The initial static multihop pilot completed 40 ns-3 runs on the three-hop
chain and two-hop diamond with five paired seeds. Both scenario tests passed.
Each run offered 585 recorded packets. See [results](EXPERIMENT_RESULTS.md#static-multihop-benchmark)
for the comparison. No team policy implementation was required.

The benchmark now exports common IPv4 revisit and TTL-drop counters alongside
the number of tagged UDP datagrams. Moving chain and diamond scenarios are
configured with paired seeds. Ubuntu built the IPC target and passed 195
tests. The static TTL check matched the earlier value of 169. All 40 moving
ns-3 runs completed with 585 packets traced per run for both routing modes.
Results are in [experiment results](EXPERIMENT_RESULTS.md#moving-multihop-benchmark).

The next benchmark package adds a versioned 80-run campaign, paired
comparisons and optional shared UDP application accounting across native
and custom routing. Ubuntu built all targets and passed 201 tests. All 80
runs completed with 585 attempts (46,800 total), complete packet accounting
and 120 matched comparisons. Mean PDRs reproduced the earlier static and
moving pilots. Evidence: `shared-campaign-20261126T122902Z/` and
`manet-campaign-20261126T122902Z.log` in the task output bundle.
The plug-in interface also offers local action masks and
normalized observations with explicit missing-value flags. The team
retains ownership of Fuzzy–MAPPO decision logic.

Optional HELLO destination advertisements expose estimated hops and route
progress to external policies. Windows-side Python verification passed 209
tests, including expired, cyclic and wrong-sender HELLO advertisements,
destination capacity, and true TCP negotiation with a fixture peer. The
fixture checks feature capability and process cleanup. The Qt tests were
skipped. Ubuntu subsequently built the IPC executable and passed 212 tests.
Three-hop propagation, valid and padded action indices, packet delivery
without observed loops, episode reset/cleanup and all four baseline
integrations passed. Evidence: `manet-destination-20261126T143009Z.log`.

The policy-neutral episode wrapper accepts team-supplied actions and rewards
and exposes per-agent action spaces. [Resource control](RESOURCE_CONTROL.md)
adds opt-in node-level PHY TX power and aggregate ns-3 radio energy
instrumentation. Ubuntu built all targets and passed 220 tests. Its live
power check measured 20 to 12 dBm at the PHY, a matching RSSI change
from -72.26 to -80.26 dBm, and cumulative radio energy of 39.809 J.
The low-battery cutoff assertion failed and is still under investigation.
Evidence: `manet-resource-20261126T144012Z.log`.
The follow-up trace showed node N3 still reporting PHY-on while its
battery stayed fixed at 0.02697 J. The resource layer now synchronizes the
PHY when the ns-3 radio energy model enters OFF. The rebuilt Ubuntu target
passed 222 tests. All four energy models and PHYs were OFF by the 0.5 s
observation and stayed OFF through 2 s. Destination progress, episode
lifecycle and all four baseline routing integrations also passed.
Evidence: `manet-resource-20261126T144958Z.log`.
The fixed-power energy campaign verified all 40 ns-3 runs at 12 and 20 dBm.
All four baselines consumed less radio energy at 12 dBm on the static chain.
See [experiment results](EXPERIMENT_RESULTS.md#fixed-power-radio-energy-benchmark)
and `manet-energy-20261126T145248Z.log`.

The benchmark workspace can launch campaigns and team plug-ins asynchronously,
request cancellation, resume incomplete scenarios and open saved summaries.
The command line can generate reproducible connected starting topologies with
explicit density, mobility, traffic, and forwarding-stress inputs. Separate
ns-3 CBR background traffic has its own ledger and is excluded from foreground
PDR, goodput, route traces and trust evidence. Its channel use and radio energy
are included in the simulated network when energy tracking is enabled.
Windows Python passed 224 tests, including campaign cancel/resume, two concurrent
Mock scenarios, reproducible generation and foreground scenario parity. The Qt
module was skipped on Windows. The new GUI and live C++ checks require Ubuntu
verification; use the workbench verification script from the task bundle.

Ubuntu built all four ns-3 targets. All 228 tests passed, including all four
offscreen Qt tests. The baseline integrations and 40-run foreground/background
ledger campaign passed. The result was cross-checked from raw CSV, including
all 20 matched pairs. Evidence: `manet-workbench-20261126T155937Z.log`.

Stage 11.2 adds event-based peak MAC queue occupancy and counts the Wi-Fi MAC
reports for failed enqueue and expiry. The inspector and benchmark include
these values. The live saturation smoke and updated Qt checks are pending
in `manet_queue_verify.sh` in the task output bundle.
