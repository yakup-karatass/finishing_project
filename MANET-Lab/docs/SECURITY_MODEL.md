# Forwarding security — stages 9.4–9.5

This isolated ns-3 model implements forwarding blackhole and grayhole, not
fraudulent route advertisements. Supported Python routing modes are `custom`,
`random_routing` and `etx_routing`. Native AODV/OLSR attack combinations and
flooding/wormhole/sybil are rejected explicitly.

## Configuration and time

`AttackConfig` contains `malicious_node_ids`, `start_time_s`, `end_time_s`,
`packet_drop_probability` and optional `random_seed`. Roles and attacker IDs
must agree, attackers must be enabled, and application endpoints must be
honest. Python and C++ validate configuration independently. Non-finite attack
values are rejected. A null end resolves to simulation end.

The active interval is **[start, end)**, evaluated at transit reception using
simulation time. Before/after the interval, routing operates normally. There
are no security timer threads/events. Blackhole always drops with probability 1.

## Eligibility

`RouteInput` handles local/broadcast delivery and checks forwarding first. Its
filter then examines tagged custom-application UDP transit packets at active
attackers, before next-hop lookup. HELLO, untagged control packets, local
delivery, multicast and local source generation are not attack candidates.
Deliberate drops are consumed silently without fabricating ICMP route errors.

Attack scenarios require UDP payloads <=1400 bytes, avoiding IP fragmentation
in the fixed Wi-Fi configuration. Fragment-level attack semantics are pending.

`eligible_packets` counts reception/decision events at active attackers, not
offered load. `passed_packets` means the filter permitted routing to continue;
it does not prove forwarding. Loops may cause repeated eligibility for the same
datagram. With multiple attackers, an upstream drop cannot enter a downstream
attacker's denominator.

## Randomness

Each attacker owns `std::mt19937_64`, seeded with standard `seed_seq`
`{effective_seed, node_id, 0x53454355}`. `random_seed` overrides the simulation
seed for security only. The top 53 RNG bits map explicitly to [0,1).
Probability 0 never drops and probability 1 always drops. These streams do not
consume ns-3 channel, discovery or mobility RNG streams. Tests cover replay,
different seeds and independence between nodes.

## Telemetry boundary

`snapshot.security` contains aggregate/per-node counters, active state,
effective parameters and `observed_drop_ratio = dropped / eligible` (null with
no eligible samples). `get_security_statistics()` returns validated
`SecurityStatistics`. These are operator/evaluation truth, not actor features
or trust evidence. The observation builder is unchanged and tested against
ground-truth injection.

Custom application outcomes are separately reconciled by packet identity;
do not add attack counters to FlowMonitor losses. See
[metric definitions](METRIC_DEFINITIONS.md). Trust, watchdog, link stability,
controlled stress and GUI configuration remain future packages. MAC ACK
establishes reception only, not forwarding.
