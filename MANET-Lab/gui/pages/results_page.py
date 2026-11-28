from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QTabWidget
)

from PySide6.QtGui import QDesktopServices

from PySide6.QtCore import QUrl

from core.services.result_service import ResultService
from gui.pages.campaign_results import CampaignResults


class ResultsPage(QWidget):

    HEADERS = [

        "Date",

        "Simulator",

        "Algorithm",

        "Nodes",

        "Attackers",

        "PDR (%)",

        "Goodput (kbps)",

        "Delay (ms)",

        "Status"
    ]

    def __init__(self, parent=None):

        super().__init__(parent)

        self.experiments = []

        self.setup_ui()

        self.refresh()

    def setup_ui(self):

        root = QVBoxLayout(self)
        tabs = QTabWidget()
        root.addWidget(tabs)
        runs = QWidget()
        tabs.addTab(runs, "Experiments")
        self.campaigns = CampaignResults()
        tabs.addTab(self.campaigns, "Campaigns")
        tabs.currentChanged.connect(
            lambda index: self.campaigns.refresh()
            if index == 1 and self.campaigns.current_path is None else None
        )
        layout = QVBoxLayout(runs)

        title = QLabel("Experiment Results")

        title.setObjectName("pageTitle")

        layout.addWidget(title)

        toolbar = QHBoxLayout()

        refresh_button = QPushButton(
            "Refresh Results"
        )

        open_button = QPushButton(
            "Open Experiment Folder"
        )

        toolbar.addWidget(refresh_button)

        toolbar.addWidget(open_button)

        toolbar.addStretch()

        layout.addLayout(toolbar)

        self.table = QTableWidget()

        self.table.setColumnCount(
            len(self.HEADERS)
        )

        self.table.setHorizontalHeaderLabels(
            self.HEADERS
        )

        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

        self.table.verticalHeader().setVisible(False)

        layout.addWidget(self.table)

        self.status_label = QLabel()

        layout.addWidget(self.status_label)

        refresh_button.clicked.connect(
            self.refresh
        )

        open_button.clicked.connect(
            self.open_experiment
        )

    def refresh(self):

        self.experiments = (
            ResultService.list_experiments()
        )

        self.table.setRowCount(
            len(self.experiments)
        )

        for row, experiment in enumerate(
            self.experiments
        ):

            metadata = experiment["metadata"]

            summary = experiment["summary"]

            values = [

                metadata["created_at"][:19],

                metadata["simulator"],

                metadata["algorithm"],

                metadata["node_count"],

                metadata["malicious_count"],

                self.format_value(
                    summary.get("pdr_percent")
                ),

                self.format_value(
                    summary.get("goodput_kbps")
                ),

                self.format_value(
                    summary.get("average_delay_ms")
                ),

                metadata["status"]
            ]

            for column, value in enumerate(values):

                item = QTableWidgetItem(
                    str(value)
                )

                self.table.setItem(
                    row,
                    column,
                    item
                )

        self.status_label.setText(

            f"Total experiments: "
            f"{len(self.experiments)}"
        )

    @staticmethod
    def format_value(value):

        if value is None:
            return "--"

        return f"{value:.2f}"

    def open_experiment(self):

        row = self.table.currentRow()

        if row < 0:
            return

        experiment = self.experiments[row]

        QDesktopServices.openUrl(

            QUrl.fromLocalFile(
                str(experiment["path"])
            )
        )
