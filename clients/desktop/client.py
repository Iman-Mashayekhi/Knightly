import sys

from PyQt6.QtWidgets import QApplication

if __package__:
    from .MainWindow import MainWindow
else:
    from MainWindow import MainWindow


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("Knightly")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
