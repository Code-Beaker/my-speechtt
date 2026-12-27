from __future__ import annotations

import subprocess
import time

try:
    from evdev import UInput, ecodes as e
except ImportError:  # pragma: no cover
    UInput = None  # type: ignore[assignment]
    e = None  # type: ignore[assignment]

_keyboard = None
_init_failed = False


def init_paste_device() -> bool:
    """Create the full virtual UInput keyboard once at startup and reuse it."""
    global _keyboard, _init_failed
    if _keyboard is not None:
        return True
    if _init_failed or UInput is None:
        return False
    try:
        # Full default capabilities so libinput/Mutter reliably classifies it as a keyboard.
        _keyboard = UInput(name="my-speechtt-keyboard")
        return True
    except OSError as error:
        _init_failed = True
        print(
            f"Warning: could not open /dev/uinput ({error}); falling back to ydotool.",
            flush=True,
        )
        return False


def close_paste_device() -> None:
    global _keyboard
    if _keyboard is not None:
        try:
            _keyboard.close()
        except OSError:
            pass
        _keyboard = None


def paste_from_clipboard() -> None:
    was_new = _keyboard is None
    if init_paste_device() and _keyboard is not None and e is not None:
        # Give a brand-new virtual device time to register with GNOME/libinput,
        # and give wl-copy a brief moment to publish the clipboard selection.
        time.sleep(0.35 if was_new else 0.06)
        for key, state in (
            (e.KEY_LEFTCTRL, 1),
            (e.KEY_V, 1),
            (e.KEY_V, 0),
            (e.KEY_LEFTCTRL, 0),
        ):
            _keyboard.write(e.EV_KEY, key, state)
            _keyboard.syn()
            time.sleep(0.02)
        return

    subprocess.run(["ydotool", "key", "--delay", "150", "ctrl+v"])
