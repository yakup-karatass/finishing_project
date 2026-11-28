import sys

from pathlib import Path

from PySide6.QtWidgets import QApplication

from gui.main_window import MainWindow


def main():

    app = QApplication(sys.argv)

    app.setStyle("Fusion")

    style_path = (
        Path(__file__).resolve().parent
        / "gui"
        / "styles"
        / "dark.qss"
    )

    if style_path.exists():

        app.setStyleSheet(
            style_path.read_text(
                encoding="utf-8"
            )
        )

    window = MainWindow()

    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()