from simulators.ns3.config import (
    NS3Config,
    NS3RoutingProtocol
)

from simulators.ns3.process_bridge import (
    NS3ProcessBridge
)


def main():

    bridge = NS3ProcessBridge()

    for node_count in [6, 15]:

        for protocol in NS3RoutingProtocol:

            config = NS3Config(

                protocol=protocol,

                node_count=node_count,

                duration_s=30,

                distance_m=50,

                communication_range_m=75,

                seed=42,

                run=1
            )

            print("\n" + "=" * 45)

            print(
                f"Protocol: {protocol.value.upper()}"
            )

            print(f"Nodes: {node_count}")

            result = bridge.run(config)

            metrics = bridge.to_metrics(result)

            print(
                f"Time: {metrics.simulation_time_s}"
            )

            print(
                f"Sent: {metrics.packets_sent}"
            )

            print(
                f"Received: {metrics.packets_received}"
            )

            print(
                f"Dropped: {metrics.packets_dropped}"
            )

            print(
                f"PDR: {metrics.pdr_percent}"
            )

            print(
                f"Goodput: {metrics.goodput_kbps}"
            )

            print(
                f"Delay: {metrics.average_delay_ms}"
            )

            print(
                f"Hops: {metrics.average_hop_count}"
            )


if __name__ == "__main__":

    main()