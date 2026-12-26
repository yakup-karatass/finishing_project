import math
from os import environ
import subprocess

from pathlib import Path

from core.interfaces.simulator import BaseSimulator
from core.models.metrics import SimulationMetrics
from core.models.security import ApplicationStatistics, SecurityStatistics
from core.services.algorithm_factory import AlgorithmFactory

from simulators.ns3.messages import (
    IPCMessage,
    MessageType,
    InitPayload,
    StepPayload,
    StatePayload,
    RoutingCommand,
    ActionPayload,
    ActionAckPayload
)

from simulators.ns3.socket_bridge import SocketBridge

from simulators.ns3.observation_builder import (
    NS3ObservationBuilder
)


class NS3Simulator(BaseSimulator):

    MAX_ADVERTISED_DESTINATIONS = 8

    NATIVE_ALGORITHMS = {
        "aodv",
        "olsr"
    }

    EXTERNAL_ALGORITHMS = {
        "custom",
        "random_routing",
        "etx_routing"
    }

    SUPPORTED_ALGORITHMS = (
        NATIVE_ALGORITHMS
        | EXTERNAL_ALGORITHMS
    )

    SUPPORTED_MOBILITY_MODELS = {
        "static",
        "random_waypoint",
        "random_walk",
        "gauss_markov"
    }

    def __init__(
        self,
        communication_range_m=250.0,
        ns3_path=None,
        discovery_enabled=True,
        trace_application_packets=False,
        shared_application_traffic=False,
        destination_progress=False
    ):

        self.communication_range_m = (
            communication_range_m
        )

        self.discovery_enabled = (
            discovery_enabled
        )
        self.trace_application_packets = trace_application_packets
        self.shared_application_traffic = shared_application_traffic
        self.destination_progress = destination_progress

        self.ns3_path = Path(

            ns3_path

            or

            environ.get("MANET_NS3_PATH")

            or

            Path.home() / "tools" / "ns-3.47"

        ).expanduser()

        self.executable = (

            self.ns3_path

            / "build"

            / "scratch"

            / "ns3.47-manet-ipc-default"
        )

        self.bridge = None
        self.process = None
        self.scenario = None
        self.state = None

        self.last_action_ack = None

        self._running = False

    @property
    def simulator_id(self):

        return "ns3"

    @property
    def name(self):

        return "ns-3 Network Simulator"

    @property
    def uses_native_routing(self):

        if self.scenario is None:
            return True

        return (

            self.scenario.simulation.algorithm_id

            in self.NATIVE_ALGORITHMS
        )

    @property
    def current_time_s(self):

        if self.state is None:
            return 0.0

        return self.state.simulation_time_s

    # =============================================
    # MOBILITY VALIDATION
    # =============================================

    @classmethod
    def validate_mobility(cls, scenario):

        mobility = scenario.mobility

        model = mobility.model.value

        if model not in cls.SUPPORTED_MOBILITY_MODELS:

            raise NotImplementedError(
                f"Unsupported mobility model: {model}"
            )

        values = [

            mobility.area_width_m,

            mobility.area_height_m,

            mobility.min_speed_mps,

            mobility.max_speed_mps,

            mobility.pause_time_s
        ]

        if not all(
            math.isfinite(value)
            for value in values
        ):

            raise ValueError(
                "Mobility values must be finite"
            )

        if (
            mobility.area_width_m <= 0
            or
            mobility.area_height_m <= 0
        ):

            raise ValueError(
                "Invalid mobility area"
            )

        if (
            mobility.min_speed_mps < 0
            or
            mobility.max_speed_mps
            < mobility.min_speed_mps
        ):

            raise ValueError(
                "Invalid mobility speed range"
            )

        if mobility.pause_time_s < 0:

            raise ValueError(
                "Invalid mobility pause time"
            )

        if model != "static":

            if mobility.min_speed_mps <= 0:

                raise ValueError(
                    "Dynamic mobility requires "
                    "positive minimum speed"
                )

        for node in scenario.nodes:

            if not node.enabled:
                continue

            position = node.position

            if not all(

                math.isfinite(value)

                for value in [

                    position.x,

                    position.y,

                    position.z
                ]
            ):

                raise ValueError(
                    "Node positions must be finite"
                )

            if not (

                0 <= position.x
                <= mobility.area_width_m

                and

                0 <= position.y
                <= mobility.area_height_m
            ):

                raise ValueError(
                    f"Node {node.node_id} "
                    "outside mobility area"
                )

            if (

                model != "static"

                and

                abs(position.z) > 1e-9
            ):

                raise ValueError(
                    "Dynamic mobility currently "
                    "requires 2D positions"
                )

    # =============================================
    # CONFIGURE SIMULATOR
    # =============================================

    def configure(self, scenario):

        if self._running:

            raise RuntimeError(
                "Simulation already running"
            )

        if scenario.simulation.simulator.value != "ns3":

            raise ValueError(
                "Expected ns3 simulator"
            )

        algorithm_id = (
            scenario.simulation.algorithm_id
        )

        external = (algorithm_id in self.EXTERNAL_ALGORITHMS or
                    AlgorithmFactory.is_registered_external(algorithm_id))
        if algorithm_id not in self.NATIVE_ALGORITHMS and not external:

            raise NotImplementedError(
                f"Unsupported ns-3 algorithm: {algorithm_id}"
            )

        if (

            external

            and

            not self.discovery_enabled
        ):

            raise ValueError(
                "External routing requires discovery"
            )

        if self.destination_progress and external:
            destinations = {flow.destination_id for flow in scenario.traffic.flows}
            if len(destinations) > self.MAX_ADVERTISED_DESTINATIONS:
                raise ValueError(
                    f"Destination progress supports at most {self.MAX_ADVERTISED_DESTINATIONS} destinations"
                )

        attack_type = scenario.attack.attack_type.value
        if attack_type not in {"none", "blackhole", "grayhole", "sinkhole", "onoff", "tamper", "flood", "jam", "mixed"}:
            raise NotImplementedError(f"Unsupported ns-3 attack: {attack_type}")
        if attack_type != "none":
            if algorithm_id in self.NATIVE_ALGORITHMS:
                raise NotImplementedError(
                    "Forwarding attacks require custom routing; "
                    "AODV/OLSR attack experiments are unsupported"
                )
            if any(flow.packet_size_bytes > 1400 for flow in scenario.traffic.flows):
                raise ValueError(
                    "Security experiments require payloads <= 1400 bytes "
                    "(IP fragmentation is not supported)"
                )

        self.validate_mobility(scenario)
        if scenario.network.tx_power_control_enabled:
            limits = scenario.network
            for node in scenario.nodes:
                if node.enabled and not (
                    limits.min_tx_power_dbm <= node.tx_power_dbm <= limits.max_tx_power_dbm
                ):
                    raise ValueError(f"Node {node.node_id}: initial TX power is outside configured limits")

        if not (

            0 < scenario.simulation.seed

            <= 2147483647
        ):

            raise ValueError(
                "Invalid ns-3 seed"
            )

        if (

            not math.isfinite(
                self.communication_range_m
            )

            or

            self.communication_range_m <= 0
        ):

            raise ValueError(
                "Invalid communication range"
            )

        if scenario.network.wifi_standard.value != "802.11g":

            raise NotImplementedError(
                "Only 802.11g supported"
            )

        if scenario.network.propagation_model.value != "log_distance":

            raise NotImplementedError(
                "Only Log Distance supported"
            )

        if scenario.network.fading_model.value != "none":

            raise NotImplementedError(
                "Fading is not supported yet"
            )

        if (

            scenario.network.frequency_ghz != 2.4

            or

            scenario.network.channel_width_mhz != 20
        ):

            raise NotImplementedError(
                "Only 2.4 GHz / 20 MHz supported"
            )

        for flow in scenario.traffic.flows:

            if (

                flow.protocol.value != "udp"

                or

                flow.pattern.value != "cbr"
            ):

                raise NotImplementedError(
                    "Only UDP / CBR supported"
                )

        self.scenario = scenario.model_copy(
            deep=True
        )

        self.state = None
        self.last_action_ack = None

    # =============================================
    # START SIMULATION
    # =============================================

    def start(self):

        if self.scenario is None:

            raise RuntimeError(
                "Configure simulator first"
            )

        if self.process is not None:

            raise RuntimeError(
                "Simulator already started"
            )

        if not self.executable.is_file():

            raise FileNotFoundError(
                self.executable
            )

        self.bridge = SocketBridge(
            timeout_s=30
        )

        try:

            port = self.bridge.start()

            self.process = subprocess.Popen(

                [

                    str(self.executable),

                    f"--port={port}"
                ],

                cwd=self.ns3_path
            )

            self.bridge.accept()

            data = self.scenario.model_dump(
                mode="json"
            )

            data["nodes"] = [

                node

                for node in data["nodes"]

                if node["enabled"]
            ]

            data["communication_range_m"] = (
                self.communication_range_m
            )

            data["discovery_enabled"] = (
                self.discovery_enabled
            )
            if self.trace_application_packets:
                data["trace_application_packets"] = True
            if self.destination_progress and not self.uses_native_routing:
                data["destination_progress"] = True
            if self.shared_application_traffic:
                data["shared_application_traffic"] = True

            # Python algorithm -> custom C++ protocol.

            if not self.uses_native_routing:

                data["simulation"]["algorithm_id"] = (
                    "custom"
                )

            payload = InitPayload(

                duration_s=(
                    self.scenario.simulation.duration_s
                ),

                scenario=data
            )

            response = self.bridge.request(

                IPCMessage(

                    type=MessageType.INIT,

                    payload=payload.model_dump(
                        mode="json"
                    )
                )
            )

            if response.type != MessageType.READY:

                raise RuntimeError(
                    "Expected READY message"
                )

            self.state = StatePayload.model_validate(
                response.payload
            )
            if self.destination_progress and not self.uses_native_routing:
                if not self.state.snapshot.get("destination_progress_enabled"):
                    raise RuntimeError("HELLO destination progress is unavailable. Rebuild manet-ipc.")
            if self.shared_application_traffic:
                stats = self.get_application_statistics()
                if not stats or stats.get("accounting_scope") != "shared_udp_application_datagrams":
                    raise RuntimeError("Shared UDP accounting is unavailable. Rebuild manet-ipc.")
            if self.scenario.network.tx_power_control_enabled and not self.state.snapshot.get("tx_power_control_enabled"):
                raise RuntimeError("PHY TX power control is unavailable. Rebuild manet-ipc.")
            if (self.scenario.network.energy_initial_j is not None
                    and not self.state.snapshot.get("radio_energy_enabled")):
                raise RuntimeError("Radio energy telemetry is unavailable. Rebuild manet-ipc.")
            if (any(flow.background_load for flow in self.scenario.traffic.flows)
                    and not self.state.snapshot.get("background_load_enabled")):
                raise RuntimeError("Background traffic accounting is unavailable. Rebuild manet-ipc.")

            self.last_action_ack = None

            self._running = True

        except Exception:

            self.stop()

            raise

    # =============================================
    # OBSERVATIONS
    # =============================================

    def get_local_observations(self):

        if (

            self.state is None

            or

            self.scenario is None

            or

            not self.discovery_enabled
        ):

            return []

        destinations = [

            flow.destination_id

            for flow in self.scenario.traffic.flows
        ]

        observations = NS3ObservationBuilder.build(

            snapshot=self.get_snapshot(),

            destination_ids=destinations
        )

        previous_routes = {}

        for table in self.get_routing_tables():

            node_id = table["node_id"]

            for route in table.get("routes", []):

                key = (

                    node_id,

                    route["destination_id"]
                )

                previous_routes[key] = (
                    route["next_hop_id"]
                )

        return [

            observation.model_copy(

                update={

                    "previous_next_hop":

                        previous_routes.get(

                            (

                                observation.node_id,

                                observation.destination_id
                            )
                        )
                }
            )

            for observation in observations
        ]

    def get_observations(self):

        if self.uses_native_routing:

            return []

        return self.get_local_observations()

    # =============================================
    # VALIDATE ROUTING COMMANDS
    # =============================================

    def _validate_commands(self, commands):

        observations = {

            (

                observation.node_id,

                observation.destination_id
            ):

            observation

            for observation in self.get_observations()
        }

        for command in commands:

            key = (

                command.node_id,

                command.destination_id
            )

            observation = observations.get(key)

            if observation is None:

                raise ValueError(
                    f"No observation for {key}"
                )

            if command.decision == "forward":

                neighbor_ids = {

                    neighbor.node_id

                    for neighbor in observation.neighbors
                }

                if command.next_hop_id not in neighbor_ids:

                    raise ValueError(
                        "Next hop is not an active neighbor"
                    )

    # =============================================
    # APPLY ACTIONS
    # =============================================

    def apply_actions(self, actions):

        if self.uses_native_routing:

            if actions:

                raise NotImplementedError(
                    "Native routing does not accept actions"
                )

            return

        if not self._running:

            raise RuntimeError(
                "Simulator is not running"
            )

        if self.is_finished():

            raise RuntimeError(
                "Simulation already finished"
            )

        if not actions:

            return

        commands = []
        powers = {}

        for action in actions:

            if action.resources is not None:

                resource = action.resources
                if resource.node_id != action.routing.node_id:
                    raise ValueError("Resource node must match routing node")
                if resource.airtime_weight is not None or resource.queue_priority is not None:
                    raise NotImplementedError("Only TX power resource actions are supported")
                if resource.tx_power_dbm is None:
                    raise ValueError("Resource action must specify TX power")
                limits = self.scenario.network
                if not limits.tx_power_control_enabled:
                    raise NotImplementedError("TX power control is disabled")
                power = resource.tx_power_dbm
                if not limits.min_tx_power_dbm <= power <= limits.max_tx_power_dbm:
                    raise ValueError("TX power is outside the configured limits")
                if powers.setdefault(resource.node_id, power) != power:
                    raise ValueError("Conflicting TX power actions for the same node")
            else:
                power = None

            routing = action.routing

            decision = routing.decision.value

            if decision not in {

                "forward",

                "drop"
            }:

                raise NotImplementedError(
                    f"Unsupported decision: {decision}"
                )

            commands.append(

                RoutingCommand(

                    node_id=routing.node_id,

                    destination_id=routing.destination_id,

                    decision=decision,

                    next_hop_id=routing.next_hop_id,
                    tx_power_dbm=power,
                )
            )

        payload = ActionPayload(
            actions=commands
        )

        self._validate_commands(
            payload.actions
        )

        response = self.bridge.request(

            IPCMessage(

                type=MessageType.ACTION,

                payload=payload.model_dump(
                    mode="json"
                )
            )
        )

        if response.type != MessageType.ACTION_ACK:

            raise RuntimeError(
                "Expected ACTION_ACK message"
            )

        ack = ActionAckPayload.model_validate(
            response.payload
        )

        if ack.applied_count != len(commands):

            raise RuntimeError(
                "Applied action count mismatch"
            )
        if ack.applied_tx_power != powers:
            raise RuntimeError("Applied TX power does not match the requested batch")

        if not math.isclose(

            ack.simulation_time_s,

            self.current_time_s,

            rel_tol=0,

            abs_tol=1e-9
        ):

            raise RuntimeError(
                "ACTION unexpectedly advanced time"
            )

        self.last_action_ack = ack
        for node in self.state.snapshot.get("nodes", []):
            if node["node_id"] in powers:
                node["tx_power_dbm"] = powers[node["node_id"]]

        self.state.snapshot["routing_tables"] = (
            ack.routing_tables
        )

        self.state.snapshot["applied_actions"] = (
            ack.total_applied_actions
        )

        self.state.snapshot["action_batches"] = (
            ack.action_batches
        )

    # =============================================
    # ROUTING AND APPLICATION STATISTICS
    # =============================================

    def get_routing_tables(self):

        if self.state is None:

            return []

        return self.state.snapshot.get(
            "routing_tables",
            []
        )

    def get_application_statistics(self):

        if self.state is None:

            return None

        data = self.state.snapshot.get("application_statistics")
        if data is None:
            return None
        # Older binaries retain their original three-field statistics.
        if "accounting_scope" not in data:
            return data
        return ApplicationStatistics.model_validate(data).model_dump()

    def get_security_statistics(self) -> SecurityStatistics | None:
        """Operator/evaluation ground truth; never part of actor observations."""
        if self.state is None:
            return None
        data = self.state.snapshot.get("security")
        return None if data is None else SecurityStatistics.model_validate(data)

    # =============================================
    # MOBILITY STATISTICS
    # =============================================

    def get_mobility_configuration(self):

        if self.state is None:

            return {}

        return self.state.snapshot.get(
            "mobility",
            {}
        )

    def get_topology_statistics(self):

        if self.state is None:

            return {

                "geometric_link_count": 0,

                "topology_changes": 0,

                "links_added": 0,

                "links_removed": 0,

                "expired_routes": 0
            }

        return self.state.snapshot.get(
            "topology_statistics",
            {}
        )

    def get_node_positions(self):

        return {

            node["node_id"]: (

                node["x"],

                node["y"],

                node.get("z", 0.0)
            )

            for node in self.get_snapshot().get(
                "nodes",
                []
            )
        }

    # =============================================
    # ADVANCE
    # =============================================

    def advance(self, delta_time_s):

        if not self._running:

            raise RuntimeError(
                "Simulator is not running"
            )

        if self.is_finished():

            return

        previous_time = self.current_time_s

        payload = StepPayload(
            delta_time_s=delta_time_s
        )

        response = self.bridge.request(

            IPCMessage(

                type=MessageType.STEP,

                payload=payload.model_dump(
                    mode="json"
                )
            )
        )

        if response.type != MessageType.STATE:

            raise RuntimeError(
                "Expected STATE message"
            )

        self.state = StatePayload.model_validate(
            response.payload
        )

        if self.current_time_s <= previous_time:

            raise RuntimeError(
                "Simulation time did not advance"
            )

    # =============================================
    # METRICS AND SNAPSHOT
    # =============================================

    def get_metrics(self):

        if self.state is None:

            return SimulationMetrics(
                simulation_time_s=0
            )

        return SimulationMetrics.model_validate(
            self.state.metrics
        )

    def get_snapshot(self):

        if self.state is None:

            return {

                "simulation_time_s": 0.0,

                "nodes": [],

                "links": [],

                "link_quality": [],

                "neighbor_tables": [],

                "routing_tables": [],

                "transmissions": [],

                "omitted_transmission_events": 0,

                "mobility": {},

                "topology_statistics": {}
            }

        return self.state.snapshot

    def is_finished(self):

        if not self._running:

            return True

        return (

            self.state is not None

            and

            self.state.finished
        )

    # =============================================
    # STOP
    # =============================================

    def stop(self):

        self._running = False

        try:

            if (

                self.bridge is not None

                and self.bridge.connection is not None

                and self.process is not None

                and self.process.poll() is None
            ):

                response = self.bridge.request(

                    IPCMessage(
                        type=MessageType.STOP
                    )
                )

                if response.type == MessageType.FINISHED:

                    self.state = StatePayload.model_validate(
                        response.payload
                    )

        except Exception:

            pass

        finally:

            if self.bridge is not None:

                self.bridge.close()

                self.bridge = None

            if self.process is not None:

                try:

                    self.process.wait(
                        timeout=3
                    )

                except subprocess.TimeoutExpired:

                    self.process.terminate()

                    try:

                        self.process.wait(
                            timeout=3
                        )

                    except subprocess.TimeoutExpired:

                        self.process.kill()

                        self.process.wait()

                self.process = None
