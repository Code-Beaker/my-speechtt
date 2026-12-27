import subprocess


def paste_from_clipboard() -> None:
    subprocess.run(["ydotool", "key", "--delay", "1000", "ctrl+v"])
