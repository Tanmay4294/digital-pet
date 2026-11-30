import sys
from PySide6.QtWidgets import QApplication
from app.window import PetWindow

def main():
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    w = PetWindow()
    w.show()
    return app.exec()

if __name__ == '__main__':
    sys.exit(main())
