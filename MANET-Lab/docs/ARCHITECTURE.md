# Architecture

`ScenarioConfig` describes nodes, traffic, channel, mobility, attacks and the
simulation. `SimulatorFactory` constructs Mock or ns-3 adapters;
`AlgorithmFactory` constructs native, Random or Greedy ETX algorithms. GUI
options remain `(display_name, algorithm_id)` tuples.

`ExperimentController` applies custom actions before advancing time and calls
`on_step` with the **BaseSimulator instance**. `SimulationWorker` runs this loop
off the GUI thread. Native AODV/OLSR bypass Python routing actions. The
controller still supports evaluation only.

`NS3Simulator` exchanges newline-delimited JSON with `manet-ipc.cc` over local
TCP. `ManetNetwork` owns mobility, telemetry, discovery, traffic and routing.
`ManetRoutingProtocol` implements destination-based forwarding without static
fallback. Its optional transit filter lets `ManetSecurity` consume eligible
packets after local delivery/broadcast handling.

`ManetApplicationTag` and `ManetPacketAccounting` are simulation-only evaluation
infrastructure. Tags do not consume UDP payload bytes. PacketSink reception,
socket rejection, deliberate security drops and IPv4 Drop traces update one
record per datagram. Unconfirmed MAC/PHY outcomes remain pending.

Actors receive only the existing explicitly built local observation models.
Security truth lives in `snapshot.security`. Operator snapshots still contain
global positions/roles for visualization and must not be used as actor inputs.
