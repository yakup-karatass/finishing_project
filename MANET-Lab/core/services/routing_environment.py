"""Episode interface for a team-supplied routing policy and reward."""

from collections.abc import Callable, Mapping
from copy import deepcopy
from dataclasses import dataclass
from math import isfinite

from core.interfaces.simulator import BaseSimulator
from core.models.action import AlgorithmAction
from core.models.metrics import SimulationMetrics
from core.models.observation import NodeObservation
from core.models.scenario import ScenarioConfig
from core.models.routing_space import RoutingActionSpace
from core.services.experiment_controller import ExperimentController


Agent = tuple[int, int]
Observations = dict[Agent, NodeObservation]
Reward = Callable[[SimulationMetrics, SimulationMetrics, tuple[Agent, ...]], Mapping[Agent, float]]


@dataclass(frozen=True)
class RoutingStep:
    observations: Observations
    rewards: dict[Agent, float] | None
    truncated: bool
    metrics: SimulationMetrics


class RoutingEnvironment:
    """Step an external-routing simulator. Reaching the time limit truncates it."""

    def __init__(
        self, simulator: BaseSimulator, scenario: ScenarioConfig, reward: Reward | None = None,
    ):
        if simulator.simulator_id != scenario.simulation.simulator.value:
            raise ValueError("Environment simulator and scenario do not match")
        self.simulator = simulator
        self.scenario = scenario.model_copy(deep=True)
        self.reward = reward
        self._active = False
        self._truncated = False
        self._observations: Observations = {}

    def _observe(self) -> Observations:
        return {(entry.node_id, entry.destination_id): entry
                for entry in self.simulator.get_observations()}

    def reset(self, seed: int | None = None) -> Observations:
        self.close()
        data = self.scenario.model_dump(mode="python")
        if seed is not None:
            data["simulation"]["seed"] = seed
        scenario = ScenarioConfig.model_validate(data)
        self._truncated = False
        try:
            self.simulator.configure(scenario)
            if self.simulator.uses_native_routing:
                raise ValueError("Training episodes require an external-routing scenario")
            self.simulator.start()
            self._active = True
            self._observations = self._observe()
            return deepcopy(self._observations)
        except Exception:
            self.close()
            raise

    def step(self, actions: Mapping[Agent, AlgorithmAction]) -> RoutingStep:
        if not self._active or self._truncated:
            raise RuntimeError("Reset the environment before stepping")
        if set(actions) != set(self._observations):
            raise ValueError("Provide one action for each current node and destination")
        for agent, action in actions.items():
            if agent != (action.routing.node_id, action.routing.destination_id):
                raise ValueError("Action route does not match its agent key")
        ExperimentController.validate_actions(list(self._observations.values()), list(actions.values()))
        previous = self.simulator.get_metrics()
        duration = self.scenario.simulation.duration_s
        start_time = self.simulator.current_time_s
        delta = min(self.scenario.simulation.decision_interval_s, duration - start_time)
        try:
            self.simulator.apply_actions(list(actions.values()))
            self.simulator.advance(delta)
            if self.simulator.current_time_s <= start_time:
                raise RuntimeError("Simulator did not advance")
            current = self.simulator.get_metrics()
            self._truncated = self.simulator.is_finished() or self.simulator.current_time_s >= duration - 1e-9
            rewards = None
            if self.reward is not None:
                rewards = dict(self.reward(previous, current, tuple(self._observations)))
                if rewards.keys() != self._observations.keys() or not all(
                    isfinite(value) for value in rewards.values()
                ):
                    raise ValueError("Reward callback must return one finite value per acting agent")
            self._observations = self._observe()
            return RoutingStep(deepcopy(self._observations), rewards, self._truncated,
                               current.model_copy(deep=True))
        except Exception:
            self.close()
            raise

    def training_snapshot(self) -> dict:
        """Explicit centralized critic/diagnostic data. Keep out of actor input."""
        if not self._active:
            raise RuntimeError("Reset the environment before requesting training data")
        return deepcopy(self.simulator.get_snapshot())

    def action_spaces(self, max_neighbors: int | None = None) -> dict[Agent, RoutingActionSpace]:
        if not self._active or self._truncated:
            raise RuntimeError("Reset the environment before requesting action spaces")
        return {
            agent: RoutingActionSpace.from_observation(obs, self.simulator.simulator_id, max_neighbors)
            for agent, obs in self._observations.items()
        }

    def close(self):
        self._active = False
        self._observations = {}
        self.simulator.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
