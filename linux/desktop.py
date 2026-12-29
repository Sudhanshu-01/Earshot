"""Takes the place of windows.py on Linux."""

import os
import shutil
import subprocess
import sys

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKGROUND = {"Dark": "#111111", "Light": "#EFEEEB"}  # --bg in tokens.css
AUTOSTART = os.path.join(
    os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
    "autostart",
    "earshot.desktop",
)


def _setting(schema: str, key: str) -> str:
    try:
        return subprocess.run(
            ["gsettings", "get", schema, key], capture_output=True, text=True, timeout=3
        ).stdout.lower()
    except (OSError, subprocess.SubprocessError):
        return ""


def theme() -> str:
    """Returns "Dark" or "Light", going by the Cinnamon or GTK theme."""
    if "dark" in _setting("org.x.apps.portal", "color-scheme"):
        return "Dark"
    name = _setting("org.cinnamon.desktop.interface", "gtk-theme") or _setting(
        "org.gnome.desktop.interface", "gtk-theme"
    )
    return "Dark" if "dark" in name else "Light"


def handle(window) -> int:
    return 0


def style_window(hwnd: int, mode: str, rounded: bool = False):
    """The window manager draws the title bar."""


def set_icon(hwnd: int):
    """The .desktop file gives the icon."""


def starts_with_windows() -> bool:
    return os.path.exists(AUTOSTART)


def set_start_with_windows(enabled: bool, command: str = ""):
    try:
        if not enabled:
            os.remove(AUTOSTART)
            return
        os.makedirs(os.path.dirname(AUTOSTART), exist_ok=True)
        command = command or f'"{sys.executable}" "{os.path.join(APP_DIR, "app_linux.py")}"'
        with open(AUTOSTART, "w", encoding="utf-8") as f:
            f.write(
                f"[Desktop Entry]\nType=Application\nName=Earshot\nExec={command} --minimized\n"
            )
    except FileNotFoundError:
        pass  # already off
    except OSError as exc:
        print(f"[Desktop] Couldn't change the start-up entry: {exc}")


def open_bluetooth_settings():
    for command in (["blueman-manager"], ["blueberry"], ["cinnamon-settings", "bluetooth"]):
        if shutil.which(command[0]):
            subprocess.Popen(command)
            return
