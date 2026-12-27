from PySide6.QtNetwork import QLocalSocket

socket = QLocalSocket()
socket.connectToServer("/tmp/voice-dictation.sock")
if not socket.waitForConnected(1000):
    print("Dictation app is not running.")
