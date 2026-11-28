import pytest

from core.models.scenario import (
    ScenarioConfig
)

from core.models.action import (
    RoutingAction,
    RoutingDecision,
    AlgorithmAction
)

from simulators.ns3.simulator import (
    NS3Simulator
)

from run_ns3_adapter import create_scenario


def scenario_with_algorithm(algorithm_id):

    scenario = create_scenario(
        "aodv"
    )

    data = scenario.model_dump(
        mode="json"
    )

    data["simulation"]["algorithm_id"] = (
        algorithm_id
    )

    return ScenarioConfig.model_validate(
        data
    )


def test_adapter_identity():

    simulator = NS3Simulator()

    assert simulator.simulator_id == "ns3"

    assert simulator.name == (
        "ns-3 Network Simulator"
    )


def test_adapter_initial_time():

    simulator = NS3Simulator()

    assert simulator.current_time_s == 0


def test_adapter_configuration():

    simulator = NS3Simulator()

    scenario = create_scenario("aodv")

    simulator.configure(scenario)

    assert simulator.scenario is not None

    assert simulator.uses_native_routing is True


def test_adapter_initial_metrics():

    simulator = NS3Simulator()

    metrics = simulator.get_metrics()

    assert metrics.simulation_time_s == 0

    assert metrics.packets_sent == 0

    assert metrics.packets_received == 0


def test_unsupported_algorithm():

    simulator = NS3Simulator()

    scenario = scenario_with_algorithm(
        "unsupported_algorithm"
    )

    with pytest.raises(NotImplementedError):

        simulator.configure(scenario)


def test_external_actions_not_supported():

    simulator = NS3Simulator()

    simulator.configure(
        create_scenario("aodv")
    )

    action = AlgorithmAction(

        routing=RoutingAction(

            node_id=0,

            destination_id=5,

            decision=RoutingDecision.FORWARD,

            next_hop_id=1
        )
    )

    with pytest.raises(NotImplementedError):

        simulator.apply_actions([action])


def test_adapter_stop_before_start():

    simulator = NS3Simulator()

    simulator.stop()

    assert simulator.is_finished()


@pytest.mark.parametrize(

    "algorithm_id",

    [
        "random_routing",
        "etx_routing",
        "custom"
    ]
)
def test_external_routing_configuration(
    algorithm_id
):

    simulator = NS3Simulator()

    simulator.configure(

        scenario_with_algorithm(
            algorithm_id
        )
    )

    assert simulator.uses_native_routing is False


def test_external_routing_requires_discovery():

    simulator = NS3Simulator(
        discovery_enabled=False
    )

    scenario = scenario_with_algorithm(
        "random_routing"
    )

    with pytest.raises(ValueError):

        simulator.configure(scenario)


def test_external_action_requires_running_simulation():

    simulator = NS3Simulator()

    simulator.configure(

        scenario_with_algorithm(
            "random_routing"
        )
    )

    with pytest.raises(RuntimeError):

        simulator.apply_actions([])