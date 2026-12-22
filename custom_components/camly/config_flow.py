"""Setting Camly up: the API key, then the watches (one config subentry each)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (ConfigEntry, ConfigFlow, ConfigFlowResult, ConfigSubentryFlow,
                                          SubentryFlowResult)
from homeassistant.const import CONF_API_KEY, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import CamlyAuthError, CamlyClient, CamlyError
from .const import (CONF_BASE_URL, CONF_CAMERA, CONF_INTERVAL, CONF_KIND, CONF_ONLY_WHEN, CONF_QUESTION,
                    CONF_THRESHOLD, DEFAULT_BASE_URL, DEFAULT_INTERVAL, DEFAULT_THRESHOLD, DOMAIN, KIND_ASK, KINDS,
                    MAX_INTERVAL, MIN_INTERVAL, SUBENTRY_WATCH)

KEY_SCHEMA = vol.Schema({
    vol.Required(CONF_API_KEY): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)),
})


class CamlyConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def _check(self, api_key: str) -> str | None:
        """None when the key works, else the error's key in strings.json."""
        client = CamlyClient(async_get_clientsession(self.hass), api_key, DEFAULT_BASE_URL)
        try:
            await client.balance()
        except CamlyAuthError:
            return "invalid_auth"
        except CamlyError:
            return "cannot_connect"
        return None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            key = user_input[CONF_API_KEY].strip()
            error = await self._check(key)
            if error is None:
                return self.async_create_entry(title="Camly", data={CONF_API_KEY: key, CONF_BASE_URL: DEFAULT_BASE_URL})
            errors["base"] = error
        return self.async_show_form(step_id="user", data_schema=KEY_SCHEMA, errors=errors,
                                    description_placeholders={"url": "https://platform.camly.ai"})

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            key = user_input[CONF_API_KEY].strip()
            error = await self._check(key)
            if error is None:
                return self.async_update_reload_and_abort(self._get_reauth_entry(), data_updates={CONF_API_KEY: key})
            errors["base"] = error
        return self.async_show_form(step_id="reauth_confirm", data_schema=KEY_SCHEMA, errors=errors)

    @classmethod
    @callback
    def async_get_supported_subentry_types(cls, config_entry: ConfigEntry) -> dict[str, type[ConfigSubentryFlow]]:
        return {SUBENTRY_WATCH: WatchFlow}


def _watch_schema(defaults: Mapping[str, Any], with_name: bool) -> vol.Schema:
    fields: dict[Any, Any] = {}
    if with_name:
        fields[vol.Required(CONF_NAME)] = selector.TextSelector()
    fields.update({
        vol.Required(CONF_CAMERA, default=defaults.get(CONF_CAMERA, vol.UNDEFINED)):
            selector.EntitySelector(selector.EntitySelectorConfig(domain="camera")),
        vol.Required(CONF_KIND, default=defaults.get(CONF_KIND, KIND_ASK)):
            selector.SelectSelector(selector.SelectSelectorConfig(options=KINDS, translation_key="kind",
                                                                  mode=selector.SelectSelectorMode.LIST)),
        vol.Required(CONF_QUESTION, default=defaults.get(CONF_QUESTION, vol.UNDEFINED)):
            selector.TextSelector(selector.TextSelectorConfig(multiline=True)),
        vol.Required(CONF_INTERVAL, default=defaults.get(CONF_INTERVAL, DEFAULT_INTERVAL)):
            selector.NumberSelector(selector.NumberSelectorConfig(min=MIN_INTERVAL, max=MAX_INTERVAL, step=1,
                                                                  unit_of_measurement="min", mode=selector.NumberSelectorMode.BOX)),
        vol.Optional(CONF_ONLY_WHEN, description={"suggested_value": defaults.get(CONF_ONLY_WHEN)}):
            selector.EntitySelector(selector.EntitySelectorConfig(
                domain=["binary_sensor", "input_boolean", "switch", "schedule", "person", "cover", "group"])),
        vol.Required(CONF_THRESHOLD, default=defaults.get(CONF_THRESHOLD, DEFAULT_THRESHOLD)):
            selector.NumberSelector(selector.NumberSelectorConfig(min=0.1, max=1, step=0.05, mode=selector.NumberSelectorMode.SLIDER)),
    })
    return vol.Schema(fields)


def _clean(user_input: dict[str, Any]) -> tuple[dict[str, Any], str | None]:
    """(the watch's data, an error key or None)."""
    data = {k: v for k, v in user_input.items() if k != CONF_NAME and v not in (None, "")}
    question = str(data.get(CONF_QUESTION, "")).strip()
    if not 3 <= len(question) <= 300:
        return data, "question_length"
    data[CONF_QUESTION] = question
    data[CONF_INTERVAL] = int(data.get(CONF_INTERVAL, DEFAULT_INTERVAL))
    return data, None


class WatchFlow(ConfigSubentryFlow):
    """Add or change a watch."""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            data, error = _clean(user_input)
            if error is None:
                return self.async_create_entry(title=user_input[CONF_NAME].strip() or data[CONF_QUESTION][:40], data=data)
            errors["base"] = error
        return self.async_show_form(step_id="user", data_schema=_watch_schema(user_input or {}, True), errors=errors)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        subentry = self._get_reconfigure_subentry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data, error = _clean(user_input)
            if error is None:
                return self.async_update_and_abort(self._get_entry(), subentry, data=data)
            errors["base"] = error
        return self.async_show_form(step_id="reconfigure", data_schema=_watch_schema(user_input or subentry.data, False), errors=errors)
