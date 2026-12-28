import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from my_speechtt.core import load_config
from my_speechtt.ui import VoiceApp

APP_NAME = "Bolo!"
LOGO_PATH = Path(__file__).parent / "assets" / "bolo.png"


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setDesktopFileName("my-speechtt")
    app.setQuitOnLastWindowClosed(False)
    if LOGO_PATH.is_file():
        app.setWindowIcon(QIcon(str(LOGO_PATH)))

    config = load_config()
    window = VoiceApp(config=config)
    app.aboutToQuit.connect(window.cleanup)
    window.show()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
