# Metric definitions

Custom UDP attempts receive unique simulation-only tags. PacketSink Rx records
delivery; failed sends record rejection; security interception and IPv4 Drop
traces record confirmed drops. Repeated callbacks cannot double count a
datagram. If a duplicate arrives after a recorded drop, delivery takes precedence.

```text
attempted = accepted + rejected
attempted = delivered + confirmed_dropped + pending
confirmed_dropped = rejected + security_dropped + ip_dropped
```

Accepted means the send was not rejected, not that it was delivered. Pending
includes in-flight packets and losses without confirmed terminal evidence,
including unresolved PHY/MAC losses. It is not forced to zero at STOP.

For custom routing, common `packets_sent`, `packets_received`, `packets_dropped`
and `packets_pending` come from this ledger. PDR is delivered / attempted,
unknown without attempts. Goodput is received payload bits / elapsed simulation
seconds, expressed in kbps.

Native AODV/OLSR retain existing FlowMonitor accounting and nullable
`packets_pending = null`. Their `application_statistics` is null. Native/custom
application accounting equivalence is **not** established by this package.

Security eligibility is per reception event: eligible = dropped + passed.
Realized drop probability is dropped / eligible, unknown without evidence.
Passed is not a forwarding acknowledgement. Across multiple attackers these
event counters and unique application outcomes have different scopes.

Delay/jitter/hop statistics retain existing FlowMonitor calculations. The hop
estimate is not a per-delivered-path reconstruction, particularly with loops
and losses. HELLO PRR/ETX remain approximate; native overhead is incomplete;
`events_processed` is a heartbeat count. No trust/detection/energy inference is
made from these fields.
