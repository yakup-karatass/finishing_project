"""Start a benchmark campaign without blocking the Qt event loop."""

from datetime import datetime, timezone
from codecs import getincrementaldecoder
import json
from pathlib import Path
import re
import sys
from uuid import uuid4

from PySide6.QtCore import QProcess, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QProgressBar, QPushButton, QSpinBox,
    QVBoxLayout, QWidget,
)

from core.services.result_service import ResultService
from run_benchmark_campaign import Campaign


PROJECT = Path(__file__).resolve().parents[2]


class BenchmarkPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        title = QLabel("Benchmark")
        title.setObjectName("pageTitle")
        layout.addWidget(title)

        manifest_row = QHBoxLayout()
        manifest_row.addWidget(QLabel("Campaign"))
        self.manifest_label = QLabel()
        self.manifest_label.setWordWrap(True)
        manifest_row.addWidget(self.manifest_label, 1)
        self.choose = QPushButton("Choose JSON")
        manifest_row.addWidget(self.choose)
        layout.addLayout(manifest_row)

        plugin_row = QHBoxLayout()
        plugin_row.addWidget(QLabel("Python plug-ins"))
        self.plugins = QLineEdit()
        self.plugins.setPlaceholderText("Optional trusted module:class references")
        plugin_row.addWidget(self.plugins, 1)
        self.config_button = QPushButton("Choose algorithm configs")
        self.config_button.clicked.connect(self.choose_configs)
        plugin_row.addWidget(self.config_button)
        layout.addLayout(plugin_row)
        self.algorithm_configs = None

        buttons = QHBoxLayout()
        self.run_button = QPushButton("Run campaign")
        self.resume_button = QPushButton("Load previous campaign")
        self.cancel_button = QPushButton("Cancel run")
        self.open_button = QPushButton("Open output folder")
        for button in (self.run_button, self.resume_button, self.cancel_button, self.open_button):
            buttons.addWidget(button)
        self.workers = QSpinBox()
        self.workers.setRange(1, 16)
        buttons.addWidget(QLabel("Concurrent scenarios"))
        buttons.addWidget(self.workers)
        buttons.addStretch()
        layout.addLayout(buttons)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        layout.addWidget(self.progress)
        self.status = QLabel("Ready")
        layout.addWidget(self.status)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(1000)
        layout.addWidget(self.log)

        self.process = QProcess(self)
        self.process.setWorkingDirectory(str(PROJECT))
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.readyReadStandardOutput.connect(self.read_output)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.process_error)
        self.choose.clicked.connect(self.choose_manifest)
        self.run_button.clicked.connect(self.start)
        self.resume_button.clicked.connect(self.choose_resume)
        self.cancel_button.clicked.connect(self.cancel)
        self.open_button.clicked.connect(self.open_results)
        self.output_path = None
        self.resume_path = None
        self.cancel_file = None
        self.cancel_requested = False
        self.pending_line = ""
        self.completed_runs = 0
        self.set_manifest(PROJECT / "scenarios/benchmark_campaign.json")
        self.update_buttons()

    @property
    def running(self):
        return self.process.state() != QProcess.ProcessState.NotRunning

    def set_manifest(self, path):
        self.resume_path = None
        self.run_button.setText("Run campaign")
        self.manifest = Path(path)
        self.manifest_label.setText(self.manifest.name)
        self.manifest_label.setToolTip(str(self.manifest))

    def choose_manifest(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open benchmark manifest", str(self.manifest.parent), "Campaign JSON (*.json)"
        )
        if path:
            self.set_manifest(path)

    def update_buttons(self):
        self.choose.setEnabled(not self.running)
        self.plugins.setEnabled(not self.running)
        self.config_button.setEnabled(not self.running)
        self.workers.setEnabled(not self.running)
        self.run_button.setEnabled(not self.running)
        self.resume_button.setEnabled(not self.running)
        self.cancel_button.setEnabled(self.running and not self.cancel_requested)
        self.open_button.setEnabled(self.output_path is not None and self.output_path.exists())

    def choose_configs(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open algorithm configs", str(self.manifest.parent), "Configuration JSON (*.json)"
        )
        if path:
            self.algorithm_configs = Path(path)
            self.config_button.setText(self.algorithm_configs.name)
            self.config_button.setToolTip(path)

    def choose_resume(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open a previous campaign", str(ResultService.results_root()), "Campaign JSON (campaign.json)"
        )
        if path:
            self.load_resume(Path(path))

    def load_resume(self, path):
        try:
            inputs = json.loads(path.read_text(encoding="utf-8"))["inputs"]
            self.set_manifest(inputs["manifest_path"])
            self.plugins.setText(" ".join(inputs["plugins"]))
            config = inputs["algorithm_configs"]
            self.algorithm_configs = Path(config) if config else None
            self.config_button.setText(self.algorithm_configs.name if config else "Choose algorithm configs")
            self.config_button.setToolTip(str(config or ""))
        except (OSError, KeyError, TypeError, ValueError) as error:
            self.status.setText(f"Could not load campaign for resume: {error}")
            return
        self.resume_path = path.parent
        self.run_button.setText("Resume campaign")
        self.status.setText("Review the campaign and plug-in references before resuming.")

    def start(self):
        if self.running:
            return
        try:
            campaign = Campaign.model_validate_json(self.manifest.read_text(encoding="utf-8"))
            results_root = ResultService.results_root()
            results_root.mkdir(parents=True, exist_ok=True)
        except (OSError, ValueError) as error:
            self.status.setText(str(error))
            return
        runtime_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        self.output_path = self.resume_path or results_root / f"campaign_{runtime_id}_{uuid4().hex[:8]}"
        self.cancel_file = results_root / f".cancel_{uuid4().hex}"
        self.cancel_requested = False
        self.pending_line = ""
        self.decoder = getincrementaldecoder("utf-8")(errors="replace")
        self.completed_runs = 0
        total = len(campaign.scenarios) * len(campaign.algorithms) * len(campaign.seeds)
        plugins = self.plugins.text().split()
        self.progress.setRange(0, 0 if plugins else total)
        self.progress.setValue(0)
        self.log.clear()
        self.status.setText("Running campaign with plug-ins" if plugins else f"Running {total} trials")
        command = [
            "-X", "utf8", "-B", "-u", str(PROJECT / "run_benchmark_campaign.py"),
            str(self.manifest.resolve()), "--output", str(self.output_path.resolve()),
            "--cancel-file", str(self.cancel_file.resolve()),
            "--workers", str(self.workers.value()),
        ]
        if self.resume_path:
            command.append("--resume")
        for reference in plugins:
            command.extend(("--plugin", reference))
        if self.algorithm_configs:
            command.extend(("--algorithm-configs", str(self.algorithm_configs.resolve())))
        self.process.start(sys.executable, command)
        self.update_buttons()

    def read_output(self):
        text = self.decoder.decode(bytes(self.process.readAllStandardOutput()))
        lines = (self.pending_line + text).split("\n")
        self.pending_line = lines.pop()
        for line in lines:
            line = line.rstrip("\r")
            self.log.appendPlainText(line)
            if re.match(r"^\S+ seed=\d+ (completed|unsupported|failed)( |$)", line):
                self.completed_runs += 1
                self.progress.setValue(self.completed_runs)
            elif reused := re.match(r"^Campaign reused (\d+) trials", line):
                self.completed_runs += int(reused[1])
                self.progress.setValue(self.completed_runs)

    def cancel(self):
        if not self.running or self.cancel_requested:
            return
        try:
            self.cancel_file.touch()
        except OSError as error:
            self.status.setText(f"Could not request cancellation: {error}")
            return
        self.cancel_requested = True
        self.status.setText("Cancelling the current trial")
        self.update_buttons()

    def finished(self, code, status):
        self.read_output()
        if self.cancel_requested:
            self.cancel_file.unlink(missing_ok=True)
        self.pending_line += self.decoder.decode(b"", final=True)
        if self.progress.maximum() == 0:
            self.progress.setRange(0, max(1, self.completed_runs))
            self.progress.setValue(self.completed_runs)
        if self.pending_line:
            self.log.appendPlainText(self.pending_line)
            self.pending_line = ""
        if code == 130:
            self.status.setText("Cancelled. Completed scenarios remain in the output folder.")
        elif code == 0 and status == QProcess.ExitStatus.NormalExit:
            self.status.setText("Campaign complete")
        else:
            self.status.setText("Campaign stopped with an error. See the run log.")
        self.update_buttons()

    def process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.status.setText(self.process.errorString())
        self.update_buttons()

    def open_results(self):
        if self.output_path and self.output_path.is_dir():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.output_path.resolve())))
