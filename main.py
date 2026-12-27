import subprocess
import sys
import threading

import numpy as np
import sounddevice as sd
import whisper
from PySide6.QtCore import QThread, Signal
from PySide6.QtNetwork import QLocalServer
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

SAMPLE_RATE = 16000
CHANNELS = 1


class ModelLoader(QThread):
    loaded = Signal(object)
    failed = Signal(str)

    def run(self):
        try:
            print("Loading Whisper model...")
            model = whisper.load_model("base.en", device="cpu")
            self.loaded.emit(model)
        except Exception as error:
            self.failed.emit(str(error))


class TranscriptionWorker(QThread):
    result_ready = Signal(str)
    failed = Signal(str)

    def __init__(self, model, audio):
        super().__init__()
        self.model = model
        self.audio = audio

    def run(self):
        try:
            result = self.model.transcribe(self.audio, language="en", fp16=False)
            self.result_ready.emit(result["text"].strip())
        except Exception as error:
            self.failed.emit(str(error))


class VoiceApp(QWidget):
    def __init__(self):
        super().__init__()

        self.model = None
        self.stream = None
        self.audio_chunks = []
        self.audio_lock = threading.Lock()
        self.recording = False
        self.worker = None

        self.setWindowTitle("Local Voice Dictation")
        self.setMinimumSize(450, 350)

        self.status = QLabel("Loading Whisper model...")
        self.status.setStyleSheet("font-size: 15px;")

        self.record_button = QPushButton("Hold to Speak")
        self.record_button.setMinimumHeight(65)
        self.record_button.setEnabled(False)
        self.record_button.setStyleSheet("font-size: 18px; font-weight: bold;")

        self.output = QTextEdit()
        self.output.setPlaceholderText("Your transcribed text will appear here...")
        self.output.setReadOnly(True)

        layout = QVBoxLayout()
        layout.addWidget(self.status)
        layout.addWidget(self.record_button)
        layout.addWidget(self.output)
        self.setLayout(layout)

        self.record_button.pressed.connect(self.start_recording)
        self.record_button.released.connect(self.stop_recording)

        self.loader = ModelLoader()
        self.loader.loaded.connect(self.model_loaded)
        self.loader.failed.connect(self.show_error)
        self.loader.start()

        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.UserAccessOption)
        QLocalServer.removeServer("/tmp/voice-dictation.sock")
        self.server.newConnection.connect(self.handle_toggle)
        if not self.server.listen("/tmp/voice-dictation.sock"):
            self.show_error(self.server.errorString())

    def notify(self, message):
        subprocess.run(["notify-send", "Voice Dictation", message])

    def handle_toggle(self):
        print("Toggle received", flush=True)
        connection = self.server.nextPendingConnection()
        connection.disconnected.connect(connection.deleteLater)
        connection.disconnectFromServer()

        if self.recording:
            self.stop_recording()
        elif self.record_button.isEnabled():  # skips while loading or transcribing
            self.start_recording()

    def model_loaded(self, model):
        self.model = model
        self.status.setText("Ready. Hold the button to speak.")
        self.record_button.setEnabled(True)
        print("Whisper is ready!")

    def start_recording(self):
        # self.stream.start()
        self.status.setText("Recording... Release to transcribe.")
        self.record_button.setText("Recording...")
        self.notify("Recording... press the shortcut to stop")
        if self.recording or self.model is None:
            return

        with self.audio_lock:
            self.audio_chunks.clear()
            self.recording = True

        try:
            self.stream = sd.InputStream(
                samplerate=SAMPLE_RATE,
                channels=CHANNELS,
                dtype="float32",
                blocksize=1024,
                callback=self.audio_callback,
            )

            self.stream.start()
            self.status.setText("Recording... Release to transcribe.")
            self.record_button.setText("Recording...")

        except Exception as error:
            self.recording = False
            self.show_error(str(error))

    def audio_callback(self, indata, frames, time, status):
        with self.audio_lock:
            self.audio_chunks.append(indata.copy())

    def stop_recording(self):
        if not self.recording:
            return

        self.recording = False

        try:
            if self.stream:
                self.stream.stop()
                self.stream.close()
                self.stream = None

            with self.audio_lock:
                chunks = list(self.audio_chunks)

            if not chunks:
                self.status.setText("No audio captured. Try again.")
                self.record_button.setText("Hold to Speak")
                return

            audio = np.concatenate(chunks, axis=0).flatten()

            self.status.setText("Transcribing... Please wait.")
            self.record_button.setEnabled(False)
            self.record_button.setText("Transcribing...")

            self.worker = TranscriptionWorker(self.model, audio)
            self.worker.result_ready.connect(self.show_result)
            self.worker.failed.connect(self.show_error)
            self.worker.finished.connect(self.worker_finished)
            self.worker.start()

        except Exception as error:
            self.show_error(str(error))

    def show_result(self, text):
        if text:
            self.output.append(text)
            subprocess.run(["wl-copy"], input=text, text=True)
            subprocess.run(["ydotool", "key", "--delay", "1000", "ctrl+v"])
            self.notify("Copied. Press Ctrl+V to paste")
            self.status.setText("Transcribed and copied.")
        else:
            self.status.setText("No speech detected. Try again.")

    def show_error(self, message):
        self.status.setText("Error: " + message)

    def worker_finished(self):
        self.worker = None
        self.record_button.setEnabled(True)
        self.record_button.setText("Hold to Speak")

        if self.worker:
            self.worker.wait()
            self.loader.wait()

    def closeEvent(self, event):
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None
        if self.worker:
            self.worker.wait()
        self.loader.wait()
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)

    window = VoiceApp()
    window.show()

    sys.exit(app.exec())
