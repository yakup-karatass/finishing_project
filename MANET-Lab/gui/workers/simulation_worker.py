import threading

from PySide6.QtCore import QThread, Signal
from core.services.result_service import ResultService

from core.services.experiment_controller import (
    ExperimentController
)


class SimulationWorker(QThread):

    snapshot_updated = Signal(object)

    metrics_updated = Signal(object)

    experiment_finished = Signal(object, bool)

    error_occurred = Signal(str)

    result_saved = Signal(str)

    def __init__(
        self,
        scenario,
        simulator,
        algorithm,
        delay_ms=30,
        parent=None
    ):

        super().__init__(parent)

        self.scenario = scenario

        self.simulator = simulator

        self.algorithm = algorithm

        self.delay_ms = delay_ms

        self._stop_event = threading.Event()

        self._resume_event = threading.Event()

        self._resume_event.set()

    def run(self):

        try:

            controller = ExperimentController(
                self.simulator,
                self.algorithm
            )

            metrics = controller.run(

                self.scenario,

                algorithm_config={
                    "seed": self.scenario.simulation.seed
                },

                on_step=self.handle_step
            )

            self.snapshot_updated.emit(
                self.simulator.get_snapshot()
            )

            self.metrics_updated.emit(metrics)
            result_path = (
                ResultService.save_experiment(

                    scenario=self.scenario,

                    final_metrics=metrics,

                    metrics_history=(
                        controller.metrics_history
                    ),

                    extra_config={

                        "communication_range_m":
                            self.simulator.communication_range_m,

                        "visual_delay_ms":
                            self.delay_ms
                    },

                    stopped=self._stop_event.is_set()
                )
            )

            self.result_saved.emit(
                str(result_path)
            )

            self.experiment_finished.emit(
                metrics,
                self._stop_event.is_set()
            )

        except Exception as error:

            self.error_occurred.emit(str(error))

    def handle_step(self, simulator):

        if self._stop_event.is_set():
            return False

        while not self._resume_event.wait(0.05):

            if self._stop_event.is_set():
                return False

        if self._stop_event.is_set():
            return False

        self.snapshot_updated.emit(
            simulator.get_snapshot()
        )

        self.metrics_updated.emit(
            simulator.get_metrics()
        )

        self._stop_event.wait(
            self.delay_ms / 1000
        )

        return not self._stop_event.is_set()

    def pause(self):

        self._resume_event.clear()

    def resume(self):

        self._resume_event.set()

    def stop(self):

        self._stop_event.set()

        self._resume_event.set()