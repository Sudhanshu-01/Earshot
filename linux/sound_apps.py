"""Asks PulseAudio or PipeWire which apps are playing sound, and through what."""

import json
import os
import subprocess


def _pactl(*args: str) -> str:
    try:
        done = subprocess.run(
            ["pactl", *args],
            capture_output=True,
            text=True,
            timeout=4,
            env={**os.environ, "LC_ALL": "C.UTF-8"},
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise OSError(f"pactl: {exc}") from exc
    if done.returncode:
        raise OSError(f"No audio service: {done.stderr.strip()}")
    return done.stdout


def _program(properties: dict) -> str:
    try:
        return os.readlink(f"/proc/{int(properties['application.process.id'])}/exe")
    except (KeyError, ValueError, OSError):
        return properties.get("application.process.binary", "")


def playing() -> tuple[str, set[str]]:
    """The name of the default output, and the programs playing sound on it."""
    default = _pactl("get-default-sink").strip()
    try:
        sinks = json.loads(_pactl("-f", "json", "list", "sinks"))
        inputs = json.loads(_pactl("-f", "json", "list", "sink-inputs"))
    except ValueError as exc:
        raise OSError(f"pactl: {exc}") from exc
    sink = next((s for s in sinks if s.get("name") == default), {})
    programs = {
        path
        for stream in inputs
        if stream.get("sink") == sink.get("index") and not stream.get("corked")
        if (path := _program(stream.get("properties", {})))
    }
    return sink.get("description", default), programs


def open_programs() -> set[str]:
    """The programs with a window on the panel."""
    try:
        from Xlib import X
        from Xlib.display import Display

        display = Display()
        root = display.screen().root
        windows = root.get_full_property(display.intern_atom("_NET_CLIENT_LIST"), X.AnyPropertyType)
        pid_atom = display.intern_atom("_NET_WM_PID")
        programs = set()
        for wid in windows.value if windows else ():
            pid = display.create_resource_object("window", wid).get_full_property(
                pid_atom, X.AnyPropertyType
            )
            if pid:
                programs.add(_program({"application.process.id": pid.value[0]}))
        display.close()
        return programs - {""}
    except Exception as exc:
        print(f"[Sound] Couldn't list windows: {exc}")
        return set()


def display_name(path: str) -> str:
    return os.path.basename(path).replace("-bin", "").replace("-", " ").title()


def choices() -> list[dict]:
    """The apps to pick from, the ones that play sound first."""
    try:
        _, heard = playing()
    except OSError:
        heard = set()
    apps = {}
    for path in heard | open_programs():
        name = os.path.basename(path).lower()
        if not name.startswith(("python", "cinnamon", "nemo-desktop")):
            apps[name] = {"path": path, "name": display_name(path), "playing": path in heard}
    return sorted(apps.values(), key=lambda app: (not app["playing"], app["name"].lower()))


def is_earbuds(output: str) -> bool:
    return any(word in output.lower() for word in ("buds", "realme"))
