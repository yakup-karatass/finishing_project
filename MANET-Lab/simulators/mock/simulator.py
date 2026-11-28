import random
from dataclasses import dataclass

from core.interfaces.simulator import BaseSimulator
from core.models.observation import (
    NodeObservation,
    NeighborObservation
)
from core.models.action import RoutingDecision
from core.models.metrics import SimulationMetrics
from core.models.attack import AttackType
from core.models.mobility import MobilityType
from core.models.traffic import (
    TransportProtocol,
    TrafficPattern
)

from simulators.mock.topology import TopologyEngine


@dataclass
class Packet:
    node_id: int
    destination_id: int
    size_bytes: int
    created_at: float
    hops: int = 0


class MockSimulator(BaseSimulator):

    def __init__(self, communication_range_m=250.0):

        self.communication_range_m = communication_range_m
        self._time = 0.0
        self._running = False

    @property
    def simulator_id(self):
        return "mock"

    @property
    def name(self):
        return "Mock Simulator"

    @property
    def current_time_s(self):
        return self._time

    def configure(self, scenario):
        if scenario.network.tx_power_control_enabled or scenario.network.energy_initial_j is not None:
            raise NotImplementedError("PHY power control and radio energy require ns-3")

        if scenario.mobility.model != MobilityType.STATIC:
            raise NotImplementedError(
                "Mock supports static nodes only"
            )

        if scenario.attack.attack_type not in {
            AttackType.NONE,
            AttackType.BLACKHOLE,
            AttackType.GRAYHOLE
        }:
            raise NotImplementedError("Unsupported attack")

        for flow in scenario.traffic.flows:
            if flow.background_load:
                raise NotImplementedError("Simulated background load requires ns-3")
            if (
                flow.protocol != TransportProtocol.UDP
                or flow.pattern != TrafficPattern.CBR
            ):
                raise NotImplementedError(
                    "Mock supports UDP/CBR only"
                )

        self.scenario = scenario

        self.topology = TopologyEngine(
            scenario.nodes,
            self.communication_range_m
        )

        self.rng = random.Random(
            scenario.simulation.seed
        )

        self._time = 0.0
        self._running = False

        self.routes = {}
        self.packets = []
        self.transmissions = []

        self.sent = 0
        self.received = 0
        self.dropped = 0
        self.received_bytes = 0
        self.total_delay_ms = 0.0
        self.total_hops = 0

        self.next_packet_times = {
            flow.flow_id: flow.start_time_s
            for flow in scenario.traffic.flows
        }

        self.destinations = sorted({
            flow.destination_id
            for flow in scenario.traffic.flows
        })

    def start(self):
        self._running = True

    def stop(self):
        self._running = False

    def is_finished(self):

        return (
            not self._running
            or self._time >=
            self.scenario.simulation.duration_s - 1e-9
        )

    def get_observations(self):

        observations = []

        for node_id in sorted(self.topology.nodes):

            neighbors = []

            for neighbor_id in self.topology.get_neighbors(
                node_id
            ):

                prr = self.topology.get_prr(
                    node_id, neighbor_id
                )

                neighbors.append(
                    NeighborObservation(
                        node_id=neighbor_id,
                        prr=prr,
                        etx=1.0 / prr,
                        distance_m=self.topology.get_distance(
                            node_id, neighbor_id
                        ),
                        last_seen_s=self._time
                    )
                )

            for destination_id in self.destinations:

                if node_id == destination_id:
                    continue

                previous = self.routes.get(
                    (node_id, destination_id)
                )

                observations.append(
                    NodeObservation(
                        simulation_time_s=self._time,
                        node_id=node_id,
                        destination_id=destination_id,
                        queue_length=sum(
                            p.node_id == node_id
                            for p in self.packets
                        ),
                        previous_next_hop=(
                            previous.next_hop_id
                            if previous else None
                        ),
                        neighbors=neighbors
                    )
                )

        return observations

    def apply_actions(self, actions):

        routes = {}

        for action in actions:

            if action.resources is not None:
                raise NotImplementedError(
                    "Resource actions not supported"
                )

            route = action.routing

            if route.decision not in {
                RoutingDecision.FORWARD,
                RoutingDecision.HOLD
            }:
                raise NotImplementedError(
                    "Unsupported routing decision"
                )

            routes[
                (route.node_id, route.destination_id)
            ] = route

        self.routes = routes

    def generate_packets(self, end_time):

        for flow in self.scenario.traffic.flows:

            stop_time = min(
                end_time,
                flow.end_time_s
                if flow.end_time_s is not None
                else self.scenario.simulation.duration_s
            )

            interval = (
                flow.packet_size_bytes * 8
                / (flow.data_rate_kbps * 1000)
            )

            next_time = self.next_packet_times[
                flow.flow_id
            ]

            while next_time < stop_time:

                self.packets.append(
                    Packet(
                        node_id=flow.source_id,
                        destination_id=flow.destination_id,
                        size_bytes=flow.packet_size_bytes,
                        created_at=next_time
                    )
                )

                self.sent += 1
                next_time += interval

            self.next_packet_times[
                flow.flow_id
            ] = next_time

    def attack_drops_packet(self, packet):

        attack = self.scenario.attack

        if packet.node_id not in attack.malicious_node_ids:
            return False

        if self._time < attack.start_time_s:
            return False

        if (
            attack.end_time_s is not None
            and self._time >= attack.end_time_s
        ):
            return False

        if attack.attack_type == AttackType.BLACKHOLE:
            return True

        if attack.attack_type == AttackType.GRAYHOLE:
            return (
                self.rng.random()
                < attack.packet_drop_probability
            )

        return False

    def advance(self, delta_time_s):

        if not self._running:
            raise RuntimeError("Simulator is stopped")

        if delta_time_s <= 0:
            raise ValueError("Invalid time step")

        end_time = min(
            self._time + delta_time_s,
            self.scenario.simulation.duration_s
        )

        remaining_packets = []
        self.transmissions = []

        for packet in self.packets:

            if packet.hops >= 16:
                self.dropped += 1
                continue

            route = self.routes.get(
                (packet.node_id, packet.destination_id)
            )

            if (
                route is None
                or route.decision == RoutingDecision.HOLD
            ):
                remaining_packets.append(packet)
                continue

            if self.attack_drops_packet(packet):
                self.dropped += 1
                continue

            next_hop = route.next_hop_id

            if next_hop not in self.topology.get_neighbors(
                packet.node_id
            ):
                self.dropped += 1
                continue

            prr = self.topology.get_prr(
                packet.node_id, next_hop
            )

            success = self.rng.random() < prr

            self.transmissions.append({
                "source": packet.node_id,
                "target": next_hop,
                "success": success
            })

            if not success:
                self.dropped += 1
                continue

            packet.node_id = next_hop
            packet.hops += 1

            if packet.node_id == packet.destination_id:

                self.received += 1
                self.received_bytes += packet.size_bytes

                self.total_delay_ms += (
                    end_time - packet.created_at
                ) * 1000

                self.total_hops += packet.hops

            elif packet.hops >= 16:

                self.dropped += 1

            else:

                remaining_packets.append(packet)

        self.packets = remaining_packets

        self.generate_packets(end_time)

        self._time = end_time

    def get_metrics(self):

        return SimulationMetrics(
            simulation_time_s=self._time,
            packets_sent=self.sent,
            packets_received=self.received,
            packets_dropped=self.dropped,
            received_payload_bytes=self.received_bytes,
            average_delay_ms=(
                self.total_delay_ms / self.received
                if self.received else None
            ),
            average_hop_count=(
                self.total_hops / self.received
                if self.received else None
            )
        )

    def get_snapshot(self):

        return {
            "simulation_time_s": self._time,

            "nodes": [
                {
                    "node_id": node.node_id,
                    "x": node.position.x,
                    "y": node.position.y,
                    "role": node.role.value,
                    "queue_length": sum(
                        p.node_id == node.node_id
                        for p in self.packets
                    )
                }
                for node in self.topology.nodes.values()
            ],

            "links": self.topology.get_links(),

            "transmissions": list(self.transmissions),

            "packets_pending": len(self.packets)
        }
