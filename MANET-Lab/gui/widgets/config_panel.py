from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QLabel, QListWidget,
    QListWidgetItem, QSpinBox, QVBoxLayout, QWidget,
)

from core.models.mobility import MobilityType
from core.services.algorithm_factory import AlgorithmFactory


class ConfigPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        group = QGroupBox("Simulation Configuration")
        form = QFormLayout(group)
        self.simulator_input = QComboBox()
        self.simulator_input.addItem("Mock Simulator", "mock")
        self.simulator_input.addItem("ns-3 Network Simulator", "ns3")
        self.algorithm_input = QComboBox()
        self.attack_input = QComboBox()
        for label, value in (("None", "none"), ("Blackhole", "blackhole"), ("Grayhole", "grayhole")):
            self.attack_input.addItem(label, value)
        self.drop_probability = self._number(0, 1, 0.5, 0.05)
        self.attack_start = self._number(0, 3600, 20)
        self.attack_end = self._number(0, 3600, 0)
        self.attack_end.setSpecialValueText("Simulation end")
        self.attackers = QListWidget()
        self.attackers.setMaximumHeight(100)
        self.mobility_input = QComboBox()
        for model in MobilityType:
            self.mobility_input.addItem(model.value.replace("_", " ").title(), model.value)
        self.area_width = self._number(1, 10000, 500)
        self.area_height = self._number(1, 10000, 500)
        self.min_speed = self._number(0.01, 100, 1)
        self.max_speed = self._number(0.01, 100, 5)
        self.pause_time = self._number(0, 3600, 1)
        self.gauss_alpha = QLabel("0.85 (fixed)")
        self.duration_input = self._integer(2, 3600, 120)
        self.interval_input = self._number(0.01, 10, 0.1, 0.1)
        self.data_rate_input = self._integer(1, 1000, 100)
        self.seed_input = self._integer(0, 999999, 42)
        self.range_input = self._integer(10, 1000, 250)
        self.delay_input = self._integer(0, 1000, 30)
        self.node_power = QCheckBox("Use node TX power and allow power actions")
        self.min_power = self._number(-30, 30, 0)
        self.max_power = self._number(-30, 30, 25)
        self.initial_energy = self._number(0, 100000, 0, 0.1)
        self.initial_energy.setSpecialValueText("Disabled")
        self.queue_capacity = self._integer(1, 10000, 100)

        for label, widget in (
            ("Simulator", self.simulator_input), ("Algorithm", self.algorithm_input),
            ("Attack", self.attack_input), ("Attacker nodes", self.attackers),
            ("Drop probability", self.drop_probability), ("Attack start (s)", self.attack_start),
            ("Attack end (s)", self.attack_end), ("Mobility", self.mobility_input),
            ("Area width (m)", self.area_width), ("Area height (m)", self.area_height),
            ("Minimum speed (m/s)", self.min_speed), ("Maximum speed (m/s)", self.max_speed),
            ("Waypoint pause (s)", self.pause_time), ("Gauss–Markov alpha", self.gauss_alpha),
            ("Duration (s)", self.duration_input), ("Decision step (s)", self.interval_input),
            ("Traffic (kbps)", self.data_rate_input), ("Seed", self.seed_input),
            ("Range limit (m)", self.range_input), ("Frame delay (ms)", self.delay_input),
        ):
            form.addRow(label, widget)

        layout.addWidget(group)
        radio = QGroupBox("ns-3 Radio")
        radio_form = QFormLayout(radio)
        radio_form.addRow(self.node_power)
        radio_form.addRow("Minimum TX power (dBm)", self.min_power)
        radio_form.addRow("Maximum TX power (dBm)", self.max_power)
        radio_form.addRow("Initial battery per node (J)", self.initial_energy)
        radio_form.addRow("MAC queue capacity (packets)", self.queue_capacity)
        layout.addWidget(radio)
        self.note = QLabel()
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        layout.addStretch()
        self.simulator_input.currentIndexChanged.connect(self.update_simulator_options)
        for combo in (self.algorithm_input, self.attack_input, self.mobility_input):
            combo.currentIndexChanged.connect(self.update_capabilities)
        self.node_power.toggled.connect(self.update_capabilities)
        self.update_simulator_options()

    @staticmethod
    def _number(minimum, maximum, default, step=1):
        widget = QDoubleSpinBox()
        widget.setRange(minimum, maximum)
        widget.setSingleStep(step)
        widget.setValue(default)
        return widget

    @staticmethod
    def _integer(minimum, maximum, default):
        widget = QSpinBox()
        widget.setRange(minimum, maximum)
        widget.setValue(default)
        return widget

    def set_nodes(self, nodes):
        self.attackers.clear()
        for node in sorted(nodes, key=lambda item: item.node_id):
            if not node.enabled or node.role.value in {"source", "destination"}:
                continue
            item = QListWidgetItem(f"Node {node.node_id}", self.attackers)
            item.setData(Qt.ItemDataRole.UserRole, node.node_id)
            state = Qt.CheckState.Checked if node.role.value == "malicious" else Qt.CheckState.Unchecked
            item.setCheckState(state)

    def selected_attackers(self):
        items = (self.attackers.item(i) for i in range(self.attackers.count()))
        return [item.data(Qt.ItemDataRole.UserRole) for item in items
                if item.checkState() == Qt.CheckState.Checked]

    def update_simulator_options(self, *_):
        self.algorithm_input.blockSignals(True)
        self.algorithm_input.clear()
        for name, algorithm_id in AlgorithmFactory.get_supported_algorithms(self.simulator_input.currentData()):
            self.algorithm_input.addItem(name, algorithm_id)
        self.algorithm_input.blockSignals(False)
        self.update_capabilities()

    def update_capabilities(self, *_):
        is_ns3 = self.simulator_input.currentData() == "ns3"
        native = is_ns3 and self.algorithm_input.currentData() in {"aodv", "olsr"}
        if native:
            self.attack_input.setCurrentIndex(0)
        if not is_ns3:
            self.mobility_input.setCurrentIndex(0)
        attack = self.attack_input.currentData()
        has_attack = not native and attack != "none"
        self.attack_input.setEnabled(not native)
        for widget in (self.attack_start, self.attack_end, self.attackers):
            widget.setEnabled(has_attack)
        self.drop_probability.setEnabled(has_attack and attack == "grayhole")
        model = self.mobility_input.currentData()
        for widget in (self.mobility_input, self.area_width, self.area_height):
            widget.setEnabled(is_ns3)
        for widget in (self.min_speed, self.max_speed):
            widget.setEnabled(is_ns3 and model != "static")
        self.pause_time.setEnabled(is_ns3 and model == "random_waypoint")
        self.gauss_alpha.setEnabled(is_ns3 and model == "gauss_markov")
        self.seed_input.setMinimum(1 if is_ns3 else 0)
        for widget in (self.node_power, self.initial_energy, self.queue_capacity):
            widget.setEnabled(is_ns3)
        for widget in (self.min_power, self.max_power):
            widget.setEnabled(is_ns3 and self.node_power.isChecked())
        if native:
            self.note.setText("AODV and OLSR support mobility. Forwarding attacks require custom routing.")
        elif is_ns3:
            self.note.setText("Forwarding attacks affect transit UDP.")
        else:
            self.note.setText("Mock uses synthetic measurements and static nodes.")

    def get_config(self):
        model = self.mobility_input.currentData()
        return {
            "simulator": self.simulator_input.currentData(),
            "algorithm_id": self.algorithm_input.currentData(),
            "attack_type": self.attack_input.currentData(),
            "drop_probability": self.drop_probability.value(),
            "attack_start": self.attack_start.value(),
            "attack_end": self.attack_end.value() or None,
            "malicious_node_ids": self.selected_attackers(),
            "mobility": {
                "model": model,
                "area_width_m": self.area_width.value(),
                "area_height_m": self.area_height.value(),
                "min_speed_mps": 0 if model == "static" else self.min_speed.value(),
                "max_speed_mps": 0 if model == "static" else self.max_speed.value(),
                "pause_time_s": self.pause_time.value(),
            },
            "duration": self.duration_input.value(),
            "decision_interval": self.interval_input.value(),
            "seed": self.seed_input.value(),
            "communication_range": self.range_input.value(),
            "visual_delay_ms": self.delay_input.value(),
            "data_rate_kbps": self.data_rate_input.value(),
            "radio": {
                "tx_power_control_enabled": self.node_power.isChecked(),
                "min_tx_power_dbm": self.min_power.value(),
                "max_tx_power_dbm": self.max_power.value(),
                "energy_initial_j": self.initial_energy.value() or None,
                "max_queue_packets": self.queue_capacity.value(),
            },
        }
