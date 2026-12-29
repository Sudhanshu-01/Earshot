"""The connection to the earbuds through BlueZ."""

import re
import socket
import subprocess

import settings
from bluetooth_transport import CONTROL_SERVICE, BluetoothTransport
from linux import sdp

CHANNEL_FILE = "earbuds_linux.json"


class LinuxTransport(BluetoothTransport):
    def __init__(self):
        super().__init__()
        last = settings.load(CHANNEL_FILE)
        self.target_mac = last.get("address")
        self.channel: int | None = last.get("channel")

    def _close_socket(self):
        try:
            self._socket.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self._socket.close()

    def auto_detect_device(self):
        """Looks up the paired earbuds' address with bluetoothctl (BlueZ)."""
        for command in (["bluetoothctl", "devices", "Paired"], ["bluetoothctl", "paired-devices"]):
            try:
                output = subprocess.run(command, capture_output=True, text=True, timeout=5).stdout
            except (OSError, subprocess.SubprocessError) as exc:
                print(f"[Bluetooth] Couldn't look up the earbuds: {exc}")
                return
            found = re.findall(r"Device ((?:[0-9A-F]{2}:){5}[0-9A-F]{2}) (.*)", output)
            for mac, name in found:
                if "buds" in name.lower() or "realme" in name.lower():
                    if mac != self.target_mac:
                        self.target_mac, self.channel = mac, None
                    settings.save(CHANNEL_FILE, {"address": mac, "channel": self.channel})
                    print(f"[Bluetooth] Earbuds: {name} {mac}")
                    return

    def _open_socket(self) -> bool:
        if not self.target_mac:
            self.auto_detect_device()  # they may have been paired since the start
        if not self.target_mac:
            return False
        if self.channel and self._connect_to(self.channel):
            return True
        try:
            channel = sdp.rfcomm_channel(self.target_mac, CONTROL_SERVICE)
        except OSError:
            return False
        if not channel or not self._connect_to(channel):
            return False
        self.channel = channel
        settings.save(CHANNEL_FILE, {"address": self.target_mac, "channel": channel})
        return True

    def _connect_to(self, channel: int) -> bool:
        try:
            sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
        except (OSError, AttributeError) as exc:
            print(f"[Bluetooth] This Python can't use Bluetooth: {exc}")
            return False
        try:
            sock.settimeout(4)
            sock.connect((self.target_mac, channel))
            sock.settimeout(2.5)
        except OSError:
            sock.close()
            return False
        self._socket = sock
        return True

    def _send_raw(self, data: bytes) -> bool:
        if not self._connected:
            return False
        try:
            if self._socket is not None:
                self._socket.sendall(data)
                return True
        except OSError as exc:
            print(f"[Bluetooth] Couldn't send: {exc}")
        self.disconnect()
        return False

    def _recv_raw(self) -> bytes:
        sock = self._socket
        try:
            if sock is not None and (received := sock.recv(512)):
                return received
        except TimeoutError:
            return b""
        except OSError as exc:  # closed while reading
            print(f"[Bluetooth] Couldn't read: {exc}")
        self.disconnect()
        return b""
