# Local forwarding trust

For each acknowledged custom UDP data packet, the observer tracks the next
hop if that node is a relay. In the 802.11g model, a successfully decoded
unicast frame at the observer's own PHY can show that the relay transmitted
the same datagram to another node. The simulator tag correlates the frames
and identifies the final destination so the final receiver is never scored
as a relay. The tag adds no payload bytes. A frame sent back to the observer
does not count as positive evidence. Repeated observations of the same
datagram on the same directed link count once per window.

MAC ACK opens a 0.5 s observation interval. A decoded matching onward
transmission is positive evidence. A timeout is an unobserved transmission
and can result from collisions, mobility, queue delay or routing failure.
The engine retains a rolling five-second window capped at 4096 records per
directed link. Pending observations do not affect the estimate.

The estimator starts with Beta(1,1). It discounts completed evidence
using a two-second freshness half-life based on the latest completed
sample's send time. An unobserved sample receives a quarter of the
weight of a decoded forwarding, and only when fresh local incoming HELLO
PRR is at least 0.9. Otherwise its weight is zero. These thresholds are
initial model parameters. HELLO PRR is an approximate reception proxy.

The score is `(1 + weighted_overheard) / (2 + weighted_evidence)` once
there are at least three effective samples. Below that threshold the score
is unknown. Confidence is `weighted_evidence / (weighted_evidence + 8)`,
a coverage score rather than a calibrated probability. Old evidence expires
and new positive evidence can restore the score.

Actor features are local score, confidence, completed observation count and
age. Security roles, global coordinates, attack counters and packet identities
are excluded from these features. A decoded forwarding demonstrates a relay
transmission without establishing the recipient's successful reception.

The validation script compares honest forwarding, blackhole and grayhole in a
stable chain and checks recovery. Evidence from weak or stale links is covered
in Python tests. Quantifying false positives under collisions, congestion and
mobility requires a separate multi-seed benchmark. Native AODV/OLSR and Mock
currently provide no forwarding evidence to this estimator.
