import random

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QDoubleSpinBox,
    QComboBox,
    QGroupBox,
    QFileDialog,
    QMessageBox
)

from core.models.node import (
    NodeConfig,
    NodeRole,
    Position
)

from core.models.scenario import ScenarioConfig

from core.models.attack import (
    AttackConfig,
    AttackType
)

from core.models.traffic import (
    TrafficConfig,
    TrafficFlow
)

from core.services.scenario_service import ScenarioService

from gui.widgets.topology_view import TopologyView

from scenarios.create_demo import create_demo


class TopologyPage(QWidget):

    def __init__(self, parent=None):

        super().__init__(parent)

        self.selected_node = None

        self.setup_ui()

        self.load_demo()

    def setup_ui(self):

        layout = QVBoxLayout(self)

        title = QLabel("Topology Editor")

        title.setObjectName("pageTitle")

        layout.addWidget(title)

        subtitle = QLabel(
            "Design your MANET network topology"
        )

        layout.addWidget(subtitle)

        toolbar = QHBoxLayout()

        self.add_button = QPushButton("Add Node")
        self.delete_button = QPushButton("Delete Selected")
        self.demo_button = QPushButton("Load Demo")
        self.clear_button = QPushButton("Clear")
        self.save_button = QPushButton("Save Scenario")
        self.load_button = QPushButton("Load Scenario")

        for button in [
            self.add_button,
            self.delete_button,
            self.demo_button,
            self.clear_button,
            self.save_button,
            self.load_button
        ]:

            toolbar.addWidget(button)

        toolbar.addStretch()

        layout.addLayout(toolbar)

        content = QHBoxLayout()

        self.topology = TopologyView()

        content.addWidget(
            self.topology,
            1
        )

        panel = self.create_config_panel()

        panel.setFixedWidth(290)

        content.addWidget(panel)

        layout.addLayout(content, 1)

        self.status_label = QLabel()

        layout.addWidget(self.status_label)

        self.add_button.clicked.connect(
            lambda: self.topology.add_node()
        )

        self.delete_button.clicked.connect(
            self.topology.delete_selected_nodes
        )

        self.demo_button.clicked.connect(
            self.load_demo
        )

        self.clear_button.clicked.connect(
            self.topology.clear_topology
        )

        self.save_button.clicked.connect(
            self.save_scenario
        )

        self.load_button.clicked.connect(
            self.load_scenario
        )

        self.topology.node_selected.connect(
            self.update_inspector
        )

        self.topology.topology_changed.connect(
            self.update_status
        )

    def create_config_panel(self):

        panel = QWidget()

        layout = QVBoxLayout(panel)

        generator_group = QGroupBox(
            "Topology Generator"
        )

        generator_layout = QFormLayout(
            generator_group
        )

        self.node_count = QSpinBox()

        self.node_count.setRange(2, 100)

        self.node_count.setValue(10)

        self.attacker_count = QSpinBox()

        self.attacker_count.setRange(0, 8)

        self.attacker_count.setValue(2)

        self.seed_input = QSpinBox()

        self.seed_input.setRange(0, 999999)

        self.seed_input.setValue(42)

        self.range_input = QSpinBox()

        self.range_input.setRange(10, 1000)

        self.range_input.setValue(250)

        generate_button = QPushButton(
            "Generate Topology"
        )

        generator_layout.addRow(
            "Nodes",
            self.node_count
        )

        generator_layout.addRow(
            "Attackers",
            self.attacker_count
        )

        generator_layout.addRow(
            "Seed",
            self.seed_input
        )

        generator_layout.addRow(
            "Range (m)",
            self.range_input
        )

        generator_layout.addRow(
            generate_button
        )

        layout.addWidget(generator_group)

        self.inspector_group = QGroupBox(
            "Node Inspector"
        )

        inspector_layout = QFormLayout(
            self.inspector_group
        )

        self.id_label = QLabel("-")

        self.role_input = QComboBox()

        for role in NodeRole:

            self.role_input.addItem(
                role.value.capitalize(),
                role.value
            )

        self.x_input = QDoubleSpinBox()
        self.y_input = QDoubleSpinBox()

        for field in [
            self.x_input,
            self.y_input
        ]:

            field.setRange(0, 500)

            field.setDecimals(2)

        self.power_input = QDoubleSpinBox()

        self.power_input.setRange(-20, 40)

        self.power_input.setValue(20)

        apply_button = QPushButton(
            "Apply Changes"
        )

        inspector_layout.addRow(
            "Node ID",
            self.id_label
        )

        inspector_layout.addRow(
            "Role",
            self.role_input
        )

        inspector_layout.addRow(
            "X (m)",
            self.x_input
        )

        inspector_layout.addRow(
            "Y (m)",
            self.y_input
        )

        inspector_layout.addRow(
            "Tx Power (dBm)",
            self.power_input
        )

        inspector_layout.addRow(
            apply_button
        )

        layout.addWidget(
            self.inspector_group
        )

        self.inspector_group.setEnabled(False)

        layout.addStretch()

        generate_button.clicked.connect(
            self.generate_topology
        )

        self.node_count.valueChanged.connect(

            lambda count:
            self.attacker_count.setMaximum(count - 2)
        )

        self.range_input.valueChanged.connect(
            self.topology.set_communication_range
        )

        apply_button.clicked.connect(
            self.apply_node_changes
        )

        return panel

    def generate_topology(self):

        count = self.node_count.value()

        attackers = self.attacker_count.value()

        rng = random.Random(
            self.seed_input.value()
        )

        malicious_ids = set(

            rng.sample(
                range(1, count - 1),
                attackers
            )
        )

        nodes = []

        for i in range(count):

            role = NodeRole.NORMAL

            if i == 0:

                role = NodeRole.SOURCE

            elif i == count - 1:

                role = NodeRole.DESTINATION

            elif i in malicious_ids:

                role = NodeRole.MALICIOUS

            node = NodeConfig(

                node_id=i,

                role=role,

                position=Position(

                    x=rng.uniform(25, 475),

                    y=rng.uniform(25, 475)
                )
            )

            nodes.append(node)

        self.topology.load_nodes(nodes)

    def load_demo(self):

        scenario = create_demo()

        self.topology.load_nodes(
            scenario.nodes
        )

    def update_inspector(self, node):

        self.selected_node = node

        self.inspector_group.setEnabled(
            node is not None
        )

        if node is None:

            self.id_label.setText("-")

            return

        self.id_label.setText(
            str(node.node_id)
        )

        index = self.role_input.findData(
            node.role.value
        )

        self.role_input.setCurrentIndex(index)

        self.x_input.setValue(
            node.position.x
        )

        self.y_input.setValue(
            node.position.y
        )

        self.power_input.setValue(
            node.tx_power_dbm
        )

    def apply_node_changes(self):

        item = self.topology.get_selected_node()

        if item is None:
            return

        role = NodeRole(
            self.role_input.currentData()
        )

        item.set_role(role)

        item.node.tx_power_dbm = (
            self.power_input.value()
        )

        item.setPos(
            self.x_input.value(),
            self.y_input.value()
        )

        self.topology.update_links()

        self.update_status()

    def update_status(self):

        nodes = self.topology.get_nodes()

        attackers = sum(

            node.role == NodeRole.MALICIOUS

            for node in nodes
        )

        links = len(
            self.topology.link_items
        )

        self.status_label.setText(

            f"Nodes: {len(nodes)}  |  "

            f"Links: {links}  |  "

            f"Malicious: {attackers}"
        )

        if self.selected_node is not None:

            self.update_inspector(
                self.selected_node
            )

    def build_scenario(self):

        nodes = self.topology.get_nodes()

        sources = [
            node.node_id
            for node in nodes
            if node.role == NodeRole.SOURCE
        ]

        destinations = [
            node.node_id
            for node in nodes
            if node.role == NodeRole.DESTINATION
        ]

        malicious = [
            node.node_id
            for node in nodes
            if node.role == NodeRole.MALICIOUS
        ]

        if len(sources) != 1:

            raise ValueError(
                "Select exactly one source node"
            )

        if len(destinations) != 1:

            raise ValueError(
                "Select exactly one destination node"
            )

        return ScenarioConfig(

            name="Custom MANET Scenario",

            nodes=nodes,

            attack=AttackConfig(

                attack_type=(
                    AttackType.GRAYHOLE
                    if malicious
                    else AttackType.NONE
                ),

                malicious_node_ids=malicious
            ),

            traffic=TrafficConfig(

                flows=[

                    TrafficFlow(

                        flow_id=0,

                        source_id=sources[0],

                        destination_id=destinations[0]
                    )
                ]
            )
        )

    def save_scenario(self):

        try:

            scenario = self.build_scenario()

            path, _ = QFileDialog.getSaveFileName(

                self,

                "Save Scenario",

                "scenarios/custom.json",

                "JSON Files (*.json)"
            )

            if path:

                ScenarioService.save(
                    scenario,
                    path
                )

                QMessageBox.information(

                    self,

                    "Success",

                    "Scenario saved successfully"
                )

        except Exception as error:

            QMessageBox.warning(

                self,

                "Invalid Scenario",

                str(error)
            )

    def load_scenario(self):

        path, _ = QFileDialog.getOpenFileName(

            self,

            "Load Scenario",

            "scenarios",

            "JSON Files (*.json)"
        )

        if not path:
            return

        try:

            scenario = ScenarioService.load(path)

            if (
                scenario.mobility.area_width_m != 500
                or scenario.mobility.area_height_m != 500
            ):

                raise ValueError(
                    "Editor currently supports "
                    "500 x 500 m scenarios only"
                )

            self.topology.load_nodes(
                scenario.nodes
            )

        except Exception as error:

            QMessageBox.warning(

                self,

                "Load Error",

                str(error)
            )