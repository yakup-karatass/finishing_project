from core.models.node import (
    NodeConfig,
    NodeRole,
    Position
)

from core.models.scenario import ScenarioConfig

from core.models.simulation import SimulationConfig

from core.models.traffic import (
    TrafficConfig,
    TrafficFlow
)

from simulators.ns3.simulator import NS3Simulator


def create_scenario(protocol="aodv"):

    nodes = []

    for i in range(6):

        role = NodeRole.NORMAL

        if i == 0:

            role = NodeRole.SOURCE

        elif i == 5:

            role = NodeRole.DESTINATION

        nodes.append(

            NodeConfig(

                node_id=i,

                role=role,

                position=Position(

                    x=i * 50,

                    y=250
                )
            )
        )

    return ScenarioConfig(

        name="NS3 Adapter Test",

        nodes=nodes,

        simulation=SimulationConfig(

            simulator="ns3",

            algorithm_id=protocol,

            duration_s=30,

            decision_interval_s=0.1,

            seed=42
        ),

        traffic=TrafficConfig(

            flows=[

                TrafficFlow(

                    flow_id=0,

                    source_id=0,

                    destination_id=5,

                    packet_size_bytes=512,

                    data_rate_kbps=100,

                    start_time_s=2,

                    end_time_s=25
                )
            ]
        )
    )


def main():

    simulator = NS3Simulator(
        communication_range_m=75
    )

    scenario = create_scenario("aodv")

    simulator.configure(scenario)

    try:

        simulator.start()

        print("NS3 Adapter started")

        while not simulator.is_finished():

            simulator.advance(0.1)

            metrics = simulator.get_metrics()

            pdr = metrics.pdr_percent

            pdr_text = (
                f"{pdr:.2f}%"
                if pdr is not None
                else "N/A"
            )

            print(

                f"Time: "
                f"{metrics.simulation_time_s:6.2f}"

                f" | Sent: "
                f"{metrics.packets_sent:4}"

                f" | RX: "
                f"{metrics.packets_received:4}"

                f" | PDR: "
                f"{pdr_text}"
            )

        print("\nFINAL METRICS")

        metrics = simulator.get_metrics()

        print(
            metrics.model_dump_json(indent=4)
        )

        print(
            f"PDR: {metrics.pdr_percent}"
        )

        print(
            f"Goodput: {metrics.goodput_kbps}"
        )

        print(
            f"Snapshot: {simulator.get_snapshot()}"
        )

    finally:

        simulator.stop()


if __name__ == "__main__":

    main()