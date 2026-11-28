from simulators.mock.simulator import MockSimulator
from simulators.ns3.simulator import NS3Simulator


class SimulatorFactory:

    @staticmethod
    def create(
        simulator_id,
        communication_range_m=250.0,
        shared_application_traffic=False,
        destination_progress=False
    ):

        if simulator_id == "mock":

            return MockSimulator(
                communication_range_m=communication_range_m
            )

        if simulator_id == "ns3":

            return NS3Simulator(
                communication_range_m=communication_range_m,
                shared_application_traffic=shared_application_traffic,
                destination_progress=destination_progress,
            )

        raise ValueError(
            f"Unknown simulator: {simulator_id}"
        )
