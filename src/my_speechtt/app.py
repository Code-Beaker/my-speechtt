import sys

from PySide6.QtWidgets import QApplication

from my_speechtt.core import load_config
from my_speechtt.ui import VoiceApp


def main() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    config = load_config()
    window = VoiceApp(config=config)
    app.aboutToQuit.connect(window.cleanup)
    window.show()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
