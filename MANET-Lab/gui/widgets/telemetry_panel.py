from PySide6.QtCore import (
    Slot
)

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView
)
from simulators.ns3.forwarding_trust import ForwardingEvidence
from simulators.ns3.link_stability import estimate_link_stability


class TelemetryPanel(QWidget):

    def __init__(self, parent=None):

        super().__init__(parent)

        self._snapshot = {}

        self.setup_ui()


    def setup_ui(self):

        layout = QVBoxLayout(self)

        title = QLabel(
            "Network Telemetry"
        )

        layout.addWidget(title)


        selector = QHBoxLayout()

        selector.addWidget(
            QLabel("Inspect Node")
        )

        self.node_selector = QComboBox()

        selector.addWidget(
            self.node_selector,
            1
        )

        layout.addLayout(selector)


        # Node statistics

        group = QGroupBox(
            "Node Inspector"
        )

        form = QFormLayout(group)

        self.values = {}

        fields = [

            ("role", "Role"),
            ("speed", "Speed (m/s)"),
            ("velocity", "Velocity (m/s)"),
            ("attack", "Experiment attack"),
            ("routes", "Routes: destination → next hop"),

            ("queue", "Queue"),
            ("queue_peak", "Peak MAC queue"),
            ("queue_enqueue_failures", "MAC enqueue failures"),
            ("queue_expired", "MAC queue expirations"),

            ("tx", "MAC TX"),

            ("rx", "MAC RX"),

            ("acked", "MAC ACK"),

            ("dropped", "MAC Drop"),

            ("hello_tx", "HELLO TX"),

            ("hello_rx", "HELLO RX"),

            ("neighbors", "Neighbors"),

            ("hello_bytes", "HELLO Payload Bytes")
        ]

        for key, label in fields:

            value = QLabel("N/A")
            value.setWordWrap(True)

            self.values[key] = value

            form.addRow(label, value)

        layout.addWidget(group)


        # Neighbor table

        layout.addWidget(
            QLabel("Local Neighbor Table")
        )

        self.table = QTableWidget()

        self.table.setColumnCount(14)

        self.table.setHorizontalHeaderLabels([

            "Node",

            "RSSI",

            "SINR",

            "PRR IN",

            "PRR OUT",

            "ETX",

            "Queue", "Trust", "Trust confidence", "Trust age (s)", "Forwarding observations",
            "Stability", "Stability confidence", "Stability age (s)"
        ])

        self.table.setEditTriggers(

            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.table.setSelectionBehavior(

            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.table.horizontalHeader().setSectionResizeMode(

            QHeaderView.ResizeMode.ResizeToContents
        )

        self.table.verticalHeader().setVisible(
            False
        )

        layout.addWidget(
            self.table,
            1
        )


        self.overhead_label = QLabel(
            "Discovery overhead: N/A"
        )

        self.overhead_label.setWordWrap(True)

        layout.addWidget(
            self.overhead_label
        )

        self.node_selector.currentIndexChanged.connect(
            self.refresh_node
        )


    @staticmethod
    def format_value(
        value,
        digits=2
    ):

        if value is None:

            return "N/A"

        if isinstance(value, float):

            return f"{value:.{digits}f}"

        return str(value)


    def reset(self):

        self._snapshot = {}

        self.node_selector.blockSignals(True)

        self.node_selector.clear()

        self.node_selector.blockSignals(False)

        for label in self.values.values():

            label.setText("N/A")

        self.table.setRowCount(0)

        self.overhead_label.setText(
            "Discovery overhead: N/A"
        )


    @Slot(object)
    def update_snapshot(self, snapshot):

        self._snapshot = snapshot

        nodes = snapshot.get(
            "nodes",
            []
        )

        selected = self.node_selector.currentData()

        old_ids = [

            self.node_selector.itemData(index)

            for index in range(
                self.node_selector.count()
            )
        ]

        new_ids = sorted([

            node["node_id"]

            for node in nodes
        ])

        if old_ids != new_ids:

            self.node_selector.blockSignals(True)

            self.node_selector.clear()

            for node_id in new_ids:

                self.node_selector.addItem(

                    f"Node {node_id}",

                    node_id
                )

            if selected in new_ids:

                self.node_selector.setCurrentIndex(
                    new_ids.index(selected)
                )

            self.node_selector.blockSignals(False)

        overhead = snapshot.get(
            "discovery_overhead",
            {}
        )

        self.overhead_label.setText(

            "HELLO packets: "

            f"{overhead.get('hello_packets_sent', 'N/A')}"

            " | Payload bytes: "

            f"{overhead.get('hello_payload_bytes_sent', 'N/A')}"
        )

        self.refresh_node()


    def select_node(self, node_id):

        index = self.node_selector.findData(
            node_id
        )

        if index >= 0:

            self.node_selector.setCurrentIndex(
                index
            )


    def refresh_node(self, *_):

        node_id = self.node_selector.currentData()

        if node_id is None:
            for label in self.values.values():
                label.setText("N/A")
            self.table.setRowCount(0)
            return

        snapshot = self._snapshot

        node = next(

            (

                node

                for node in snapshot.get(
                    "nodes",
                    []
                )

                if node["node_id"] == node_id
            ),

            {}
        )

        stats = node.get(
            "telemetry"
        ) or {}

        discovery = node.get(
            "discovery"
        ) or {}
        now = snapshot.get("simulation_time_s", 0.0)
        attacker = next((entry for entry in (snapshot.get("security") or {}).get("nodes", [])
                         if entry["node_id"] == node_id), None)
        table = next((entry for entry in snapshot.get("routing_tables", [])
                      if entry["node_id"] == node_id), None)
        routes = None if table is None else ", ".join(
            f"N{route['destination_id']} → N{route['next_hop_id']}"
            for route in table.get("routes", [])
        ) or "No installed routes"
        velocity = tuple(node.get(f"velocity_{axis}") for axis in "xyz")

        display = {

            "role": node.get("role"),
            "speed": node.get("speed_mps"),
            "velocity": None if None in velocity else ", ".join(f"{v:.2f}" for v in velocity),
            "attack": None if attacker is None else (
                f"{'Active' if attacker['active'] else 'Inactive'} · "
                f"{attacker['dropped_packets']} drops"
            ),
            "routes": routes,

            "queue": node.get("queue_length") if stats.get("queue_capacity_packets") is None
            else f"{node.get('queue_length')} / {stats['queue_capacity_packets']} packets",
            "queue_peak": stats.get("queue_peak_packets"),
            "queue_enqueue_failures": stats.get("queue_failed_enqueue_reports"),
            "queue_expired": stats.get("queue_expired_reports"),

            "tx": stats.get("mac_tx"),

            "rx": stats.get("mac_rx"),

            "acked": stats.get("acked_mpdu"),

            "dropped": stats.get("dropped_mpdu"),

            "hello_tx": discovery.get(
                "hello_sent"
            ),

            "hello_rx": discovery.get(
                "hello_received"
            ),

            "neighbors": discovery.get(
                "neighbor_count"
            ),

            "hello_bytes": discovery.get(
                "hello_bytes_sent"
            )
        }

        for key, value in display.items():

            self.values[key].setText(
                self.format_value(value)
            )

        incoming = {

            link["source"]: link

            for link in snapshot.get(
                "link_quality",
                []
            )

            if link["target"] == node_id
        }

        table = next((entry for entry in snapshot.get("neighbor_tables", [])
                      if entry["node_id"] == node_id), discovery)
        neighbors = [entry for entry in table.get("neighbors", [])
                     if entry.get("active", True)]
        evidence = {
            entry["neighbor_id"]: ForwardingEvidence.model_validate(entry)
            for entry in snapshot.get("forwarding_evidence", [])
            if entry["observer_id"] == node_id
        }

        self.table.setRowCount(
            len(neighbors)
        )

        for row, neighbor in enumerate(
            neighbors
        ):

            neighbor_id = neighbor["node_id"]

            signal = incoming.get(
                neighbor_id,
                {}
            )
            stability = estimate_link_stability(neighbor, signal, now)
            samples = evidence.get(neighbor_id)
            trust, trust_confidence = samples.estimate(
                neighbor.get("incoming_prr"), neighbor.get("age_s")
            ) if samples else (None, None)

            signal_age = signal.get(
                "age_s"
            )

            if (
                signal_age is None
                or signal_age > 3.5
            ):

                signal = {}

            values = [

                f"N{neighbor_id}",

                signal.get("rssi_dbm"),

                signal.get("sinr_db"),

                neighbor.get("incoming_prr"),

                neighbor.get("outgoing_prr"),

                neighbor.get("etx"),

                neighbor.get(
                    "reported_queue_length"
                ),
                trust,
                trust_confidence,
                samples.age_s if samples else None,
                samples.overheard + samples.unobserved if samples else None,
                stability.score if stability else None,
                stability.confidence if stability else None,
                stability.measurement_age_s if stability else None,
            ]

            for col, value in enumerate(
                values
            ):

                item = QTableWidgetItem(
                    self.format_value(value)
                )

                self.table.setItem(
                    row,
                    col,
                    item
                )
