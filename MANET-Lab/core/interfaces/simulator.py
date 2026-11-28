from abc import ABC, abstractmethod

from core.models.scenario import ScenarioConfig

from core.models.observation import NodeObservation

from core.models.action import AlgorithmAction

from core.models.metrics import SimulationMetrics


class BaseSimulator(ABC):

    @property
    @abstractmethod
    def simulator_id(self) -> str:
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        pass

    @property
    @abstractmethod
    def current_time_s(self) -> float:
        pass

    @property
    def uses_native_routing(self):

        return False

    @abstractmethod
    def configure(
        self,
        scenario: ScenarioConfig
    ) -> None:
        pass

    @abstractmethod
    def start(self) -> None:
        pass

    @abstractmethod
    def get_observations(
        self
    ) -> list[NodeObservation]:
        pass

    @abstractmethod
    def apply_actions(
        self,
        actions: list[AlgorithmAction]
    ) -> None:
        pass

    @abstractmethod
    def advance(
        self,
        delta_time_s: float
    ) -> None:
        pass

    @abstractmethod
    def get_metrics(
        self
    ) -> SimulationMetrics:
        pass

    @abstractmethod
    def is_finished(self) -> bool:
        pass

    @abstractmethod
    def stop(self) -> None:
        pass

    def close(self) -> None:
        self.stop()