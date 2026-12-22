"""A watch: one camera, one question, asked on a schedule."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import STATE_HOME, STATE_ON, STATE_OPEN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from . import checks
from .const import (CONF_CAMERA, CONF_INTERVAL, CONF_KIND, CONF_ONLY_WHEN, CONF_QUESTION, CONF_THRESHOLD,
                    DEFAULT_INTERVAL, DOMAIN, KIND_ASK, SUBENTRY_WATCH)

_LOGGER = logging.getLogger(__name__)
ACTIVE_STATES = {STATE_ON, STATE_HOME, STATE_OPEN}


class WatchCoordinator(DataUpdateCoordinator[dict[str, Any] | None]):
    """Asks the watch's question every interval. data: the last answer, or None before the first."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, subentry: ConfigSubentry) -> None:
        self.watch = dict(subentry.data)
        self.subentry_id = subentry.subentry_id
        self.title = subentry.title
        super().__init__(hass, _LOGGER, config_entry=entry, name=f"Camly watch {subentry.title}",
                         update_interval=timedelta(minutes=float(self.watch.get(CONF_INTERVAL, DEFAULT_INTERVAL))))

    @property
    def kind(self) -> str:
        return self.watch.get(CONF_KIND, KIND_ASK)

    def _held(self) -> bool:
        """The watch asks only while its condition entity is on, home or open."""
        entity_id = self.watch.get(CONF_ONLY_WHEN)
        if not entity_id:
            return False
        state = self.hass.states.get(entity_id)
        return state is None or state.state not in ACTIVE_STATES

    async def _async_update_data(self) -> dict[str, Any] | None:
        if self._held():
            return self.data          # no check, nothing charged: the last answer stays
        try:
            answer = await checks.ask(
                self.hass, self.config_entry.runtime_data, self.kind, self.watch[CONF_QUESTION],
                camera=self.watch[CONF_CAMERA], threshold=self.watch.get(CONF_THRESHOLD), source=f"watch:{self.title}")
        except HomeAssistantError as err:
            raise UpdateFailed(str(err)) from err
        return {**answer, "checked": dt_util.utcnow().isoformat()}


class WatchEntity(CoordinatorEntity[WatchCoordinator]):
    """What every watch entity shares: its name, its device and the reasons behind its state."""

    _attr_has_entity_name = True
    _attr_name = None

    def __init__(self, coordinator: WatchCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = coordinator.subentry_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.subentry_id)}, name=coordinator.title, manufacturer="Camly",
            model="Watch", entry_type=DeviceEntryType.SERVICE, configuration_url="https://platform.camly.ai")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data or {}
        watch = self.coordinator.watch
        return {
            "question": watch.get(CONF_QUESTION),
            "camera": watch.get(CONF_CAMERA),
            "description": data.get("description"),
            "confidence": data.get("confidence"),
            "checked": data.get("checked"),
        }


async def coordinators(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, WatchCoordinator]:
    """One coordinator per watch, shared by the entry's platforms. The first answer is asked in
    the background, so a camera that is slow to start never holds Home Assistant's start."""
    store: dict[str, WatchCoordinator] = hass.data.setdefault(DOMAIN, {}).setdefault(entry.entry_id, {})
    for subentry in entry.subentries.values():
        if subentry.subentry_type == SUBENTRY_WATCH and subentry.subentry_id not in store:
            store[subentry.subentry_id] = WatchCoordinator(hass, entry, subentry)
    for gone in set(store) - set(entry.subentries):
        store.pop(gone)
    return store
