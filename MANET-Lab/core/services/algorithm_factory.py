from importlib import import_module
import re

from core.interfaces.algorithm import BaseAlgorithm

from algorithms.random_routing.algorithm import (
    RandomRoutingAlgorithm
)

from algorithms.etx_routing.algorithm import (
    ETXRoutingAlgorithm
)

from algorithms.native_routing.algorithm import (
    NativeRoutingAlgorithm
)


class AlgorithmFactory:
    _external: dict[str, type[BaseAlgorithm]] = {}
    _reserved = {"aodv", "olsr", "random_routing", "etx_routing", "custom"}

    @classmethod
    def register_external(cls, algorithm_class: type[BaseAlgorithm]) -> str:
        """Register a trusted, zero-argument Python algorithm for this process."""
        if not isinstance(algorithm_class, type) or not issubclass(algorithm_class, BaseAlgorithm):
            raise TypeError("Algorithm plugin must be a BaseAlgorithm subclass")
        algorithm = algorithm_class()
        try:
            algorithm_id = algorithm.algorithm_id
            if not isinstance(algorithm_id, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", algorithm_id):
                raise ValueError("Plugin ID must start with a lowercase letter and use letters, digits or underscores")
            if algorithm.is_native:
                raise ValueError("Python plugins must use external routing")
            if algorithm_id in cls._reserved or algorithm_id in cls._external:
                raise ValueError(f"Algorithm ID is already in use: {algorithm_id}")
        finally:
            algorithm.close()
        cls._external[algorithm_id] = algorithm_class
        return algorithm_id

    @classmethod
    def load_external(cls, reference: str) -> str:
        module, separator, name = reference.partition(":")
        if not separator or not module or not name.isidentifier():
            raise ValueError("Plugin must be specified as module:ClassName")
        return cls.register_external(getattr(import_module(module), name))

    @classmethod
    def is_registered_external(cls, algorithm_id: str) -> bool:
        return algorithm_id in cls._external

    @classmethod
    def _external_options(cls):
        # The ID is stable and requires no extra plugin construction.
        return [(algorithm_id, algorithm_id) for algorithm_id in sorted(cls._external)]

    @classmethod
    def create(cls, algorithm_id):

        if algorithm_id in cls._external:
            return cls._external[algorithm_id]()

        if algorithm_id == "random_routing":

            return RandomRoutingAlgorithm()

        if algorithm_id == "etx_routing":

            return ETXRoutingAlgorithm()

        if algorithm_id in {
            "aodv",
            "olsr"
        }:

            return NativeRoutingAlgorithm(
                algorithm_id
            )

        raise ValueError(
            f"Unknown algorithm: {algorithm_id}"
        )

    @classmethod
    def get_supported_algorithms(
        cls, simulator_id
    ):

        if simulator_id == "mock":

            return [

                (
                    "Random Routing",
                    "random_routing"
                ),

                (
                    "Greedy ETX Routing",
                    "etx_routing"
                )
            ] + cls._external_options()

        if simulator_id == "ns3":

            return [

                (
                    "AODV",
                    "aodv"
                ),

                (
                    "OLSR",
                    "olsr"
                ),

                (
                    "Random Routing",
                    "random_routing"
                ),

                (
                    "Greedy ETX Routing",
                    "etx_routing"
                )
            ] + cls._external_options()

        raise ValueError(
            f"Unknown simulator: {simulator_id}"
        )
