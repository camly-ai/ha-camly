"""Camly for Home Assistant: ask any camera a question in plain words.

Services (camly.ask, camly.count, camly.read, camly.find) answer in the automation that calls
them; watches (added from the integration's page) ask on a schedule and show the answer as an
entity. Every answer is one check of the Camly API (https://platform.camly.ai/docs)."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_API_KEY, Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from . import checks
from .api import CamlyAuthError, CamlyClient, CamlyError
from .const import (CONF_BASE_URL, DEFAULT_BASE_URL, DOMAIN, KIND_ASK, KIND_COUNT, KIND_READ, SERVICE_ASK,
                    SERVICE_COUNT, SERVICE_FIND, SERVICE_READ)

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type CamlyConfigEntry = ConfigEntry[CamlyClient]

_PICTURE = {
    vol.Optional("entity_id"): cv.entity_id,
    vol.Optional("image_file"): cv.string,
}
_QUESTION = {vol.Required("question"): vol.All(cv.string, vol.Length(min=3, max=300))}
_THRESHOLD = {vol.Optional("threshold"): vol.All(vol.Coerce(float), vol.Range(min=0, max=1))}

SCHEMAS = {
    SERVICE_ASK: vol.Schema({**_PICTURE, **_QUESTION, **_THRESHOLD}),
    SERVICE_COUNT: vol.Schema({**_PICTURE, **_QUESTION, vol.Optional("unit", default=""): vol.All(cv.string, vol.Length(max=12))}),
    SERVICE_READ: vol.Schema({**_PICTURE, **_QUESTION}),
    SERVICE_FIND: vol.Schema({**_PICTURE, vol.Required("item"): vol.All(cv.string, vol.Length(min=1, max=300)),
                              vol.Optional("count", default=1): vol.All(vol.Coerce(int), vol.Range(min=1, max=50))}),
}
KIND_OF = {SERVICE_ASK: KIND_ASK, SERVICE_COUNT: KIND_COUNT, SERVICE_READ: KIND_READ, SERVICE_FIND: "find"}


def _client(hass: HomeAssistant) -> CamlyClient:
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        return entry.runtime_data
    raise ServiceValidationError("Camly is not set up: add the integration and its API key first.")


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """The services exist as soon as the integration is installed."""

    async def handle(call: ServiceCall) -> ServiceResponse:
        data: dict[str, Any] = call.data
        if not data.get("entity_id") and not data.get("image_file"):
            raise ServiceValidationError("Give a camera (entity_id) or a picture file (image_file).")
        kind = KIND_OF[call.service]
        return await checks.ask(
            hass, _client(hass), kind, data.get("question") or data.get("item"),
            camera=data.get("entity_id"), image_file=data.get("image_file"), threshold=data.get("threshold"),
            count=data.get("count", 1), unit=data.get("unit", ""))

    for name, schema in SCHEMAS.items():
        hass.services.async_register(DOMAIN, name, handle, schema=schema, supports_response=SupportsResponse.OPTIONAL)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: CamlyConfigEntry) -> bool:
    client = CamlyClient(async_get_clientsession(hass), entry.data[CONF_API_KEY],
                         entry.data.get(CONF_BASE_URL, DEFAULT_BASE_URL))
    try:
        await client.balance()
    except CamlyAuthError as err:
        raise ConfigEntryAuthFailed(str(err)) from err
    except CamlyError as err:
        raise ConfigEntryNotReady(str(err)) from err
    entry.runtime_data = client
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_reload))     # a watch was added, changed or removed
    return True


async def _reload(hass: HomeAssistant, entry: CamlyConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: CamlyConfigEntry) -> bool:
    hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)       # the watches' coordinators: rebuilt on the next load
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
