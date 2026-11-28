# NS-3 resource control

The team can attach a `ResourceAction(node_id=..., tx_power_dbm=...)` to
a routing action. Set `network.tx_power_control_enabled` to true in the
scenario and set the lower and upper bounds in `min_tx_power_dbm` and
`max_tx_power_dbm`. The opt-in mode initializes the PHY from each enabled
node's `tx_power_dbm`. The simulator applies control to custom algorithms.
Native protocols can use the same per-node starting power for a fixed-power
baseline.

The adapter validates the whole action batch before applying new routes and
radio settings. Commands covering multiple destinations may repeat a node
with the same power. Conflicting choices are rejected. The ACK reports the
new PHY setting without advancing the clock. The next local observation
contains the radio's own TX power. Passing the same setting in subsequent
actions is optional.

Set `network.energy_initial_j` to at least 0.1 J to install a BasicEnergySource
and WifiRadioEnergyModel for each node. The 3 V model includes radio state
current and a linear transmit-current model that uses actual transmit power.
These settings are a simulation model and have not been calibrated for
physical devices. The ns-3 energy helper's default depletion callback switches
the radio off at its low-charge threshold. If the Wi-Fi energy model enters
OFF first because it predicts insufficient energy, the resource layer also
switches the PHY off. The remaining energy can therefore be slightly above
the battery threshold. Local observations expose remaining joules and benchmark output
includes summed radio energy and energy per delivered payload bit. With
`--shared-app`, delivered bytes count unique application payloads.

These controls are optional and leave previous scenarios on their global
PHY power and energy-disabled settings. Sustained TX power changes alter the
signal level within the configured geometric range. They do not override the
range limit. Airtime reservation, queue priority, per-state energy summaries
and network lifetime metrics are separate capabilities. Mock reports that
it cannot simulate radio power or energy.

Rebuild `manet-ipc` before enabling the options. The adapter checks READY
capabilities so an older binary cannot silently accept power experiments.
Run `python run_ns3_resource_check.py` for the controlled PHY, RSSI and
energy check. No team policy or reward algorithm is needed for the check.

The fixed-power energy baseline is defined in
`scenarios/benchmark_energy_campaign.json`. It compares the same chain
at 12 dBm and 20 dBm with identical radios, 100 J per node, 80 m range,
shared UDP accounting and five paired seeds. Energy is reported per algorithm
and seed. Pairs that delivered no packets retain an unknown energy per bit.

```bash
python run_benchmark_campaign.py scenarios/benchmark_energy_campaign.json --output results/power_reference
python analyze_energy_campaign.py results/power_reference
```

`power_comparison.csv` pairs the two power levels by algorithm and seed. It
compares PDR, delay, goodput, total consumption and energy per delivered bit.

## MAC queue telemetry

For the non-QoS ad hoc MAC, the inspector shows current entries and capacity
in packets and the peak occupancy observed at enqueue. Benchmark rows report
the largest node peak and the cross-node sums of Wi-Fi MAC failed-enqueue
and expiry reports. These metrics include data and control frames in the
observed queue and remain separate from IP/application delivery accounting.
Some scheduler rejection paths do not emit a Wi-Fi MAC drop report, so these
counts describe the trace coverage. No priority or airtime control is applied.
The local actor can normalize its occupancy with the reported capacity.
Neighbor queue measurements keep their configured normalization scale.

Rebuild `manet-ipc`, then run `python run_ns3_queue_check.py` for a live check
with a two-packet queue and controlled CBR load.
