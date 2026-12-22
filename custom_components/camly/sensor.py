"""Count and read watches: the number, or the text."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import KIND_COUNT, KIND_READ
from .coordinator import WatchCoordinator, WatchEntity, coordinators


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    for subentry_id, coordinator in (await coordinators(hass, entry)).items():
        if coordinator.kind in (KIND_COUNT, KIND_READ):
            async_add_entities([WatchSensor(coordinator)], config_subentry_id=subentry_id)
            entry.async_create_background_task(hass, coordinator.async_refresh(), f"camly first check {subentry_id}")


class WatchSensor(WatchEntity, SensorEntity):
    def __init__(self, coordinator: WatchCoordinator) -> None:
        super().__init__(coordinator)
        if coordinator.kind == KIND_COUNT:
            self._attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self):
        data = self.coordinator.data
        if data is None:
            return None
        if self.coordinator.kind == KIND_COUNT:
            return data.get("value")
        text = data.get("text")
        return text[:255] if isinstance(text, str) else text
