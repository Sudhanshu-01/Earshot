"""Idle time, screen lock and link state for the walk-away lock."""

import ctypes
import subprocess
import threading
import time

from walk_lock import CONNECTED, GONE, RADIO_OFF, UNKNOWN


class _ScreenSaverInfo(ctypes.Structure):
    _fields_ = [
        ("window", ctypes.c_ulong),
        ("state", ctypes.c_int),
        ("kind", ctypes.c_int),
        ("til_or_since", ctypes.c_ulong),
        ("idle", ctypes.c_ulong),
        ("eventMask", ctypes.c_ulong),
    ]


_x = None
_last_input = 0.0
_x_guard = threading.Lock()


def idle_seconds() -> float:
    """Seconds since the last mouse or keyboard input (X11). 0 if unknown, so nothing locks."""
    global _x
    with _x_guard:
        try:
            if _x is None:
                x11 = ctypes.CDLL("libX11.so.6")
                xss = ctypes.CDLL("libXss.so.1")
                x11.XOpenDisplay.restype = ctypes.c_void_p
                x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
                x11.XDefaultRootWindow.restype = ctypes.c_ulong
                xss.XScreenSaverAllocInfo.restype = ctypes.POINTER(_ScreenSaverInfo)
                xss.XScreenSaverQueryInfo.argtypes = [
                    ctypes.c_void_p,
                    ctypes.c_ulong,
                    ctypes.POINTER(_ScreenSaverInfo),
                ]
                display = x11.XOpenDisplay(None)
                if not display:
                    return 0.0
                root = x11.XDefaultRootWindow(display)
                _x = (xss, display, root, xss.XScreenSaverAllocInfo())
            xss, display, root, info = _x
            if not xss.XScreenSaverQueryInfo(display, root, info):
                return 0.0
            return info.contents.idle / 1000.0
        except OSError as exc:
            print(f"[WalkLock] Idle time unavailable: {exc}")
            return 0.0


def last_input_tick() -> int:
    """A value that changes only when there was new input."""
    global _last_input
    at = time.monotonic() - idle_seconds()
    if at - _last_input > 1.0:
        _last_input = at
    return int(_last_input * 1000)


def lock_windows() -> bool:
    """Locks the screen."""
    for command in (["cinnamon-screensaver-command", "--lock"], ["loginctl", "lock-session"]):
        try:
            if subprocess.run(command, timeout=5).returncode == 0:
                return True
        except (OSError, subprocess.SubprocessError):
            pass
    return False


def _bluetoothctl(*args: str) -> str:
    return subprocess.run(["bluetoothctl", *args], capture_output=True, text=True, timeout=5).stdout


def bluetooth_link_state(mac: str | None) -> str:
    """Asks BlueZ whether the paired device is connected. Sends nothing over the air."""
    if not mac:
        return UNKNOWN
    try:
        if "Powered: no" in _bluetoothctl("show"):
            return RADIO_OFF
        info = _bluetoothctl("info", mac)
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"[WalkLock] Bluetooth state unavailable: {exc}")
        return UNKNOWN
    if "Connected: yes" in info:
        return CONNECTED
    return GONE if "Connected: no" in info else UNKNOWN
