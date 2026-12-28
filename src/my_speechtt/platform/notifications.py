import subprocess


def notify(message: str, title: str = "Bolo!") -> None:
    subprocess.run(["notify-send", title, message])
