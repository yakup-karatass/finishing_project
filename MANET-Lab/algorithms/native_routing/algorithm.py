from core.interfaces.algorithm import BaseAlgorithm


class NativeRoutingAlgorithm(BaseAlgorithm):

    SUPPORTED_PROTOCOLS = {
        "aodv": "AODV",
        "olsr": "OLSR"
    }

    def __init__(self, protocol):

        if protocol not in self.SUPPORTED_PROTOCOLS:

            raise ValueError(
                f"Unsupported protocol: {protocol}"
            )

        self.protocol = protocol

    @property
    def algorithm_id(self):

        return self.protocol

    @property
    def name(self):

        return self.SUPPORTED_PROTOCOLS[
            self.protocol
        ]

    @property
    def is_native(self):

        return True

    def initialize(self, config):

        pass

    def reset(self):

        pass

    def decide(self, observation):

        raise NotImplementedError(
            "Routing decisions are managed "
            "by the simulator"
        )

    def decide_batch(self, observations):

        if observations:

            raise RuntimeError(
                "Native routing does not accept "
                "external observations"
            )

        return []