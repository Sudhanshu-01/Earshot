"""Starts Earshot on Linux. app.py is the Windows start."""

import os
import socket
import sys
import threading
import time

from linux import desktop, sound_apps, tray_app

# Shared code imports these by name, so the Linux versions are put in their place first.
sys.modules.update(windows=desktop, sound_apps=sound_apps, tray_app=tray_app)
os.environ.setdefault(
    "LOCALAPPDATA", os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
)

from buds_protocol import ANCMode  # noqa: E402
from linux import lock, ui  # noqa: E402
from linux.transport import LinuxTransport  # noqa: E402
from listening import SoundWatch  # noqa: E402
from walk_lock import WalkAwayLock  # noqa: E402

BudsTray = tray_app.BudsTray
bluetooth_link_state = lock.bluetooth_link_state

# An abstract socket: it disappears by itself when the process ends.
INSTANCE = f"\0earshot-{os.getuid()}"
_instance = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)


def claim_single_instance() -> bool:
    try:
        _instance.bind(INSTANCE)
    except OSError:
        return False
    _instance.listen()
    return True


def show_running_instance():
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as other:
        other.connect(INSTANCE)


def watch_for_second_start(on_start):
    """Calls on_start whenever someone opens the app again while it is running."""

    def wait():
        while True:
            _instance.accept()[0].close()
            on_start()

    threading.Thread(target=wait, daemon=True).start()


def main():
    if not claim_single_instance():
        show_running_instance()
        return
    ui.install()
    transport = LinuxTransport()
    transport.auto_detect_device()
    transport.link_state = lambda: bluetooth_link_state(transport.target_mac)
    walk_lock = WalkAwayLock(
        link_state=transport.link_state,
        last_input=lock.last_input_tick,
        idle=lock.idle_seconds,
        lock=lock.lock_windows,
    )

    def select_mode(mode: ANCMode) -> bool:
        if transport.set_anc_mode(mode):
            return True
        gui.update_anc_mode(transport.current_mode)
        tray.notify("Earbuds not connected", "Take them out of the case, close to this PC.")
        return False

    def exit_app():
        sound_watch.stop()
        gui.sync.stop()
        walk_lock.stop()
        if gui.state["ringing"]:
            transport.ring(False)
        transport.stop()
        tray.stop()
        gui.quit()

    gui = ui.LinuxGUI(
        transport=transport,
        walk_lock=walk_lock,
        on_mode_select=select_mode,
        on_exit=exit_app,
        start_minimized="--minimized" in sys.argv,
    )

    def in_background(action, *args):
        threading.Thread(target=action, args=args, daemon=True).start()

    tray = BudsTray(
        on_open=lambda: in_background(gui.show_window),
        on_menu=lambda: in_background(gui.show_tray_menu),
        on_mode=lambda mode: in_background(select_mode, mode),
        on_exit=lambda: in_background(exit_app),
    )

    sound_watch = SoundWatch(
        playing=sound_apps.playing,
        is_earbuds=sound_apps.is_earbuds,
        transport=transport,
        auto_modes=gui.auto_modes,
        log=gui.listening,
        on_listening=gui.on_listened,
    )
    gui.reminder.notify = tray.notify
    gui.updates.notify = tray.notify

    def look_at_the_clock():
        while not gui.exiting:
            gui.reminder.look()
            time.sleep(60)

    def on_state_change(connected: bool):
        walk_lock.on_connection(connected, dict(transport.battery_info))
        gui.update_connection_state(connected)
        tray.update_state(connected, transport.current_mode)
        if connected and not gui.connect_card.enabled:  # the card says it instead
            tray.notify("Earbuds connected", "Ready to use.")

    def on_mode_change(mode: ANCMode):
        gui.update_anc_mode(mode)
        tray.update_state(transport.is_connected, mode)

    transport.on_state_change = on_state_change
    transport.on_mode_change = on_mode_change
    transport.on_battery_change = gui.update_battery
    transport.on_controls_change = gui.update_controls
    transport.on_connections_change = gui.update_connections
    transport.on_details_change = gui.update_details
    transport.on_equalizer_change = gui.update_equalizer

    tray.run()
    transport.start()
    threading.Thread(target=sound_watch.run, daemon=True).start()
    threading.Thread(target=look_at_the_clock, daemon=True).start()
    gui.sync.start()
    gui.updates.start()
    gui.shortcuts.start()
    watch_for_second_start(gui.show_window)

    try:
        gui.mainloop()
    except KeyboardInterrupt:
        exit_app()


if __name__ == "__main__":
    main()
