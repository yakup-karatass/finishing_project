import pyqtgraph as pg

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QTabWidget
)


class ChartsPanel(QWidget):

    def __init__(self, parent=None):

        super().__init__(parent)

        self.times = []
        self.pdr_values = []
        self.goodput_values = []
        self.delay_values = []

        layout = QVBoxLayout(self)

        layout.setContentsMargins(0, 0, 0, 0)

        self.tabs = QTabWidget()

        self.pdr_plot, self.pdr_curve = (
            self.create_plot(
                title="Packet Delivery Ratio",
                unit="%",
                color="#35D399"
            )
        )

        self.goodput_plot, self.goodput_curve = (
            self.create_plot(
                title="Goodput",
                unit="kbps",
                color="#60A5FA"
            )
        )

        self.delay_plot, self.delay_curve = (
            self.create_plot(
                title="Average Delay",
                unit="ms",
                color="#FBBF24"
            )
        )

        self.pdr_plot.setYRange(0, 100, padding=0)

        self.tabs.addTab(self.pdr_plot, "PDR")

        self.tabs.addTab(
            self.goodput_plot,
            "Goodput"
        )

        self.tabs.addTab(
            self.delay_plot,
            "Delay"
        )

        layout.addWidget(self.tabs)

    def create_plot(self, title, unit, color):

        plot = pg.PlotWidget()

        plot.setBackground("#142131")

        plot.setTitle(title, color="#E2E8F0")

        plot.setLabel(
            "bottom",
            "Simulation Time",
            units="s"
        )

        plot.setLabel(
            "left",
            title,
            units=unit
        )

        plot.showGrid(
            x=True,
            y=True,
            alpha=0.2
        )

        plot.setMenuEnabled(False)

        plot.getAxis("left").setTextPen(
            "#B8C7D9"
        )

        plot.getAxis("bottom").setTextPen(
            "#B8C7D9"
        )

        curve = plot.plot(

            [],

            [],

            pen=pg.mkPen(
                color=color,
                width=2
            )
        )

        return plot, curve

    def reset(self):

        self.times.clear()

        self.pdr_values.clear()

        self.goodput_values.clear()

        self.delay_values.clear()

        self.pdr_curve.setData([], [])
        self.goodput_curve.setData([], [])
        self.delay_curve.setData([], [])

    def update_metrics(self, metrics):

        time_s = metrics.simulation_time_s

        if self.times and time_s <= self.times[-1]:
            return

        self.times.append(time_s)

        self.pdr_values.append(

            metrics.pdr_percent

            if metrics.pdr_percent is not None

            else float("nan")
        )

        self.goodput_values.append(

            metrics.goodput_kbps

            if metrics.goodput_kbps is not None

            else float("nan")
        )

        self.delay_values.append(

            metrics.average_delay_ms

            if metrics.average_delay_ms is not None

            else float("nan")
        )

        self.pdr_curve.setData(
            self.times,
            self.pdr_values
        )

        self.goodput_curve.setData(
            self.times,
            self.goodput_values
        )

        self.delay_curve.setData(
            self.times,
            self.delay_values
        )