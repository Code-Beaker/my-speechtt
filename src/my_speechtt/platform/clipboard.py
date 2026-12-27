import subprocess


def copy_to_clipboard(text: str) -> None:
    subprocess.run(["wl-copy"], input=text, text=True)
