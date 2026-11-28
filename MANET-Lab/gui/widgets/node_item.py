from PySide6.QtWidgets import (
    QGraphicsEllipseItem,
    QGraphicsItem,
    QGraphicsSimpleTextItem
)

from PySide6.QtGui import (
    QColor,
    QBrush,
    QPen
)

from core.models.node import NodeConfig, NodeRole


class NodeItem(QGraphicsEllipseItem):

    COLORS = {
        NodeRole.NORMAL: "#438ACC",
        NodeRole.SOURCE: "#26966B",
        NodeRole.DESTINATION: "#D4AF50",
        NodeRole.MALICIOUS: "#D65454"
    }

    def __init__(self, node: NodeConfig):

        radius = 15

        super().__init__(
            -radius,
            -radius,
            radius * 2,
            radius * 2
        )

        self.node = node
        self.on_moved = None

        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            |
            QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
            |
            QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )

        self.setZValue(10)

        self.setPen(
            QPen(QColor("#CBD5E1"), 1.5)
        )

        self.label = QGraphicsSimpleTextItem(
            f"N{node.node_id}",
            self
        )

        self.label.setBrush(
            QBrush(QColor("#FFFFFF"))
        )

        rect = self.label.boundingRect()

        self.label.setPos(
            -rect.width() / 2,
            -rect.height() / 2
        )

        self.refresh_color()

        self.setPos(
            node.position.x,
            node.position.y
        )

    def refresh_color(self):

        color = self.COLORS.get(
            self.node.role,
            "#438ACC"
        )

        self.setBrush(
            QBrush(QColor(color))
        )

    def set_role(self, role: NodeRole):

        self.node.role = role

        self.refresh_color()

    def itemChange(self, change, value):

        if change == (
            QGraphicsItem.GraphicsItemChange.ItemPositionChange
        ):

            scene = self.scene()

            if scene is not None:

                rect = scene.sceneRect()

                value.setX(
                    max(
                        rect.left(),
                        min(value.x(), rect.right())
                    )
                )

                value.setY(
                    max(
                        rect.top(),
                        min(value.y(), rect.bottom())
                    )
                )

        if change == (
            QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged
        ):

            self.node.position.x = self.pos().x()
            self.node.position.y = self.pos().y()

            if self.on_moved is not None:
                self.on_moved()

        return super().itemChange(change, value)