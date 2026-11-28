from core.services.simulator_factory import SimulatorFactory
from core.services.algorithm_factory import AlgorithmFactory


def main():

    for simulator_id in ["mock", "ns3"]:

        simulator = SimulatorFactory.create(
            simulator_id
        )

        print("\n" + "=" * 40)

        print(f"Simulator: {simulator.name}")

        print(
            f"Native routing: "
            f"{simulator.uses_native_routing}"
        )

        algorithms = (
            AlgorithmFactory.get_supported_algorithms(
                simulator_id
            )
        )

        for name, algorithm_id in algorithms:

            algorithm = AlgorithmFactory.create(
                algorithm_id
            )

            print(f"\nAlgorithm: {algorithm.name}")

            print(f"ID: {algorithm.algorithm_id}")

            print(f"Native: {algorithm.is_native}")

            assert (
                simulator.uses_native_routing
                == algorithm.is_native
            )

    print("\nAll factory tests passed.")


if __name__ == "__main__":

    main()