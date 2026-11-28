from PySide6.QtCore import (
    Qt,
    Slot
)

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QMessageBox,
    QProgressBar,
    QScrollArea,
    QSplitter,
    QTabWidget
)

from core.models.scenario import (
    ScenarioConfig
)

from core.services.simulator_factory import (
    SimulatorFactory
)

from core.services.algorithm_factory import (
    AlgorithmFactory
)

from gui.widgets.config_panel import (
    ConfigPanel
)

from gui.widgets.metrics_panel import (
    MetricsPanel
)

from gui.widgets.charts_panel import (
    ChartsPanel
)

from gui.widgets.live_topology_view import (
    LiveTopologyView
)

from gui.widgets.telemetry_panel import (
    TelemetryPanel
)

from gui.workers.simulation_worker import (
    SimulationWorker
)


class SimulationPage(QWidget):

    def __init__(
        self,
        topology_page,
        parent=None
    ):

        super().__init__(parent)

        self.topology_page = topology_page

        self.worker = None

        self.paused = False

        self.duration = 120

        self.setup_ui()

        self.refresh_preview()


    def setup_ui(self):

        layout = QVBoxLayout(self)

        title = QLabel(
            "Simulation Workspace"
        )

        title.setObjectName(
            "pageTitle"
        )

        layout.addWidget(title)


        # Toolbar

        toolbar = QHBoxLayout()

        self.preview_button = QPushButton(
            "Import Topology"
        )

        self.start_button = QPushButton(
            "Start"
        )

        self.pause_button = QPushButton(
            "Pause"
        )

        self.stop_button = QPushButton(
            "Stop"
        )

        self.status_label = QLabel(
            "Ready"
        )

        for button in [

            self.preview_button,

            self.start_button,

            self.pause_button,

            self.stop_button
        ]:

            toolbar.addWidget(button)

        toolbar.addStretch()

        toolbar.addWidget(
            self.status_label
        )

        layout.addLayout(toolbar)


        # Main content

        self.topology_view = LiveTopologyView()

        self.config_panel = ConfigPanel()

        self.charts_panel = ChartsPanel()

        self.telemetry_panel = TelemetryPanel()


        # Left side

        vertical = QSplitter(
            Qt.Orientation.Vertical
        )

        vertical.addWidget(
            self.topology_view
        )

        vertical.addWidget(
            self.charts_panel
        )

        vertical.setStretchFactor(
            0,
            3
        )

        vertical.setStretchFactor(
            1,
            2
        )

        vertical.setSizes(
            [450, 250]
        )


        # Right side

        self.side_tabs = QTabWidget()

        config_scroll = QScrollArea()

        config_scroll.setWidgetResizable(
            True
        )

        config_scroll.setWidget(
            self.config_panel
        )

        telemetry_scroll = QScrollArea()

        telemetry_scroll.setWidgetResizable(
            True
        )

        telemetry_scroll.setWidget(
            self.telemetry_panel
        )

        self.side_tabs.addTab(

            config_scroll,

            "Configuration"
        )

        self.side_tabs.addTab(

            telemetry_scroll,

            "Telemetry"
        )


        # Horizontal splitter

        horizontal = QSplitter(
            Qt.Orientation.Horizontal
        )

        horizontal.addWidget(vertical)

        horizontal.addWidget(
            self.side_tabs
        )

        horizontal.setStretchFactor(
            0,
            3
        )

        horizontal.setStretchFactor(
            1,
            2
        )

        horizontal.setSizes([
            850,
            500
        ])

        layout.addWidget(

            horizontal,

            1
        )


        # Progress

        self.progress = QProgressBar()

        self.progress.setRange(
            0,
            1000
        )

        self.progress.setValue(0)

        layout.addWidget(
            self.progress
        )


        # Metrics

        self.metrics_panel = MetricsPanel()

        layout.addWidget(
            self.metrics_panel
        )


        # Signals

        self.preview_button.clicked.connect(
            self.refresh_preview
        )

        self.start_button.clicked.connect(
            self.start_simulation
        )

        self.pause_button.clicked.connect(
            self.toggle_pause
        )

        self.stop_button.clicked.connect(
            self.stop_simulation
        )

        self.topology_view.node_selected.connect(
            self.inspect_node
        )

        self.set_running_state(False)


    # =============================================
    # NODE INSPECTOR
    # =============================================

    @Slot(int)
    def inspect_node(self, node_id):

        self.telemetry_panel.select_node(
            node_id
        )

        self.side_tabs.setCurrentIndex(1)


    # =============================================
    # IMPORT TOPOLOGY
    # =============================================

    def refresh_preview(self):

        from simulators.mock.topology import (
            TopologyEngine
        )

        nodes = (

            self.topology_page.topology
                              .get_nodes()
        )

        communication_range = (

            self.topology_page.topology
                              .communication_range
        )

        self.config_panel.range_input.setValue(
            communication_range
        )
        self.config_panel.set_nodes(nodes)

        self.config_panel.seed_input.setValue(

            self.topology_page.seed_input.value()
        )

        topology = TopologyEngine(

            nodes,

            communication_range
        )

        snapshot = {

            "simulation_time_s": 0.0,

            "nodes": [

                {

                    "node_id": node.node_id,

                    "x": node.position.x,

                    "y": node.position.y,

                    "role": node.role.value,

                    "queue_length": 0
                }

                for node in nodes

                if node.enabled
            ],

            "links": topology.get_links(),

            "transmissions": [],

            "neighbor_tables": [],

            "link_quality": []
        }

        self.topology_view.reset_stream()

        self.telemetry_panel.reset()

        self.update_snapshot(snapshot)

        self.metrics_panel.reset()

        self.charts_panel.reset()

        self.progress.setValue(0)

        self.status_label.setText(
            "Topology imported"
        )


    # =============================================
    # BUILD SCENARIO
    # =============================================

    def build_scenario(self):

        scenario = (

            self.topology_page.build_scenario()
        )

        config = self.config_panel.get_config()

        data = scenario.model_dump(
            mode="json"
        )

        simulation = data["simulation"]

        simulation["simulator"] = (
            config["simulator"]
        )

        simulation["algorithm_id"] = (
            config["algorithm_id"]
        )

        simulation["duration_s"] = (
            config["duration"]
        )

        simulation["decision_interval_s"] = (
            config["decision_interval"]
        )

        simulation["seed"] = (
            config["seed"]
        )

        attack = data["attack"]

        attack["attack_type"] = (
            config["attack_type"]
        )

        attack["start_time_s"] = (
            config["attack_start"]
        )

        attack["packet_drop_probability"] = (
            config["drop_probability"]
        )
        attack["end_time_s"] = config["attack_end"]
        attackers = set(config["malicious_node_ids"]) if config["attack_type"] != "none" else set()
        available = {
            node["node_id"] for node in data["nodes"]
            if node["enabled"] and node["role"] not in {"source", "destination"}
        }
        if not attackers <= available:
            raise ValueError("Attacker selection is outdated. Import the topology again.")
        attack["malicious_node_ids"] = sorted(attackers)
        for node in data["nodes"]:
            if node["node_id"] in attackers:
                node["role"] = "malicious"
            elif node["role"] == "malicious":
                node["role"] = "normal"
        if config["simulator"] == "ns3":
            data["mobility"].update(config["mobility"])
            data["network"].update(config["radio"])

        if config["attack_type"] == "none":
            attack["start_time_s"] = 0
            attack["end_time_s"] = None

        for flow in data["traffic"]["flows"]:
            if not flow["background_load"]:
                flow["data_rate_kbps"] = config["data_rate_kbps"]

        return ScenarioConfig.model_validate(
            data
        )


    # =============================================
    # START
    # =============================================

    def start_simulation(self):

        if self.worker is not None:

            return

        try:

            scenario = self.build_scenario()

            config = self.config_panel.get_config()

            self.duration = (
                scenario.simulation.duration_s
            )

            algorithm = AlgorithmFactory.create(

                config["algorithm_id"]
            )

            simulator = SimulatorFactory.create(

                simulator_id=config["simulator"],

                communication_range_m=(

                    config["communication_range"]
                )
            )

            self.worker = SimulationWorker(

                scenario=scenario,

                simulator=simulator,

                algorithm=algorithm,

                delay_ms=config["visual_delay_ms"],

                parent=self
            )

            self.worker.snapshot_updated.connect(

                self.update_snapshot,

                Qt.ConnectionType.QueuedConnection
            )

            self.worker.metrics_updated.connect(

                self.update_metrics,

                Qt.ConnectionType.QueuedConnection
            )

            self.worker.experiment_finished.connect(
                self.simulation_finished
            )

            self.worker.error_occurred.connect(
                self.simulation_error
            )

            self.worker.finished.connect(
                self.worker_finished
            )

            self.metrics_panel.reset()

            self.charts_panel.reset()

            self.topology_view.reset_stream()

            self.telemetry_panel.reset()

            self.progress.setValue(0)

            self.paused = False

            self.set_running_state(True)

            self.status_label.setText(
                "Running"
            )

            self.worker.start()

        except Exception as error:

            if (

                self.worker is not None

                and not self.worker.isRunning()
            ):

                self.worker.deleteLater()

                self.worker = None

            self.set_running_state(False)

            QMessageBox.warning(

                self,

                "Invalid Configuration",

                str(error)
            )


    # =============================================
    # LIVE UPDATES
    # =============================================

    @Slot(object)
    def update_snapshot(self, snapshot):

        self.topology_view.update_snapshot(
            snapshot
        )

        self.telemetry_panel.update_snapshot(
            snapshot
        )


    @Slot(object)
    def update_metrics(self, metrics):

        self.metrics_panel.update_metrics(
            metrics
        )

        self.charts_panel.update_metrics(
            metrics
        )

        time_s = metrics.simulation_time_s

        progress = int(

            time_s / self.duration * 1000
        )

        self.progress.setValue(

            min(1000, progress)
        )

        self.progress.setFormat(

            f"{time_s:.2f} / "

            f"{self.duration:.2f} s"
        )


    # =============================================
    # PAUSE / RESUME
    # =============================================

    def toggle_pause(self):

        if self.worker is None:

            return

        if self.paused:

            self.worker.resume()

            self.pause_button.setText(
                "Pause"
            )

            self.status_label.setText(
                "Running"
            )

            self.paused = False

        else:

            self.worker.pause()

            self.pause_button.setText(
                "Resume"
            )

            self.status_label.setText(
                "Paused"
            )

            self.paused = True


    # =============================================
    # STOP
    # =============================================

    def stop_simulation(self):

        if self.worker is not None:

            self.worker.stop()

            self.status_label.setText(
                "Stopping..."
            )

            self.pause_button.setEnabled(
                False
            )

            self.stop_button.setEnabled(
                False
            )


    # =============================================
    # COMPLETION
    # =============================================

    def simulation_finished(
        self,
        metrics,
        stopped
    ):

        self.update_metrics(metrics)

        self.status_label.setText(

            "Stopped"

            if stopped

            else "Completed"
        )


    def simulation_error(self, message):

        self.status_label.setText(
            "Error"
        )

        QMessageBox.warning(

            self,

            "Simulation Error",

            message
        )


    def worker_finished(self):

        if self.worker is not None:

            self.worker.deleteLater()

            self.worker = None

        self.paused = False

        self.set_running_state(False)


    def set_running_state(self, running):

        self.start_button.setEnabled(
            not running
        )

        self.preview_button.setEnabled(
            not running
        )

        self.config_panel.setEnabled(
            not running
        )

        self.pause_button.setEnabled(
            running
        )

        self.stop_button.setEnabled(
            running
        )

        if not running:

            self.pause_button.setText(
                "Pause"
            )
