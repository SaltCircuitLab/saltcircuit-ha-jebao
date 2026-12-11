from __future__ import annotations

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.const import PERCENTAGE

from .entity import JebaoEntity

DESCRIPTION = SensorEntityDescription(
    key="percent",
    translation_key="power",
    native_unit_of_measurement=PERCENTAGE,
    state_class=SensorStateClass.MEASUREMENT,
    icon="mdi:gauge",
)


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([JebaoPowerSensor(entry.runtime_data)])


class JebaoPowerSensor(JebaoEntity, SensorEntity):
    entity_description = DESCRIPTION

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, DESCRIPTION.key)

    @property
    def native_value(self) -> int | None:
        state = self.coordinator.state
        return None if state is None else state.percent
