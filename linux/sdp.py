"""Finds which RFCOMM channel a paired device offers a service on (a minimal SDP client)."""

import socket
import struct
import uuid

PSM_SDP = 1
RFCOMM_UUID = 0x0003


def _element(data: bytes, at: int):
    """Decodes one SDP data element. Returns (kind, value, next position)."""
    head = data[at]
    kind, size_index = head >> 3, head & 7
    at += 1
    if size_index < 5:
        size = 0 if kind == 0 else 1 << size_index
    else:
        width = 1 << (size_index - 5)
        size = int.from_bytes(data[at : at + width], "big")
        at += width
    raw, end = data[at : at + size], at + size
    if kind in (6, 7):  # sequence or alternative
        items, inner = [], at
        while inner < end:
            item_kind, value, inner = _element(data, inner)
            items.append((item_kind, value))
        return kind, items, end
    if kind == 1:
        return kind, int.from_bytes(raw, "big"), end
    return kind, raw, end


def find_channel_in(value) -> int | None:
    """Looks for the protocol entry (RFCOMM, channel) anywhere in the decoded answer."""
    if not isinstance(value, list):
        return None
    pair = len(value) >= 2 and value[0][0] == 3 and value[1][0] == 1
    if pair and int.from_bytes(value[0][1][:4], "big") == RFCOMM_UUID:
        return value[1][1]
    for _, item in value:
        if (found := find_channel_in(item)) is not None:
            return found
    return None


def rfcomm_channel(mac: str, service: uuid.UUID, timeout: float = 4.0) -> int | None:
    pattern = b"\x35\x11\x1c" + service.bytes
    attributes = b"\x35\x03\x09\x00\x04"  # protocol descriptor list
    state, collected = b"\x00", b""
    with socket.socket(socket.AF_BLUETOOTH, socket.SOCK_SEQPACKET, socket.BTPROTO_L2CAP) as sock:
        sock.settimeout(timeout)
        sock.connect((mac, PSM_SDP))
        for transaction in range(16):  # long answers come in pieces
            body = pattern + b"\xff\xff" + attributes + state
            sock.send(struct.pack(">BHH", 0x06, transaction, len(body)) + body)
            answer = sock.recv(4096)
            if len(answer) < 7 or answer[0] != 0x07:
                return None
            count = int.from_bytes(answer[5:7], "big")
            collected += answer[7 : 7 + count]
            state = answer[7 + count :]
            if not state or state[0] == 0:
                break
    return find_channel_in(_element(collected, 0)[1]) if collected else None
