from core.models.metrics import SimulationMetrics


class ExperimentController:

    def __init__(self, simulator, algorithm):

        self.simulator = simulator
        self.algorithm = algorithm

        self.metrics_history = []
        self.running = False

    def run(
        self,
        scenario,
        algorithm_config=None,
        on_step=None
    ) -> SimulationMetrics:

        if self.running:
            raise RuntimeError(
                "Experiment is already running"
            )

        if scenario.simulation.mode.value != "evaluation":
            raise NotImplementedError(
                "Training mode is not supported yet"
            )

        if (
            scenario.simulation.simulator.value
            != self.simulator.simulator_id
        ):
            raise ValueError(
                "Simulator mismatch"
            )

        if (
            scenario.simulation.algorithm_id
            != self.algorithm.algorithm_id
        ):
            raise ValueError(
                "Algorithm mismatch"
            )

        self.metrics_history = []
        self.running = True

        config = dict(algorithm_config or {})

        config.setdefault(
            "seed",
            scenario.simulation.seed
        )

        config["simulator_id"] = (
            self.simulator.simulator_id
        )

        try:

            # Configure simulator.

            self.simulator.configure(scenario)

            native = (
                self.simulator.uses_native_routing
            )

            if self.algorithm.is_native != native:
                raise ValueError(
                    "Incompatible routing mode"
                )

            # Initialize algorithm.

            self.algorithm.initialize(config)

            self.algorithm.reset()

            self.simulator.start()

            duration = (
                scenario.simulation.duration_s
            )

            decision_interval = (
                scenario.simulation.decision_interval_s
            )

            metrics_interval = (
                scenario.simulation.metrics_interval_s
            )

            next_metrics_time = metrics_interval

            initial_metrics = (
                self.simulator.get_metrics()
            )

            self.metrics_history.append(
                initial_metrics
            )

            # Main simulation loop.

            while (
                self.running
                and not self.simulator.is_finished()
            ):

                current_time = (
                    self.simulator.current_time_s
                )

                remaining = duration - current_time

                if remaining <= 1e-9:
                    break

                # External algorithm decisions.

                if not native:

                    observations = (
                        self.simulator.get_observations()
                    )

                    actions = (
                        self.algorithm.decide_batch(
                            observations
                        )
                    )

                    self.validate_actions(
                        observations,
                        actions
                    )

                    self.simulator.apply_actions(
                        actions
                    )

                # Advance simulation.

                delta = min(
                    decision_interval,
                    remaining
                )

                self.simulator.advance(delta)

                new_time = (
                    self.simulator.current_time_s
                )

                if new_time <= current_time:
                    raise RuntimeError(
                        "Simulation time did not advance"
                    )

                metrics = (
                    self.simulator.get_metrics()
                )

                # Record metrics periodically.

                if (
                    new_time + 1e-9
                    >= next_metrics_time
                ):

                    self.metrics_history.append(
                        metrics
                    )

                    while (
                        next_metrics_time
                        <= new_time + 1e-9
                    ):

                        next_metrics_time += (
                            metrics_interval
                        )

                # IMPORTANT:
                # Pass simulator, not SimulationMetrics.

                if on_step is not None:

                    should_continue = on_step(
                        self.simulator
                    )

                    if should_continue is False:
                        break

            final_metrics = (
                self.simulator.get_metrics()
            )

            if (
                not self.metrics_history
                or self.metrics_history[-1]
                != final_metrics
            ):

                self.metrics_history.append(
                    final_metrics
                )

            return final_metrics

        finally:

            self.running = False

            try:

                self.simulator.close()

            finally:

                self.algorithm.close()

    def stop(self):

        self.running = False

    @staticmethod
    def validate_actions(
        observations,
        actions
    ):

        observation_map = {}

        for observation in observations:

            key = (
                observation.node_id,
                observation.destination_id
            )

            if key in observation_map:

                raise ValueError(
                    "Duplicate observation"
                )

            observation_map[key] = observation

        action_keys = set()

        for action in actions:

            routing = action.routing

            key = (
                routing.node_id,
                routing.destination_id
            )

            if key in action_keys:

                raise ValueError(
                    "Duplicate action"
                )

            action_keys.add(key)

            if key not in observation_map:

                raise ValueError(
                    f"No matching observation: {key}"
                )

            observation = observation_map[key]

            if routing.decision.value == "forward":

                neighbor_ids = {

                    neighbor.node_id

                    for neighbor in observation.neighbors
                }

                if routing.next_hop_id not in neighbor_ids:

                    raise ValueError(
                        "Next hop is not an observed neighbor"
                    )

            if action.resources is not None:

                if (
                    action.resources.node_id
                    != routing.node_id
                ):

                    raise ValueError(
                        "Resource action node mismatch"
                    )

        missing_actions = (
            set(observation_map) - action_keys
        )

        if missing_actions:

            raise ValueError(
                f"Missing routing actions: {missing_actions}"
            )