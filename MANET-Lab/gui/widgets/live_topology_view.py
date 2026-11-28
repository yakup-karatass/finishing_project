import math

from collections import deque

from PySide6.QtCore import (
    Qt,
    QTimer,
    Slot,
    Signal,
    QPointF
)

from PySide6.QtGui import (
    QColor,
    QPen,
    QBrush,
    QPainter,
    QPolygonF
)

from PySide6.QtWidgets import (
    QGraphicsView,
    QGraphicsScene
)


class LiveTopologyView(QGraphicsView):

    node_selected = Signal(int)

    COLORS = {

        "normal": "#438ACC",

        "source": "#26966B",

        "destination": "#D4AF50",

        "malicious": "#D65454"
    }

    EVENT_WINDOW_S = 0.75


    def __init__(self, parent=None):

        super().__init__(parent)

        self.graphics_scene = QGraphicsScene(
            self
        )

        self.graphics_scene.setSceneRect(

            0,
            0,
            500,
            500
        )

        self.setScene(
            self.graphics_scene
        )

        self.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        self.setBackgroundBrush(
            QColor("#142131")
        )

        self.setTransformationAnchor(

            QGraphicsView.ViewportAnchor.AnchorUnderMouse
        )

        self._timer = QTimer(self)

        self._timer.setSingleShot(True)

        self._timer.setInterval(80)

        self._timer.timeout.connect(
            self._render
        )

        self._selected_node = None

        self.reset_stream()


    def reset_stream(self):

        self._timer.stop()

        self._snapshot = {}

        self._recent = deque()
        self._active_pairs = set()
        self._lost_pairs = {}

        self._last_time = None

        self._frames = 0

        self._event_count = 0

        self._omitted = 0

        self.graphics_scene.clear()


    @Slot(object)
    def update_snapshot(self, snapshot):

        if not isinstance(snapshot, dict):

            return

        time = float(

            snapshot.get(
                "simulation_time_s",
                0.0
            )
        )

        if (

            self._last_time is not None

            and

            time < self._last_time - 1e-9
        ):

            self.reset_stream()

        self._last_time = time

        pairs = {
            tuple(sorted((table["node_id"], neighbor["node_id"])))
            for table in snapshot.get("neighbor_tables", [])
            for neighbor in table.get("neighbors", [])
            if neighbor.get("active", True)
        }
        self._lost_pairs.update(dict.fromkeys(self._active_pairs - pairs, time))
        self._lost_pairs = {
            pair: lost_at for pair, lost_at in self._lost_pairs.items()
            if pair not in pairs and time - lost_at < self.EVENT_WINDOW_S
        }
        self._active_pairs = pairs
        self._snapshot = snapshot

        self._frames += 1

        events = snapshot.get(
            "transmissions",
            []
        )

        self._event_count += len(events)

        self._omitted += snapshot.get(
            "omitted_transmission_events",
            0
        )

        for event in events:

            event_time = float(

                event.get(

                    "simulation_time_s",

                    time
                )
            )

            self._recent.append(

                (
                    event_time,
                    event
                )
            )

        self._recent = deque(

            (t, event)

            for t, event in self._recent

            if t >= time - self.EVENT_WINDOW_S
        )

        while len(self._recent) > 10000:

            self._recent.popleft()

        if not self._timer.isActive():

            self._timer.start()


    def _arrow(self, a, b, color):

        x = a["x"]

        y = a["y"]

        dx = b["x"] - x

        dy = b["y"] - y

        length = math.hypot(dx, dy)

        if length < 32:

            return

        ux = dx / length

        uy = dy / length

        x -= uy * 3

        y += ux * 3

        tip = QPointF(

            x + ux * (length - 17),

            y + uy * (length - 17)
        )

        start = QPointF(

            x + ux * 16,

            y + uy * 16
        )

        line = self.graphics_scene.addLine(

            start.x(),

            start.y(),

            tip.x(),

            tip.y(),

            QPen(QColor(color), 3)
        )

        line.setZValue(5)

        base = tip - QPointF(

            ux * 9,

            uy * 9
        )

        triangle = QPolygonF([

            tip,

            base + QPointF(
                -uy * 4,
                ux * 4
            ),

            base + QPointF(
                uy * 4,
                -ux * 4
            )
        ])

        arrow = self.graphics_scene.addPolygon(

            triangle,

            QPen(QColor(color)),

            QBrush(QColor(color))
        )

        arrow.setZValue(6)


    def _render(self):

        scene = self.graphics_scene

        snapshot = self._snapshot

        scene.clear()

        nodes = {

            node["node_id"]: node

            for node in snapshot.get(
                "nodes",
                []
            )
        }


        # Grid
        mobility = snapshot.get("mobility") or {}
        width = mobility.get("area_width_m", 500)
        height = mobility.get("area_height_m", 500)
        bounds = scene.sceneRect()
        if (bounds.width(), bounds.height()) != (width, height):
            scene.setSceneRect(0, 0, width, height)
            self.fitInView(scene.sceneRect().adjusted(-35, -40, 35, 35),
                           Qt.AspectRatioMode.KeepAspectRatio)

        grid_pen = QPen(

            QColor("#25384D"),

            0.5
        )

        step = max(25, int(max(width, height) / 25))
        for value in range(0, int(width) + 1, step):

            scene.addLine(

                value,
                0,
                value,
                height,
                grid_pen
            )

        for value in range(0, int(height) + 1, step):
            scene.addLine(

                0,
                value,
                width,
                value,
                grid_pen
            )


        # Geometric candidate connections

        candidate_pen = QPen(

            QColor("#52677E"),

            1.0
        )

        candidate_pen.setStyle(
            Qt.PenStyle.DashLine
        )

        for source, target in snapshot.get(
            "links",
            []
        ):

            if (

                source not in nodes

                or target not in nodes
            ):

                continue

            a = nodes[source]

            b = nodes[target]

            scene.addLine(

                a["x"],
                a["y"],

                b["x"],
                b["y"],

                candidate_pen
            )


        # Measured neighbor connections
        lost_pen = QPen(QColor("#F59E0B"), 2, Qt.PenStyle.DotLine)
        for first, second in self._lost_pairs:
            if first in nodes and second in nodes:
                a, b = nodes[first], nodes[second]
                scene.addLine(a["x"], a["y"], b["x"], b["y"], lost_pen)

        discovered = set()

        for table in snapshot.get(
            "neighbor_tables",
            []
        ):

            receiver = table["node_id"]

            for neighbor in table.get(
                "neighbors",
                []
            ):

                if not neighbor.get(
                    "active",
                    True
                ):

                    continue

                sender = neighbor["node_id"]

                discovered.add(
                    (sender, receiver)
                )

        pairs = {

            tuple(sorted(pair))

            for pair in discovered
        }

        for a_id, b_id in pairs:

            if (

                a_id not in nodes

                or b_id not in nodes
            ):

                continue

            a = nodes[a_id]

            b = nodes[b_id]

            bidirectional = (

                (a_id, b_id) in discovered

                and

                (b_id, a_id) in discovered
            )

            color = (

                "#4AA5C9"

                if bidirectional

                else "#C59A55"
            )

            scene.addLine(

                a["x"],
                a["y"],

                b["x"],
                b["y"],

                QPen(QColor(color), 2)
            )


        # Recent packet transmissions

        states = {}

        for _, event in self._recent:

            key = (

                event["source"],

                event["target"]
            )

            states.setdefault(

                key,

                set()
            ).add(
                event["success"]
            )

        for (source, target), outcomes in states.items():

            if (

                source not in nodes

                or target not in nodes
            ):

                continue

            if len(outcomes) > 1:

                color = "#D4AF50"

            elif True in outcomes:

                color = "#35D399"

            else:

                color = "#EF5350"

            self._arrow(

                nodes[source],

                nodes[target],

                color
            )


        # Nodes
        security = snapshot.get("security") or {}
        active_attackers = {entry["node_id"] for entry in security.get("nodes", [])
                            if entry["active"]}

        for node_id, node in nodes.items():

            x = node["x"]

            y = node["y"]

            color = self.COLORS.get(

                node.get("role"),

                "#438ACC"
            )

            border = (

                "#FFFFFF"

                if node_id == self._selected_node

                else "#CBD5E1"
            )

            border_width = (

                3

                if node_id == self._selected_node

                else 1.5
            )
            if node_id in active_attackers:
                border = "#FFAC38"
                border_width = 4

            item = scene.addEllipse(

                x - 15,

                y - 15,

                30,

                30,

                QPen(

                    QColor(border),

                    border_width
                ),

                QBrush(QColor(color))
            )

            item.setData(
                0,
                node_id
            )

            item.setZValue(10)

            item.setToolTip(
                f"Node {node_id}" + (" · attack active" if node_id in active_attackers else "")
            )

            label = scene.addSimpleText(
                f"N{node_id}"
            )

            label.setBrush(
                QBrush(QColor("#FFFFFF"))
            )

            label.setPos(

                x - label.boundingRect().width() / 2,

                y - label.boundingRect().height() / 2
            )

            label.setData(
                0,
                node_id
            )

            label.setZValue(11)

            queue = node.get(
                "queue_length"
            )

            discovery = node.get(
                "discovery"
            ) or {}

            text = (

                f"Q: {queue if queue is not None else 'N/A'}"
            )

            if discovery:

                text += (

                    f" | NB: "

                    f"{discovery.get('neighbor_count', 0)}"
                )

            queue_label = scene.addSimpleText(
                text
            )

            queue_label.setBrush(
                QBrush(QColor("#B8C7D9"))
            )

            queue_label.setPos(

                x - queue_label.boundingRect().width() / 2,

                y + 18
            )

            queue_label.setData(
                0,
                node_id
            )

            queue_label.setZValue(11)


        # Diagnostics

        text = (

            f"t={self._last_time or 0:.2f} s"

            f" | frames={self._frames}"

            f" | events={self._event_count}\n"

            f"PHY links={len(snapshot.get('link_quality', []))}"

            f" | HELLO links={len(discovered)}"

            f" | omitted={self._omitted}"
        )

        info = scene.addSimpleText(
            text + (f"\n{security['attack_type']}: {'active' if security['active'] else 'inactive'}"
                    if security.get("attack_type", "none") != "none" else "")
        )

        info.setBrush(
            QBrush(QColor("#E2E8F0"))
        )

        info.setPos(
            0,
            -30
        )

        info.setZValue(20)


    def mousePressEvent(self, event):

        if (
            event.button()
            == Qt.MouseButton.LeftButton
        ):

            item = self.itemAt(
                event.position().toPoint()
            )

            if item is not None:

                node_id = item.data(0)

                if isinstance(node_id, int):

                    self._selected_node = (
                        node_id
                    )

                    self.node_selected.emit(
                        node_id
                    )

                    self._render()

        super().mousePressEvent(event)


    def wheelEvent(self, event):

        factor = (

            1.15

            if event.angleDelta().y() > 0

            else 1 / 1.15
        )

        self.scale(

            factor,

            factor
        )


    def resizeEvent(self, event):

        super().resizeEvent(event)

        self.fitInView(

            self.graphics_scene.sceneRect().adjusted(

                -35,

                -40,

                35,

                35
            ),

            Qt.AspectRatioMode.KeepAspectRatio
        )
