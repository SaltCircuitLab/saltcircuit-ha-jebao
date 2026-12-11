from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)

from .entity import JebaoEntity

DESCRIPTIONS = (
    BinarySensorEntityDescription(key="running", translation_key="running", device_class=BinarySensorDeviceClass.RUNNING),
    BinarySensorEntityDescription(key="feeding", translation_key="feeding", icon="mdi:fish"),
)


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    async_add_entities(JebaoBinarySensor(coordinator, d) for d in DESCRIPTIONS)


class JebaoBinarySensor(JebaoEntity, BinarySensorEntity):
    def __init__(self, coordinator, description: BinarySensorEntityDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        state = self.coordinator.state
        return None if state is None else getattr(state, self.entity_description.key)
