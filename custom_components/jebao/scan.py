"""Sucht Jebao-Pumpen in den Netzen von Home Assistant."""
from __future__ import annotations

import ipaddress
import logging
from collections.abc import Iterable

from homeassistant.components import network
from homeassistant.core import HomeAssistant

from . import discovery

_LOGGER = logging.getLogger(__name__)

MAX_HOSTS = 1024  # höchstens vier /24-Netze


def scan_hosts(networks: Iterable[tuple[str, int]]) -> list[str]:
    """Alle Adressen der eigenen Netze (je höchstens ein /24 um die eigene Adresse)."""
    hosts: list[str] = []
    for address, prefix in networks:
        ip = ipaddress.ip_address(address)
        if ip.version != 4 or ip.is_loopback or ip.is_link_local:
            continue
        net = ipaddress.ip_network(f"{address}/{max(prefix, 24)}", strict=False)
        hosts += [str(h) for h in net.hosts() if str(h) != address and str(h) not in hosts]
    return hosts[:MAX_HOSTS]


async def find_pumps(hass: HomeAssistant) -> list[dict]:
    adapters = await network.async_get_adapters(hass)
    networks = [
        (ip["address"], ip["network_prefix"])
        for adapter in adapters
        if adapter["enabled"]
        for ip in adapter["ipv4"]
        if not ip["address"].startswith("172.30.")  # internes Netz von Home Assistant OS
    ]
    found = await discovery.find_pumps_in(scan_hosts(networks))
    _LOGGER.debug("Suche beendet: %d Pumpe(n) gefunden", len(found))
    return found


async def locate(hass: HomeAssistant, mac: str) -> str | None:
    """Aktuelle Adresse der Pumpe mit dieser MAC, None wenn sie nicht antwortet."""
    for pump in await find_pumps(hass):
        if pump["mac"] == mac:
            return pump["host"]
    return None
