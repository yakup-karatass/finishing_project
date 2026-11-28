import pytest

from core.models.scenario import ScenarioConfig

from simulators.ns3.simulator import NS3Simulator

from run_ns3_adapter import create_scenario


def make_scenario(
    model="static",
    algorithm_id="aodv",
    min_speed=3.0,
    max_speed=8.0
):

    scenario = create_scenario("aodv")

    data = scenario.model_dump(
        mode="json"
    )

    data["simulation"]["algorithm_id"] = (
        algorithm_id
    )

    data["mobility"].update({

        "model": model,

        "area_width_m": 500,

        "area_height_m": 500,

        "min_speed_mps": min_speed,

        "max_speed_mps": max_speed,

        "pause_time_s": 1.0
    })

    return ScenarioConfig.model_validate(data)


@pytest.mark.parametrize(

    "model",

    [

        "static",

        "random_waypoint",

        "random_walk",

        "gauss_markov"
    ]
)
def test_supported_mobility_models(model):

    simulator = NS3Simulator()

    scenario = make_scenario(model=model)

    simulator.configure(scenario)

    assert (
        simulator.scenario.mobility.model.value
        == model
    )


@pytest.mark.parametrize(

    "algorithm_id",

    [

        "aodv",

        "olsr",

        "random_routing",

        "etx_routing"
    ]
)
def test_mobility_with_supported_algorithms(
    algorithm_id
):

    simulator = NS3Simulator()

    scenario = make_scenario(

        model="random_waypoint",

        algorithm_id=algorithm_id
    )

    simulator.configure(scenario)

    assert (
        simulator.scenario.simulation.algorithm_id
        == algorithm_id
    )

    assert simulator.uses_native_routing == (

        algorithm_id in {"aodv", "olsr"}
    )


def test_dynamic_zero_minimum_speed():

    with pytest.raises(ValueError):

        scenario = make_scenario(

            model="random_waypoint",

            min_speed=0.0,

            max_speed=5.0
        )

        simulator = NS3Simulator()

        simulator.configure(scenario)


def test_invalid_speed_range():

    with pytest.raises(ValueError):

        scenario = make_scenario(

            model="random_walk",

            min_speed=10.0,

            max_speed=5.0
        )

        simulator = NS3Simulator()

        simulator.configure(scenario)


def test_static_zero_speed():

    simulator = NS3Simulator()

    scenario = make_scenario(

        model="static",

        min_speed=0.0,

        max_speed=0.0
    )

    simulator.configure(scenario)

    assert (
        simulator.scenario.mobility.model.value
        == "static"
    )


def test_dynamic_nonzero_z_rejected():

    simulator = NS3Simulator()

    scenario = make_scenario(
        model="random_walk"
    )

    data = scenario.model_dump(
        mode="json"
    )

    data["nodes"][0]["position"]["z"] = 10.0

    with pytest.raises(ValueError):

        scenario = ScenarioConfig.model_validate(
            data
        )

        simulator.configure(scenario)


def test_initial_mobility_configuration():

    simulator = NS3Simulator()

    assert simulator.get_mobility_configuration() == {}


def test_initial_node_positions():

    simulator = NS3Simulator()

    assert simulator.get_node_positions() == {}


def test_initial_topology_statistics():

    simulator = NS3Simulator()

    stats = simulator.get_topology_statistics()

    assert stats["topology_changes"] == 0

    assert stats["links_added"] == 0

    assert stats["links_removed"] == 0

    assert stats["expired_routes"] == 0