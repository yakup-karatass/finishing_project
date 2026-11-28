from PySide6.QtWidgets import (
    QWidget,
    QGridLayout,
    QVBoxLayout,
    QFrame,
    QLabel
)


class MetricsPanel(QWidget):

    def __init__(self, parent=None):

        super().__init__(parent)

        self.values = {}

        layout = QGridLayout(self)

        layout.setContentsMargins(0, 0, 0, 0)

        metrics = [

            ("pdr", "Packet Delivery Ratio"),

            ("goodput", "Goodput"),

            ("delay", "Average Delay"),

            ("sent", "Packets Sent"),

            ("received", "Packets Received"),

            ("dropped", "Packets Dropped")
        ]

        for index, (key, title) in enumerate(metrics):

            card = self.create_metric_card(
                key,
                title
            )

            layout.addWidget(

                card,

                index // 3,

                index % 3
            )

        self.reset()

    def create_metric_card(self, key, title):

        card = QFrame()

        card.setObjectName("metricCard")

        layout = QVBoxLayout(card)

        title_label = QLabel(title)

        title_label.setObjectName(
            "metricTitle"
        )

        value_label = QLabel("--")

        value_label.setObjectName(
            "metricValue"
        )

        layout.addWidget(title_label)

        layout.addWidget(value_label)

        self.values[key] = value_label

        return card

    def reset(self):

        for label in self.values.values():

            label.setText("--")

    @staticmethod
    def format_value(value, unit):

        if value is None:
            return "--"

        return f"{value:.2f} {unit}"

    def update_metrics(self, metrics):

        self.values["pdr"].setText(

            self.format_value(
                metrics.pdr_percent,
                "%"
            )
        )

        self.values["goodput"].setText(

            self.format_value(
                metrics.goodput_kbps,
                "kbps"
            )
        )

        self.values["delay"].setText(

            self.format_value(
                metrics.average_delay_ms,
                "ms"
            )
        )

        self.values["sent"].setText(
            str(metrics.packets_sent)
        )

        self.values["received"].setText(
            str(metrics.packets_received)
        )

        self.values["dropped"].setText(
            str(metrics.packets_dropped)
        )