from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer

DEFAULT_SOCKET_PATH = "/tmp/voice-dictation.sock"


class ShortcutServer(QObject):
    """Listens for toggle commands from toggle.py over a local Unix socket."""

    toggle_requested = Signal()
    error_occurred = Signal(str)

    def __init__(
        self,
        socket_path: str = DEFAULT_SOCKET_PATH,
        parent: QObject | None = None,
    ):
        super().__init__(parent)
        self.socket_path = socket_path
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.UserAccessOption)
        self._server.newConnection.connect(self._handle_connection)

    def start(self) -> bool:
        QLocalServer.removeServer(self.socket_path)
        if not self._server.listen(self.socket_path):
            self.error_occurred.emit(self._server.errorString())
            return False
        return True

    def close(self) -> None:
        if self._server.isListening():
            self._server.close()

    def _handle_connection(self) -> None:
        print("Toggle received", flush=True)
        connection = self._server.nextPendingConnection()
        if connection is not None:
            connection.disconnected.connect(connection.deleteLater)
            connection.disconnectFromServer()
        self.toggle_requested.emit()
