"""Global keyboard shortcuts on X11."""

import threading
import time

from shortcuts import ALT, CTRL, F1, F24, SHIFT, WIN, Shortcuts

SYMBOLS = {
    0x08: 0xFF08,
    0x09: 0xFF09,
    0x0D: 0xFF0D,
    0x20: 0x20,
    0x21: 0xFF55,
    0x22: 0xFF56,
    0x23: 0xFF57,
    0x24: 0xFF50,
    0x25: 0xFF51,
    0x26: 0xFF52,
    0x27: 0xFF53,
    0x28: 0xFF54,
    0x2D: 0xFF63,
    0x2E: 0xFFFF,
    0xBA: 0x3B,
    0xBB: 0x3D,
    0xBC: 0x2C,
    0xBD: 0x2D,
    0xBE: 0x2E,
    0xBF: 0x2F,
    0xC0: 0x60,
    0xDB: 0x5B,
    0xDC: 0x5C,
    0xDD: 0x5D,
    0xDE: 0x27,
}


class LinuxShortcuts(Shortcuts):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._dirty = True

    def _apply(self):
        self._dirty = True

    @staticmethod
    def _keysym(key: int) -> int:
        """From the key codes the page sends to X key symbols."""
        if F1 <= key <= F24:
            return 0xFFBE + key - F1
        if 0x41 <= key <= 0x5A:
            return key + 32  # lower-case letters
        if 0x60 <= key <= 0x69:
            return 0xFFB0 + key - 0x60  # number pad
        return SYMBOLS.get(key, key)

    def _register(self, root, display) -> dict:
        from Xlib import X, error

        root.ungrab_key(X.AnyKey, X.AnyModifier)
        grabbed, taken = {}, []
        if self.enabled and not self._paused:
            for name, (held, key) in self.keys.items():
                code = display.keysym_to_keycode(self._keysym(key))
                mask = sum(
                    x
                    for bit, x in (
                        (ALT, X.Mod1Mask),
                        (CTRL, X.ControlMask),
                        (SHIFT, X.ShiftMask),
                        (WIN, X.Mod4Mask),
                    )
                    if held & bit
                )
                catch = error.CatchError(error.BadAccess)
                # Caps Lock and Num Lock count as modifiers, so grab with and without them.
                for lock in (0, X.LockMask, X.Mod2Mask, X.LockMask | X.Mod2Mask):
                    if code:
                        root.grab_key(
                            code, mask | lock, True, X.GrabModeAsync, X.GrabModeAsync, onerror=catch
                        )
                display.sync()
                if not code or catch.get_error():
                    taken.append(name)
                else:
                    grabbed[code, mask] = name
        display.sync()
        if taken != self.taken:
            self.taken = taken
            self._on_change()
        return grabbed

    def _run(self):
        try:
            from Xlib import X
            from Xlib.display import Display

            display = Display()
        except Exception as exc:
            print(f"[Shortcuts] Unavailable: {exc}")
            return
        root = display.screen().root
        wanted = X.Mod1Mask | X.ControlMask | X.ShiftMask | X.Mod4Mask
        grabbed, held_down = {}, set()
        while True:
            if self._dirty:
                self._dirty = False
                grabbed = self._register(root, display)
            while display.pending_events():
                event = display.next_event()
                if event.type == X.KeyRelease:
                    held_down.discard(event.detail)
                elif event.type == X.KeyPress and event.detail not in held_down:
                    held_down.add(event.detail)
                    if name := grabbed.get((event.detail, event.state & wanted)):
                        threading.Thread(target=self._actions[name], daemon=True).start()
            time.sleep(0.05)
