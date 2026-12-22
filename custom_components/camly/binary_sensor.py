"""Yes-or-no watches: on when the answer is yes."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import KIND_ASK
from .coordinator import WatchEntity, coordinators


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    for subentry_id, coordinator in (await coordinators(hass, entry)).items():
        if coordinator.kind == KIND_ASK:
            async_add_entities([WatchBinarySensor(coordinator)], config_subentry_id=subentry_id)
            entry.async_create_background_task(hass, coordinator.async_refresh(), f"camly first check {subentry_id}")


class WatchBinarySensor(WatchEntity, BinarySensorEntity):
    @property
    def is_on(self) -> bool | None:
        data = self.coordinator.data
        return None if data is None else bool(data.get("flagged"))
