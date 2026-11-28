"""Workspace status, algorithm entry points, and local path settings."""

from os import environ
from pathlib import Path

from PySide6.QtCore import QSettings, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QPushButton, QVBoxLayout, QWidget,
)

from core.services.algorithm_factory import AlgorithmFactory
from core.services.result_service import ResultService
from simulators.ns3.simulator import NS3Simulator


PROJECT = Path(__file__).resolve().parents[2]
PATH_SETTINGS = ("MANET_NS3_PATH", "MANET_RESULTS_PATH")


def workspace_settings():
    return QSettings("MANET-Lab", "Research Workbench")


def load_path_settings():
    settings = workspace_settings()
    for key in PATH_SETTINGS:
        value = settings.value(key, "", type=str)
        if value:
            environ.setdefault(key, value)


def heading(layout, name):
    label = QLabel(name)
    label.setObjectName("pageTitle")
    layout.addWidget(label)


class DashboardPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        heading(layout, "Dashboard")
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.experiments = QListWidget()
        layout.addWidget(self.experiments)
        self.refresh()

    def refresh(self):
        simulator = NS3Simulator()
        root = ResultService.results_root()
        availability = "available" if simulator.executable.is_file() else "build required"
        self.status.setText(f"ns-3 executable: {availability}\nResults: {root}")
        self.experiments.clear()
        for entry in ResultService.list_experiments()[:10]:
            meta, summary = entry["metadata"], entry["summary"]
            pdr = summary.get("pdr_percent")
            display = "unknown" if pdr is None else f"{pdr:.1f}%"
            self.experiments.addItem(f"{meta['algorithm']} · {meta['simulator']} · PDR {display}")
        for path in sorted(root.glob("campaign_*/campaign.json"), reverse=True)[:5]:
            self.experiments.addItem(f"Benchmark campaign · {path.parent.name}")
        if not self.experiments.count():
            self.experiments.addItem("No saved experiments in this results folder.")


class AlgorithmsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        heading(layout, "Algorithms")
        self.backend = QComboBox()
        self.backend.addItem("ns-3", "ns3")
        self.backend.addItem("Mock", "mock")
        self.backend.currentIndexChanged.connect(self.refresh)
        layout.addWidget(self.backend)
        self.algorithms = QListWidget()
        layout.addWidget(self.algorithms)
        instructions = QLabel(
            "Team policies can implement BaseAlgorithm and run through the benchmark plug-in entry point."
        )
        instructions.setWordWrap(True)
        layout.addWidget(instructions)
        button = QPushButton("Open plug-in guide")
        button.clicked.connect(lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(PROJECT / "docs/ALGORITHM_BENCHMARK.md"))))
        layout.addWidget(button)
        self.refresh()

    def refresh(self, *_):
        self.algorithms.clear()
        for label, key in AlgorithmFactory.get_supported_algorithms(self.backend.currentData()):
            self.algorithms.addItem(f"{label}   ({key})")


class SettingsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        heading(layout, "Settings")
        form = QFormLayout()
        self.fields = {}
        for key, label in zip(PATH_SETTINGS, ("ns-3 directory", "Results directory"), strict=True):
            row = QHBoxLayout()
            field = QLineEdit(environ.get(key, ""))
            field.setPlaceholderText("Default")
            self.fields[key] = field
            browse = QPushButton("Browse")
            browse.clicked.connect(lambda _=False, entry=field: self.browse(entry))
            row.addWidget(field)
            row.addWidget(browse)
            form.addRow(label, row)
        layout.addLayout(form)
        button = QPushButton("Apply paths")
        button.clicked.connect(self.apply)
        layout.addWidget(button)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        layout.addStretch()

    def browse(self, field):
        selection = QFileDialog.getExistingDirectory(self, "Choose directory", field.text())
        if selection:
            field.setText(selection)

    def apply(self):
        paths = {key: field.text().strip() for key, field in self.fields.items()}
        for key, raw in paths.items():
            if raw:
                path = Path(raw).expanduser()
                if not path.is_dir():
                    self.status.setText(f"Directory does not exist: {path}")
                    return
                paths[key] = str(path.resolve())
        settings = workspace_settings()
        for key, value in paths.items():
            if value:
                settings.setValue(key, value)
                environ[key] = value
            else:
                settings.remove(key)
                environ.pop(key, None)
        self.status.setText("Paths saved for new simulations and benchmark runs.")
