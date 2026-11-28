# Link stability

Each directed neighbor observation can provide a score, coverage confidence
and measurement age. The estimator reads only the observer's current discovery
entry and successfully received PHY samples from that neighbor. The output is
a heuristic for relative link persistence.

At least three received HELLOs, a valid incoming PRR and fresh discovery
timestamps are required. The base score is 75% incoming HELLO PRR and 25%
observed lifetime, saturated at four seconds. Lifetime runs from the first to
the latest HELLO in the current discovery episode. If these measurements are
unavailable, all three fields are unknown (null).

Recent PHY data can contribute up to 20% of the score. SINR EWMA is normalized
from 4 to 20 dB. An instantaneous SINR dip below its EWMA reduces that
contribution's score. The latest PHY reception must follow discovery of the
current episode and the link must have at least three PHY samples overall.
The underlying EWMA and total PHY count can still include earlier episodes.

Confidence combines HELLO count (saturated at eight), freshness and whether
PHY corroboration is available. The age is the age of the oldest latest
measurement used. HELLO and PHY evidence at or beyond 3.5 seconds is excluded.
Confidence measures evidence coverage. The weights and thresholds need
calibration before the score can be interpreted as a survival probability.

No global positions, distances, attack labels or attack counters contribute.
This package uses existing ns-3 telemetry and does not change IPC. Older
snapshots missing episode or sample metadata and Mock yield null fields.
