from abc import ABC, abstractmethod
from typing import Any

from core.models.observation import NodeObservation
from core.models.action import AlgorithmAction


class BaseAlgorithm(ABC):

    @property
    @abstractmethod
    def algorithm_id(self) -> str:
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        pass

    @property
    def supports_training(self) -> bool:
        return False

    @property
    def is_native(self):

        return False

    @abstractmethod
    def initialize(
        self,
        config: dict[str, Any]
    ) -> None:
        pass

    @abstractmethod
    def reset(self) -> None:
        pass

    @abstractmethod
    def decide(
        self,
        observation: NodeObservation
    ) -> AlgorithmAction:
        pass

    def decide_batch(
        self,
        observations: list[NodeObservation]
    ) -> list[AlgorithmAction]:

        return [
            self.decide(observation)
            for observation in observations
        ]

    def learn(
        self,
        transition: Any
    ) -> None:

        raise NotImplementedError(
            "Training is not supported"
        )

    def save(self, path: str) -> None:

        raise NotImplementedError

    def load(self, path: str) -> None:

        raise NotImplementedError

    def close(self) -> None:
        pass
    