"""Lokale TCP-Verbindung zu einer Jebao-Pumpe (nur lesend, ohne Home Assistant testbar)."""
from __future__ import annotations

import asyncio
from collections.abc import Callable

from . import protocol as pr

CONNECT_TIMEOUT = 3.0
ANSWER_TIMEOUT = 5.0
READ_TIMEOUT = 15.0  # so lange darf gar kein Paket (auch kein Pong) kommen


class LoginFailed(Exception):
    """Die Pumpe hat den Login abgelehnt."""


class JebaoSession:
    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self._reader = reader
        self._writer = writer
        self._buf = b""
        self._pending: list[pr.Frame] = []

    @classmethod
    async def connect(cls, host: str, port: int = pr.PORT_TCP, timeout: float = CONNECT_TIMEOUT):
        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout)
        return cls(reader, writer)

    async def close(self) -> None:
        self._writer.close()
        try:
            await self._writer.wait_closed()
        except OSError:
            pass

    async def _send(self, msg_type: int, payload: bytes = b"") -> None:
        self._writer.write(pr.build_packet(msg_type, payload))
        await self._writer.drain()

    async def read_frame(self, timeout: float) -> pr.Frame:
        while not self._pending:
            data = await asyncio.wait_for(self._reader.read(2048), timeout)
            if not data:
                raise ConnectionError("Verbindung geschlossen")
            frames, self._buf = pr.split_frames(self._buf + data)
            self._pending.extend(frames)
        return self._pending.pop(0)

    async def _expect(self, msg_type: int) -> pr.Frame:
        while True:
            frame = await self.read_frame(ANSWER_TIMEOUT)
            if frame.msg_type == msg_type:
                return frame

    async def login(self) -> None:
        """Passcode holen und zurücksenden (Standardablauf von GizWits)."""
        await self._send(pr.MSG_PASSCODE_REQUEST)
        reply = await asyncio.wait_for(self._expect(pr.MSG_PASSCODE_REPLY), ANSWER_TIMEOUT)
        if len(reply.payload) != 12:
            raise pr.ProtocolError("Passcode hat unerwartete Länge")
        await self._send(pr.MSG_LOGIN, reply.payload)
        result = await asyncio.wait_for(self._expect(pr.MSG_LOGIN_REPLY), ANSWER_TIMEOUT)
        if result.payload[-1:] != b"\x00":
            raise LoginFailed

    async def request_status(self) -> None:
        await self._send(pr.MSG_STATUS_REQUEST, b"\x02")

    async def listen(self, on_state: Callable[[pr.PumpState], None]) -> None:
        """Hört zu, bis die Verbindung abbricht oder zu lange nichts kommt (dann Ausnahme)."""
        loop = asyncio.get_running_loop()
        last_ping = 0.0
        last_seen = loop.time()
        while True:
            now = loop.time()
            if now - last_ping >= pr.PING_INTERVAL:
                await self._send(pr.MSG_PING)
                last_ping = now
            try:
                frame = await self.read_frame(pr.PING_INTERVAL)
            except asyncio.TimeoutError:
                if loop.time() - last_seen > READ_TIMEOUT:
                    raise
                continue
            last_seen = loop.time()
            if frame.msg_type == pr.MSG_STATUS and (state := pr.parse_status(frame.payload)):
                on_state(state)
