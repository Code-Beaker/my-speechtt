# Bolo!

**Bolo!** (*"Say it!"* in Hindi) is a local voice dictation desktop app for Linux built with **PySide6**, **[faster-whisper](https://github.com/SYSTRAN/faster-whisper)**, and **[TinyASR](https://huggingface.co/TelegramMessenger/TinyASR)**. Everything runs locally on your machine — no cloud APIs required.

> [!WARNING]
> This software has only been tested on **Ubuntu 24.04 LTS (GNOME Wayland)**. Support for other operating systems and desktop environments is not yet guaranteed.

## Features

- **Fully local transcription** powered by `faster-whisper` (CPU `int8`)
- **Floating recording pill** with a live microphone waveform visualizer and stop button
- **Auto-paste** into the active window via `wl-copy` and `evdev` (`UInput`), with `ydotool` fallback
- **Transcript history** with one-click copy buttons, saved locally
- **Custom dictionary** for hotwords, context prompts, and word replacements
- **Insights** page showing total words, daily count, 7-day activity, streak, and estimated time saved
- **Model selector** (`tiny.en`, `base.en`, `small.en`, `medium.en`) with background reloading
- **Light, dark, and system themes** with serif + sans-serif typography
- **System tray icon** (closing the window hides it to the tray; quit from the tray menu)

## Getting Started (Ubuntu 24.04 LTS)

### 1. Install system dependencies

```bash
sudo apt update
sudo apt install wl-clipboard libnotify-bin libportaudio2
```

Install [`uv`](https://docs.astral.sh/uv/) if you don't already have it:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2. Clone and install Python dependencies

```bash
git clone https://github.com/Code-Beaker/my-speechtt.git
cd my-speechtt
uv sync
```

### 3. Enable `/dev/uinput` for auto-paste (one-time)

Bolo! uses `evdev` (`UInput`) to send `Ctrl+V` after copying the transcript to your clipboard:

```bash
sudo usermod -aG input $USER
```

If `/dev/uinput` is still not writable after logging back in, add a udev rule:

```bash
echo 'KERNEL=="uinput", GROUP="input", MODE="0660"' | sudo tee /etc/udev/rules.d/99-uinput.rules
sudo udevadm control --reload-rules && sudo udevadm trigger
```

*(Optionally, you can also install `ydotool` as a fallback.)*

### 4. Run the app

```bash
uv run python main.py
```

The first launch downloads the selected Whisper model (`base.en` by default) and caches it locally.

### 5. Set up a global shortcut (optional, recommended)

In **GNOME Settings → Keyboard → View and Customize Shortcuts → Custom Shortcuts**, add a shortcut pointing to:

```bash
/path/to/my-speechtt/.venv/bin/python /path/to/my-speechtt/toggle.py
```

*(Or update the path inside `toggle.sh` and point the shortcut to it.)*

Press the shortcut once to start recording (the pill visualizer appears), and press it again to stop, transcribe, and auto-paste.

## Local Files

- **Configuration:** `~/.config/my-speechtt/config.json`
- **Transcript history:** `~/.local/share/my-speechtt/history.json`
- **Toggle socket:** `/tmp/voice-dictation.sock`

## Languages

- Python (current)
- Rust (planned)

## Process

I am building this project with help from Claude and ChatGPT. This version is written in Python with a minimal PySide6 UI for recording, history, custom dictionary, insights, and settings. In the future I plan to integrate **Rust** for even better performance.

## Screenshots (to be updated)

### 1. Home

This is the home page of the application.
![Home](screenshots/home.png)

### 2. Dictionary

This is the dictionary page where users can add hotwords and replacements for words that are wrongly recognized by the model.
![Dictionary](screenshots/dictionary.png)

### 3. Settings

This is the settings page where users can modify application settings and choose the Whisper model based on their system specifications.
![Settings](screenshots/settings.png)
