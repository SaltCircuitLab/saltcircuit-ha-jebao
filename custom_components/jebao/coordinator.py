"""Hält die Verbindung zur Pumpe offen und gibt neue Werte an die Entitäten weiter."""
from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Callable

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback

from . import protocol as pr
from . import scan
from .client import JebaoSession, LoginFailed
from .const import CONF_MAC

_LOGGER = logging.getLogger(__name__)

RETRY_STEP = 5
RETRY_MAX = 60
RELOCATE_AFTER = 3  # nach so vielen Fehlversuchen wird die Adresse im Netz neu gesucht


class JebaoCoordinator:
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.state: pr.PumpState | None = None
        self.available = False
        self._listeners: set[Callable[[], None]] = set()
        self._task: asyncio.Task | None = None

    @property
    def mac(self) -> str:
        return self.entry.data[CONF_MAC]

    @callback
    def async_add_listener(self, update: Callable[[], None]) -> Callable[[], None]:
        self._listeners.add(update)
        return lambda: self._listeners.discard(update)

    @callback
    def _notify(self) -> None:
        for update in list(self._listeners):
            update()

    @callback
    def _on_state(self, state: pr.PumpState) -> None:
        self.state = state
        self.available = True
        self._notify()

    @callback
    def _set_unavailable(self) -> None:
        if self.available:
            self.available = False
            self._notify()

    async def async_start(self) -> None:
        self._task = self.entry.async_create_background_task(self.hass, self._run(), f"jebao {self.mac}")

    async def async_stop(self) -> None:
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    async def _run(self) -> None:
        failures = 0
        while True:
            session: JebaoSession | None = None
            try:
                session = await JebaoSession.connect(self.entry.data[CONF_HOST])
                await session.login()
                await session.request_status()
                failures = 0
                await session.listen(self._on_state)
            except (OSError, TimeoutError, ConnectionError, LoginFailed, pr.ProtocolError) as err:
                _LOGGER.debug("Verbindung zur Pumpe %s verloren: %r", self.mac, err)
            finally:
                if session:
                    await session.close()
            self._set_unavailable()
            failures += 1
            if failures % RELOCATE_AFTER == 0:
                await self._relocate()
            await asyncio.sleep(min(RETRY_STEP * failures, RETRY_MAX))

    async def _relocate(self) -> None:
        host = await scan.locate(self.hass, self.mac)
        if host and host != self.entry.data[CONF_HOST]:
            _LOGGER.info("Pumpe %s hat jetzt die Adresse %s", self.mac, host)
            self.hass.config_entries.async_update_entry(self.entry, data={**self.entry.data, CONF_HOST: host})
