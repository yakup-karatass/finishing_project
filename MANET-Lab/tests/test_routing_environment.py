import pytest

from core.models.scenario import ScenarioConfig
from core.models.routing_space import RoutingActionSpace
from core.services.routing_environment import RoutingEnvironment
from run_ns3_custom_routing import create_custom_scenario
from simulators.mock.simulator import MockSimulator


def scenario():
    data = create_custom_scenario().model_dump(mode="json")
    data["simulation"].update(simulator="mock", algorithm_id="random_routing",
                              mode="training", duration_s=2, decision_interval_s=0.1)
    data["traffic"]["flows"][0].update(start_time_s=0.2, end_time_s=1.8)
    return ScenarioConfig.model_validate(data)


def actions(observations):
    result = {}
    for agent, observation in observations.items():
        space = RoutingActionSpace.from_observation(observation, "mock")
        result[agent] = space.action(0)
    return result


def test_environment_runs_to_time_limit_and_can_reset_same_seed():
    def reward(previous, current, agents):
        return dict.fromkeys(agents, float(current.packets_received - previous.packets_received))

    with RoutingEnvironment(MockSimulator(communication_range_m=110), scenario(), reward) as env:
        def run():
            observations = env.reset(seed=43)
            with pytest.raises(ValueError, match="one action"):
                env.step({})
            assert env.simulator.current_time_s == 0
            assert "nodes" in env.training_snapshot()
            for _ in range(21):
                result = env.step(actions(observations))
                assert result.rewards.keys() == observations.keys()
                observations = result.observations
                if result.truncated:
                    break
            assert result.truncated
            with pytest.raises(RuntimeError, match="Reset"):
                env.step(actions(observations))
            return result.metrics

        assert run() == run()
