"""GizWits-LAN-Protokoll der Jebao-Pumpen (nur lesend).

Aufbau eines Pakets: 00 00 00 03 | Länge (Varint) | 00 00 | Typ | Nutzdaten.
Die Länge zählt ab den beiden Nullbytes (also Flags, Typ und Nutzdaten).

Sicher belegt (MDP-5000, Messung am 2026-12-11):
- Login über Typ 06/07/08/09, Statusabfrage 90 02, Pakete vom Typ 91
- Status-Nutzdaten Byte 2 = Leistung in Prozent (70 -> 60 -> 70 in der App)
Aus je einem Versuch abgeleitet (noch nicht mehrfach bestätigt):
- Status-Nutzdaten Byte 1, Bit 0 = Pumpe läuft; Bit 2 = Futtermodus
Unbekannt: Byte 0 und Byte 3 ff. (siehe docs/protokoll.md).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

PORT_TCP = 12416
PORT_UDP = 12414
PREFIX = b"\x00\x00\x00\x03"
PING_INTERVAL = 4.0

MSG_DISCOVERY_REQUEST = 0x03
MSG_DISCOVERY_REPLY = 0x04
MSG_PASSCODE_REQUEST = 0x06
MSG_PASSCODE_REPLY = 0x07
MSG_LOGIN = 0x08
MSG_LOGIN_REPLY = 0x09
MSG_PING = 0x15
MSG_PONG = 0x16
MSG_STATUS_REQUEST = 0x90
MSG_STATUS = 0x91

FLAG_RUNNING = 0x01
FLAG_FEEDING = 0x04

_MAX_VARINT_BYTES = 4


class ProtocolError(Exception):
    """Die Gegenstelle hat etwas gesendet, das nicht zum Protokoll passt."""


@dataclass(frozen=True)
class Frame:
    msg_type: int
    payload: bytes


@dataclass(frozen=True)
class PumpState:
    running: bool
    feeding: bool
    percent: int


def encode_varint(value: int) -> bytes:
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def decode_varint(buf: bytes, start: int) -> tuple[int, int] | None:
    """Gibt (Wert, Position nach dem Varint) zurück, None wenn noch Bytes fehlen."""
    value = 0
    for i in range(_MAX_VARINT_BYTES):
        pos = start + i
        if pos >= len(buf):
            return None
        value |= (buf[pos] & 0x7F) << (7 * i)
        if not buf[pos] & 0x80:
            return value, pos + 1
    raise ProtocolError("Längenangabe zu lang")


def build_packet(msg_type: int, payload: bytes = b"") -> bytes:
    body = b"\x00\x00" + bytes([msg_type]) + payload
    return PREFIX + encode_varint(len(body)) + body


def split_frames(buf: bytes) -> tuple[list[Frame], bytes]:
    """Zerlegt empfangene Bytes in vollständige Pakete, der Rest wartet auf mehr Daten."""
    frames: list[Frame] = []
    while len(buf) >= 5:
        if buf[:4] != PREFIX:
            raise ProtocolError("Paket ohne Kennung")
        length = decode_varint(buf, 4)
        if length is None:
            break
        size, start = length
        if size < 3:
            raise ProtocolError("Paket zu kurz")
        if len(buf) < start + size:
            break
        body = buf[start:start + size]
        frames.append(Frame(msg_type=body[2], payload=body[3:]))
        buf = buf[start + size:]
    return frames, buf


def parse_status(payload: bytes) -> PumpState | None:
    """Liest Pumpe läuft, Futtermodus und Leistung aus den Nutzdaten eines Statuspakets."""
    if len(payload) < 3:
        return None
    flags, percent = payload[1], payload[2]
    if percent > 100:
        return None
    return PumpState(
        running=bool(flags & FLAG_RUNNING),
        feeding=bool(flags & FLAG_FEEDING),
        percent=percent,
    )


@dataclass(frozen=True)
class Discovery:
    did: str
    mac: str
    firmware: str | None


def parse_discovery(data: bytes) -> Discovery | None:
    """Liest die Antwort auf die UDP-Suche (Port 12414).

    Felder mit zwei Byte Länge: Geräte-ID (22 Zeichen), MAC (6 Byte), Hardwarekennung,
    Produktschlüssel (32 Zeichen). Danach folgen Server und Version als Text.
    """
    try:
        frames, _ = split_frames(data)
    except ProtocolError:
        return None
    for frame in frames:
        if frame.msg_type != MSG_DISCOVERY_REPLY:
            continue
        payload, pos, fields = frame.payload, 0, []
        for _ in range(4):
            if pos + 2 > len(payload):
                return None
            size = int.from_bytes(payload[pos:pos + 2], "big")
            pos += 2
            if pos + size > len(payload):
                return None
            fields.append(payload[pos:pos + size])
            pos += size
        did, mac = fields[0], fields[1]
        if len(mac) != 6:
            return None
        version = re.search(rb"\x00(\d+\.\d+\.\d+)\x00", payload[pos:])
        return Discovery(
            did=did.decode("ascii", "replace"),
            mac=mac.hex().upper(),
            firmware=version.group(1).decode() if version else None,
        )
    return None
