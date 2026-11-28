from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QPushButton,
    QLabel,
    QStackedWidget,
    QFrame
)
from gui.pages.topology_page import TopologyPage
from PySide6.QtCore import Qt
from gui.pages.simulation_page import SimulationPage
from gui.pages.results_page import ResultsPage
from gui.pages.benchmark_page import BenchmarkPage
from gui.pages.workbench_pages import AlgorithmsPage, DashboardPage, SettingsPage, load_path_settings
class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle(
            "MANET Lab | Simulation & Benchmark"
        )

        self.resize(1440, 900)
        self.setMinimumSize(1000, 650)

        self.pages = {}
        self.buttons = {}

        load_path_settings()
        self.setup_ui()

    def setup_ui(self):

        container = QWidget()
        self.setCentralWidget(container)

        layout = QHBoxLayout(container)

        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.sidebar = self.create_sidebar()

        self.page_stack = QStackedWidget()

        layout.addWidget(self.sidebar)
        layout.addWidget(self.page_stack, 1)

        page_names = [
            "Dashboard",
            "Topology Editor",
            "Simulation",
            "Algorithms",
            "Benchmark",
            "Results",
            "Settings"
        ]
        self.topology_page = TopologyPage()

        self.simulation_page = SimulationPage(
            self.topology_page
        )

        self.results_page = ResultsPage()
        self.benchmark_page = BenchmarkPage()
        self.dashboard_page = DashboardPage()

        for name in page_names:

            if name == "Topology Editor":

                widget = self.topology_page

            elif name == "Simulation":

                widget = self.simulation_page

            elif name == "Results":

                widget = self.results_page

            elif name == "Benchmark":

                widget = self.benchmark_page

            elif name == "Dashboard":

                widget = self.dashboard_page

            elif name == "Algorithms":

                widget = AlgorithmsPage()

            elif name == "Settings":

                widget = SettingsPage()

            else:

                widget = self.create_placeholder(name)

            self.add_page(name, widget)

        self.show_page("Dashboard")
    def create_sidebar(self):

        sidebar = QFrame()

        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(220)

        layout = QVBoxLayout(sidebar)

        layout.setContentsMargins(15, 25, 15, 20)
        layout.setSpacing(10)

        title = QLabel("MANET LAB")
        title.setObjectName("appTitle")

        subtitle = QLabel("Research Workbench")
        subtitle.setObjectName("appSubtitle")

        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addSpacing(25)

        page_names = [
            "Dashboard",
            "Topology Editor",
            "Simulation",
            "Algorithms",
            "Benchmark",
            "Results",
            "Settings"
        ]

        for name in page_names:

            button = QPushButton(name)

            button.setObjectName("navButton")
            button.setCheckable(True)

            button.clicked.connect(
                lambda checked=False, page=name:
                self.show_page(page)
            )

            layout.addWidget(button)

            self.buttons[name] = button

        layout.addStretch()

        version = QLabel("MANET Lab v0.1.0")
        version.setObjectName("appSubtitle")

        layout.addWidget(version)

        return sidebar

    def create_placeholder(self, name):

        page = QWidget()

        layout = QVBoxLayout(page)

        label = QLabel(name)

        label.setObjectName("pageTitle")

        label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        layout.addWidget(label)

        return page

    def add_page(self, name, widget):

        self.pages[name] = widget

        self.page_stack.addWidget(widget)

    def show_page(self, name):

        if name == "Dashboard":
            self.dashboard_page.refresh()

        if name == "Results":

            self.results_page.refresh()

        self.page_stack.setCurrentWidget(
            self.pages[name]
        )

        for page_name, button in self.buttons.items():

            button.setChecked(
                page_name == name
            )
    def closeEvent(self, event):

        if self.benchmark_page.running:
            self.benchmark_page.cancel()
            event.ignore()
            return

        worker = self.simulation_page.worker

        if worker is not None and worker.isRunning():

            worker.stop()

            if not worker.wait(3000):

                event.ignore()

                return

        super().closeEvent(event)
