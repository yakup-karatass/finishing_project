"""Open campaign summaries and navigate to their raw results."""

import json
from pathlib import Path

import numpy as np
import pyqtgraph as pg
from pyqtgraph.exporters import ImageExporter
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QFileDialog, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from core.services.result_service import ResultService


def read_campaign_rows(path: Path):
    campaign = json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for outcome in campaign["scenario_status"]:
        name = outcome["scenario"]
        directory = path.parent / name
        if directory.resolve().parent != path.parent.resolve():
            raise ValueError("Invalid scenario path in campaign report")
        result_file = directory / "benchmark.json"
        if not result_file.is_file():
            rows.append({"scenario": name, "algorithm": "—", "status": f"Exit {outcome['exit_code']}",
                         "directory": path.parent})
            continue
        result = json.loads(result_file.read_text(encoding="utf-8"))
        for algorithm, summary in result["summary"].items():
            counts = (f"{summary['completed']} completed / {summary['failed']} failed"
                      f" / {summary.get('unsupported', 0)} unsupported")
            rows.append({"scenario": name, "algorithm": algorithm,
                         "status": counts,
                         "directory": directory, "metrics": summary["metrics"]})
    return rows


class CampaignResults(QWidget):
    COLUMNS = [
        ("pdr_percent", "PDR (%)"), ("average_delay_ms", "Delay (ms)"),
        ("goodput_kbps", "Goodput (kbps)"), ("route_loop_packets", "Loop packets"),
        ("ttl_drop_packets", "TTL drops"), ("energy_consumed_j", "Energy (J)"),
        ("energy_per_delivered_bit_j", "Energy / bit (J)"),
        ("background_packets_sent", "Background sent"),
        ("background_packets_received", "Background received"),
        ("mac_queue_peak_packets", "Peak MAC queue (packets)"),
        ("mac_queue_failed_enqueue_reports", "MAC enqueue failures"),
        ("mac_queue_expired_reports", "MAC expirations"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = []
        self.current_path = None
        layout = QVBoxLayout(self)
        bar = QHBoxLayout()
        for label, action in (("Latest campaign", self.refresh), ("Open campaign JSON", self.choose),
                              ("Open selected folder", self.open_selected)):
            button = QPushButton(label)
            button.clicked.connect(action)
            bar.addWidget(button)
        bar.addStretch()
        layout.addLayout(bar)
        self.table = QTableWidget()
        headers = ["Scenario", "Algorithm", "Runs", *(title for _, title in self.COLUMNS)]
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.itemSelectionChanged.connect(self.update_plot)
        layout.addWidget(self.table)
        plot_bar = QHBoxLayout()
        self.metric = QComboBox()
        for key, label in self.COLUMNS:
            self.metric.addItem(label, key)
        self.metric.currentIndexChanged.connect(self.update_plot)
        plot_bar.addWidget(QLabel("Compare selected scenario"))
        plot_bar.addWidget(self.metric)
        plot_bar.addStretch()
        self.export_button = QPushButton("Export plot PNG")
        self.export_button.clicked.connect(self.export_plot)
        self.export_button.setEnabled(False)
        plot_bar.addWidget(self.export_button)
        layout.addLayout(plot_bar)
        self.plot = pg.PlotWidget()
        self.plot.setMinimumHeight(180)
        self.plot.showGrid(y=True, alpha=0.2)
        layout.addWidget(self.plot)
        self.status = QLabel()
        layout.addWidget(self.status)

    def refresh(self):
        files = list(ResultService.results_root().glob("*/campaign.json"))
        if files:
            self.load(max(files, key=lambda path: path.stat().st_mtime))
        else:
            self.status.setText("No saved campaigns. Open a campaign JSON or run one from Benchmark.")

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open campaign report", str(ResultService.results_root()), "Campaign JSON (*.json)"
        )
        if path:
            self.load(Path(path))

    def load(self, path):
        try:
            rows = read_campaign_rows(path)
        except (OSError, TypeError, KeyError, ValueError) as error:
            self.status.setText(f"Could not open campaign: {error}")
            return
        self.rows = rows
        self.current_path = path
        self.table.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            values = [row["scenario"], row["algorithm"], row["status"]]
            for metric, _ in self.COLUMNS:
                value = row.get("metrics", {}).get(metric, {}).get("mean")
                values.append("—" if value is None else f"{value:.4g}")
            for column, value in enumerate(values):
                self.table.setItem(row_index, column, QTableWidgetItem(value))
        self.table.resizeColumnsToContents()
        self.status.setText(f"{path.parent.name} · bars show per-seed means and sample standard deviations")
        if rows:
            self.table.setCurrentCell(0, 0)
        self.update_plot()

    def update_plot(self, *_):
        if not hasattr(self, "plot"):
            return
        self.plot.clear()
        self.export_button.setEnabled(False)
        selected = self.table.currentRow()
        if not 0 <= selected < len(self.rows):
            self.plot.getAxis("bottom").setTicks([])
            return
        scenario = self.rows[selected]["scenario"]
        metric = self.metric.currentData()
        entries = []
        for row in self.rows:
            summary = row.get("metrics", {}).get(metric, {})
            if row["scenario"] == scenario and summary.get("mean") is not None:
                entries.append((row["algorithm"], summary["mean"], summary.get("sample_sd")))
        self.plot.setTitle(scenario)
        self.plot.setLabel("left", self.metric.currentText())
        self.plot.getAxis("bottom").setTicks([[(i, label) for i, (label, _, _) in enumerate(entries)]])
        if not entries:
            return
        self.plot.addItem(pg.BarGraphItem(x=list(range(len(entries))), width=0.65,
                                         height=[value for _, value, _ in entries], brush="#60a5fa"))
        for index, (_, value, spread) in enumerate(entries):
            if spread is not None:
                self.plot.addItem(pg.ErrorBarItem(x=np.array([index]), y=np.array([value]),
                                                 height=2 * spread, beam=0.2))
        self.export_button.setEnabled(True)

    def export_plot(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export comparison plot", "comparison.png", "PNG (*.png)")
        if path:
            target = Path(path)
            if not target.suffix:
                target = target.with_suffix(".png")
            try:
                ImageExporter(self.plot.getPlotItem()).export(str(target))
            except (OSError, RuntimeError, ValueError) as error:
                self.status.setText(f"Could not export the plot: {error}")

    def open_selected(self):
        row = self.table.currentRow()
        if 0 <= row < len(self.rows):
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.rows[row]["directory"])))
