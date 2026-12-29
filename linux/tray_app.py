"""The icon in the system tray."""

import os
from collections.abc import Callable

import pystray
from PIL import Image

from buds_protocol import ANCMode
from linux.desktop import APP_DIR


class BudsTray:
    def __init__(
        self,
        on_open: Callable[[], None],
        on_menu: Callable[[], None],
        on_mode: Callable[[ANCMode], None],
        on_exit: Callable[[], None],
    ):
        self._images = {
            name: Image.open(os.path.join(APP_DIR, f"icon_{name}.png"))
            for name in ("anc", "transparency", "normal", "disconnected")
        }
        item = pystray.MenuItem
        self._icon = pystray.Icon(
            name="earshot",
            icon=self._images["disconnected"],
            title="Earshot",
            menu=pystray.Menu(
                item("Open Earshot", lambda: on_open(), default=True),
                item("Quick controls", lambda: on_menu()),
                pystray.Menu.SEPARATOR,
                item("Noise cancelling", lambda: on_mode(ANCMode.ANC_MAX)),
                item("Transparency", lambda: on_mode(ANCMode.TRANSPARENCY)),
                item("Off", lambda: on_mode(ANCMode.OFF)),
                pystray.Menu.SEPARATOR,
                item("Quit", lambda: on_exit()),
            ),
        )

    def update_state(self, connected: bool, mode: ANCMode):
        if not connected:
            name = "disconnected"
        elif mode.is_anc:
            name = "anc"
        else:
            name = "transparency" if mode == ANCMode.TRANSPARENCY else "normal"
        self._icon.icon = self._images[name]
        self._icon.title = f"Earshot ({mode.label if connected else 'Disconnected'})"

    def notify(self, title: str, message: str):
        try:
            if self._icon.HAS_NOTIFICATION:
                self._icon.notify(title=title, message=message)
            else:
                import subprocess

                subprocess.Popen(["notify-send", "-a", "Earshot", title, message])
        except Exception as exc:
            print(f"[Tray] Couldn't show a notification: {exc}")

    def run(self):
        self._icon.run_detached()

    def stop(self):
        self._icon.stop()
