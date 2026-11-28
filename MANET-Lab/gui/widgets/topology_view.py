from PySide6.QtWidgets import (
    QGraphicsView,
    QGraphicsScene,
    QGraphicsLineItem
)

from PySide6.QtGui import (
    QColor,
    QPen,
    QPainter
)

from PySide6.QtCore import (
    Qt,
    QRectF,
    Signal
)

from core.models.node import (
    NodeConfig,
    Position,
    NodeRole
)

from gui.widgets.node_item import NodeItem

from simulators.mock.topology import TopologyEngine


class TopologyView(QGraphicsView):

    node_selected = Signal(object)
    topology_changed = Signal()

    def __init__(self, parent=None):

        super().__init__(parent)

        self.area_width = 500
        self.area_height = 500

        self.communication_range = 250

        self.node_items = {}
        self.link_items = []

        self.next_node_id = 0

        self.graphics_scene = QGraphicsScene(self)

        self.graphics_scene.setSceneRect(
            0,
            0,
            self.area_width,
            self.area_height
        )

        self.setScene(self.graphics_scene)

        self.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        self.setDragMode(
            QGraphicsView.DragMode.RubberBandDrag
        )

        self.setBackgroundBrush(
            QColor("#142131")
        )

        self.graphics_scene.selectionChanged.connect(
            self.handle_selection
        )

    def drawBackground(self, painter, rect):

        super().drawBackground(painter, rect)

        grid_size = 25

        painter.setPen(
            QPen(QColor("#25384D"), 0.5)
        )

        for x in range(
            0,
            self.area_width + 1,
            grid_size
        ):

            painter.drawLine(
                x, 0,
                x, self.area_height
            )

        for y in range(
            0,
            self.area_height + 1,
            grid_size
        ):

            painter.drawLine(
                0, y,
                self.area_width, y
            )

    def add_node(self, x=250, y=250):

        node = NodeConfig(

            node_id=self.next_node_id,

            position=Position(
                x=x,
                y=y
            )
        )

        self.add_node_config(node)

        self.update_links()

        self.topology_changed.emit()

    def add_node_config(self, node):

        if node.node_id in self.node_items:
            raise ValueError("Duplicate node ID")

        item = NodeItem(node)

        self.graphics_scene.addItem(item)

        self.node_items[node.node_id] = item

        item.on_moved = self.handle_node_moved

        self.next_node_id = max(
            self.next_node_id,
            node.node_id + 1
        )

    def handle_node_moved(self):

        self.update_links()

        self.topology_changed.emit()

    def handle_selection(self):

        selected = [
            item
            for item in self.graphics_scene.selectedItems()
            if isinstance(item, NodeItem)
        ]

        if len(selected) == 1:
            self.node_selected.emit(selected[0].node)

        else:
            self.node_selected.emit(None)

    def get_nodes(self):

        return [
            item.node.model_copy(deep=True)

            for item in self.node_items.values()
        ]

    def get_selected_node(self):

        for item in self.graphics_scene.selectedItems():

            if isinstance(item, NodeItem):
                return item

        return None

    def delete_selected_nodes(self):

        selected = [
            item
            for item in self.graphics_scene.selectedItems()
            if isinstance(item, NodeItem)
        ]

        for item in selected:

            del self.node_items[
                item.node.node_id
            ]

            self.graphics_scene.removeItem(item)

        self.update_links()

        self.topology_changed.emit()

    def clear_topology(self):

        self.node_items.clear()
        self.link_items.clear()

        self.graphics_scene.clear()

        self.next_node_id = 0

        self.topology_changed.emit()

    def load_nodes(self, nodes):

        self.clear_topology()

        for node in nodes:

            self.add_node_config(
                node.model_copy(deep=True)
            )

        self.update_links()

        self.topology_changed.emit()

    def set_communication_range(self, value):

        self.communication_range = value

        self.update_links()

        self.topology_changed.emit()

    def update_links(self):

        for item in self.link_items:
            self.graphics_scene.removeItem(item)

        self.link_items.clear()

        topology = TopologyEngine(
            self.get_nodes(),
            self.communication_range
        )

        for node_a, node_b in topology.get_links():

            item_a = self.node_items[node_a]
            item_b = self.node_items[node_b]

            line = QGraphicsLineItem(

                item_a.pos().x(),
                item_a.pos().y(),

                item_b.pos().x(),
                item_b.pos().y()
            )

            line.setPen(
                QPen(QColor("#557C9D"), 1.5)
            )

            line.setZValue(0)

            self.graphics_scene.addItem(line)

            self.link_items.append(line)

    def mouseDoubleClickEvent(self, event):

        if event.button() == Qt.MouseButton.LeftButton:

            position = self.mapToScene(
                event.position().toPoint()
            )

            if (
                self.graphics_scene.sceneRect()
                .contains(position)
                and
                self.itemAt(event.position().toPoint())
                is None
            ):

                self.add_node(
                    position.x(),
                    position.y()
                )

                return

        super().mouseDoubleClickEvent(event)

    def resizeEvent(self, event):

        super().resizeEvent(event)

        self.fitInView(

            self.graphics_scene.sceneRect().adjusted(
                -25, -25, 25, 25
            ),

            Qt.AspectRatioMode.KeepAspectRatio
        )