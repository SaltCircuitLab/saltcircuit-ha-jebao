"""Suche im Netz ohne Home Assistant: offener Port 12416 plus UDP-Antwort mit MAC und Geräte-ID."""
from __future__ import annotations

import asyncio
from dataclasses import asdict

from . import protocol as pr

CONNECT_TIMEOUT = 1.0
UDP_TIMEOUT = 1.5
PARALLEL = 64


class _Probe(asyncio.DatagramProtocol):
    def __init__(self) -> None:
        self.reply: asyncio.Future[bytes] = asyncio.get_running_loop().create_future()

    def datagram_received(self, data: bytes, addr) -> None:
        if not self.reply.done():
            self.reply.set_result(data)


async def udp_probe(host: str, port: int = pr.PORT_UDP, timeout: float = UDP_TIMEOUT) -> dict | None:
    """Fragt eine einzelne Adresse. Gibt Geräte-ID, MAC und Firmware zurück oder None."""
    loop = asyncio.get_running_loop()
    try:
        transport, probe = await loop.create_datagram_endpoint(_Probe, remote_addr=(host, port))
    except OSError:
        return None
    try:
        for _ in range(2):  # UDP kann verloren gehen
            transport.sendto(pr.build_packet(pr.MSG_DISCOVERY_REQUEST))
            try:
                data = await asyncio.wait_for(asyncio.shield(probe.reply), timeout)
            except asyncio.TimeoutError:
                continue
            info = pr.parse_discovery(data)
            return asdict(info) if info else None
        return None
    finally:
        transport.close()


async def tcp_open(host: str, port: int = pr.PORT_TCP, timeout: float = CONNECT_TIMEOUT) -> bool:
    try:
        _, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout)
    except (OSError, asyncio.TimeoutError):
        return False
    writer.close()
    return True


async def find_pumps_in(hosts: list[str]) -> list[dict]:
    """Prüft alle Adressen (höchstens PARALLEL gleichzeitig) und gibt die Pumpen zurück."""
    limit = asyncio.Semaphore(PARALLEL)

    async def one(host: str):
        async with limit:
            if not await tcp_open(host):
                return None
            info = await udp_probe(host)
            return {"host": host, **info} if info else None

    return [r for r in await asyncio.gather(*(one(h) for h in hosts)) if r]
