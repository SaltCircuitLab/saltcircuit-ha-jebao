"""Pumpe hinzufügen: Suche im Heimnetz, angezeigt werden nur gefundene Pumpen (ohne Adressfeld)."""
from __future__ import annotations

import logging

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow
from homeassistant.const import CONF_HOST, CONF_NAME

from . import discovery, scan
from .const import CONF_MAC, DEFAULT_NAME, DOMAIN

_LOGGER = logging.getLogger(__name__)


class JebaoFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1
    _found: dict[str, dict] = {}

    async def async_step_user(self, user_input=None):
        known = {e.unique_id for e in self._async_current_entries()}
        found = [p for p in await scan.find_pumps(self.hass) if p["mac"] not in known]
        if not found:
            return self.async_show_menu(step_id="none", menu_options=["user", "manual"])
        self._found = {p["host"]: p for p in found}
        return await self.async_step_pick()

    async def async_step_none(self, user_input=None):
        return self.async_show_menu(step_id="none", menu_options=["user", "manual"])

    async def async_step_pick(self, user_input=None):
        if user_input is not None:
            pump = self._found[user_input[CONF_HOST]]
            return await self._create(pump, user_input.get(CONF_NAME, ""))
        options = {host: f"{p['mac']} ({host})" for host, p in self._found.items()}
        return self.async_show_form(
            step_id="pick",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST, default=next(iter(options))): vol.In(options),
                    vol.Optional(CONF_NAME, default=DEFAULT_NAME): str,
                }
            ),
        )

    async def async_step_manual(self, user_input=None):
        """Nur wenn die Suche nichts gefunden hat: Adresse selbst eintragen."""
        errors = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            info = await discovery.udp_probe(host)
            if info is None:
                _LOGGER.debug("Unter %s antwortet keine Jebao-Pumpe", host)
                errors["base"] = "cannot_connect"
            else:
                return await self._create({"host": host, **info}, user_input.get(CONF_NAME, ""))
        return self.async_show_form(
            step_id="manual",
            data_schema=vol.Schema(
                {vol.Required(CONF_HOST): str, vol.Optional(CONF_NAME, default=DEFAULT_NAME): str}
            ),
            errors=errors,
        )

    async def _create(self, pump: dict, name: str):
        name = name.strip() or DEFAULT_NAME
        await self.async_set_unique_id(pump["mac"])
        self._abort_if_unique_id_configured(updates={CONF_HOST: pump["host"]})
        return self.async_create_entry(
            title=name,
            data={
                CONF_HOST: pump["host"],
                CONF_MAC: pump["mac"],
                CONF_NAME: name,
                "firmware": pump.get("firmware"),
            },
        )
