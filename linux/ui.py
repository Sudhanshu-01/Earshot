"""The windows on GTK. Takes over the parts of gui.py that call Windows."""

import json
import threading
import time

import webview

import connect_card
import gui
import sound_apps
from bridge import Bridge
from gui import TRAY_KEYS, TRAY_SIZE
from linux.hotkeys import LinuxShortcuts
from updates import Updates

# Words in the pages that would be wrong here
WORDS = {
    "Start with Windows": "Start when I log in",
    "Auto (Windows)": "Auto (system)",
    "Follows Windows,": "Follows the system,",
    "Locks Windows when": "Locks the screen when",
    "Air 7 on Windows": "Air 7 on Linux",
    "with Windows once": "with this computer once",
    "pywebview, WebView2": "pywebview, WebKitGTK",
    "Equalizer APO isn't installed, so changes here won't be heard yet.": (
        "Turn on 'Keep it on your buds' to hear changes."
    ),
    "Needs Equalizer APO, which isn't installed on this PC": (
        "The hearing profile isn't available on Linux"
    ),
    "Equalizer APO not detected": "Not available on Linux",
}
# Pages write some of these later, so keep watching.
REWORD = """
(words => {
  const fix = () => {
    const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let node; (node = walk.nextNode()); ) {
      let text = node.data;
      for (const [from, to] of Object.entries(words)) text = text.replaceAll(from, to);
      if (text !== node.data) node.data = text;
    }
  };
  fix();
  new MutationObserver(fix).observe(document.body, {
    subtree: true, childList: true, characterData: true,
  });
  document.getElementById("btn-update-check")?.setAttribute("hidden", "");
})(%s)
"""


class LinuxBridge(Bridge):
    def open_bluetooth(self):
        gui.windows.open_bluetooth_settings()

    def choose_app(self) -> dict | None:
        picked = self._gui.window.create_file_dialog(webview.FileDialog.OPEN, directory="/usr/bin")
        if not picked:
            return None
        path = picked if isinstance(picked, str) else picked[0]
        return {"path": path, "name": sound_apps.display_name(path)}


class NoUpdates(Updates):
    """The releases only hold Windows and Android builds."""

    def check(self) -> bool:
        self._on_change()
        return True


class LinuxCard:
    """Puts the card bottom right, above the panel."""

    def appear(self, window, screen):
        window.show()
        window.move(
            screen.width - connect_card.WIDTH - connect_card.MARGIN,
            screen.height - connect_card.HEIGHT - 52,
        )


class LinuxGUI(gui.BudsControlGUI):
    def mainloop(self):
        webview.start(gui="gtk")

    def _on_loaded(self):
        super()._on_loaded()
        self._run_js(self.window, REWORD % json.dumps(WORDS))

    def show_window(self):
        self.window.show()
        self.window.restore()

    def show_tray_menu(self, x: int = -1, y: int = -1):
        """A tray icon on Linux doesn't say where it is, so the panel opens bottom right."""
        self._tray_shown_at = time.monotonic()
        screen = webview.screens[0]
        width, height = TRAY_SIZE
        now = {key: self.state[key] for key in TRAY_KEYS}
        self._call_js(self._tray_win, "__trayUpdate", {**now, "theme": self.theme_for_pages()})
        self._tray_win.show()
        self._tray_win.move(screen.width - width - 12, screen.height - height - 52)
        self._run_js(self._tray_win, "window.focus();")

    def show_connect_card(self, preview: bool = False, note: str = "Connected"):
        if self._card_open and not preview:
            self._call_js(self._card_win, "__cardUpdate", {"note": note})
            return
        example = preview and not self.state["connected"]
        content = {
            "theme": self.theme_for_pages(),
            "deviceName": self.state["deviceName"],
            "colorId": self.state["colorId"],
            "budColor": self.state["budColor"],
            "note": "Preview" if preview else note,
            "battery": {"left": 82, "right": 78, "case": 64} if example else self.state["battery"],
        }
        self._card_open = True

        def slide_in():
            self._card.appear(self._card_win, webview.screens[0])
            self._call_js(self._card_win, "__cardShow", content)

        threading.Thread(target=slide_in, daemon=True).start()

    def hide_connect_card(self):
        if not self._card_open:
            return
        self._card_open = False

        def slide_out():
            self._run_js(self._card_win, "window.__cardHide?.();")
            self._card_win.hide()

        threading.Thread(target=slide_out, daemon=True).start()


def install():
    """Puts the Linux parts where gui.py looks them up. Call before making the window."""
    gui.Bridge = LinuxBridge
    gui.Updates = NoUpdates
    gui.Shortcuts = LinuxShortcuts
    connect_card.CardWindow = LinuxCard
    connect_card.screen_is_free = lambda: True
