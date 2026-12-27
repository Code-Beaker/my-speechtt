import subprocess


def notify(message: str, title: str = "Voice Dictation") -> None:
    subprocess.run(["notify-send", title, message])
