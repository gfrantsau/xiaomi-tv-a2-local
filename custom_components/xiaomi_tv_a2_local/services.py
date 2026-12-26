from __future__ import annotations

import voluptuous as vol
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er

from .const import (
    ATTR_APP,
    ATTR_DELAY,
    ATTR_DIRECTION,
    ATTR_HOLD,
    ATTR_KEY,
    ATTR_NUM_REPEATS,
    ATTR_TEXT,
    DIRECTION_SHORT,
    DOMAIN,
    KEY_ALIASES,
    SERVICE_LAUNCH_APP,
    SERVICE_RECONNECT,
    SERVICE_SEND_KEY,
    SERVICE_SEND_TEXT,
)

_SERVICE_ENTITY_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_ENTITY_ID): cv.entity_ids,
    }
)

_SEND_KEY_SCHEMA = vol.All(
    _SERVICE_ENTITY_SCHEMA.extend(
        {
            vol.Required(ATTR_KEY): vol.Any(str, int),
            vol.Optional(ATTR_DIRECTION, default=DIRECTION_SHORT): str,
            vol.Optional(ATTR_NUM_REPEATS, default=1): vol.All(vol.Coerce(int), vol.Range(min=1, max=50)),
            vol.Optional(ATTR_DELAY, default=0.0): vol.All(vol.Coerce(float), vol.Range(min=0, max=10)),
            vol.Optional(ATTR_HOLD, default=0.0): vol.All(vol.Coerce(float), vol.Range(min=0, max=10)),
        }
    )
)

_SEND_TEXT_SCHEMA = _SERVICE_ENTITY_SCHEMA.extend(
    {vol.Required(ATTR_TEXT): str}
)

_LAUNCH_APP_SCHEMA = _SERVICE_ENTITY_SCHEMA.extend(
    {vol.Required(ATTR_APP): str}
)

async def async_setup_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_SEND_KEY):
        return

    async def resolve(call: ServiceCall):
        registry = er.async_get(hass)
        for entity_id in call.data[ATTR_ENTITY_ID]:
            entity = registry.async_get(entity_id)
            if not entity or entity.config_entry_id is None:
                continue
            api = hass.data[DOMAIN].get(entity.config_entry_id)
            if api is not None:
                yield api

    async def send_key(call: ServiceCall) -> None:
        key = call.data[ATTR_KEY]
        if isinstance(key, str):
            key = KEY_ALIASES.get(key.upper(), key)
        async for api in resolve(call):
            await api.async_send_key(
                key,
                direction=call.data[ATTR_DIRECTION].upper(),
                num_repeats=call.data[ATTR_NUM_REPEATS],
                delay=call.data[ATTR_DELAY],
                hold=call.data[ATTR_HOLD],
            )

    async def send_text(call: ServiceCall) -> None:
        async for api in resolve(call):
            await api.async_send_text(call.data[ATTR_TEXT])

    async def launch_app(call: ServiceCall) -> None:
        async for api in resolve(call):
            await api.async_launch_app(call.data[ATTR_APP])

    async def reconnect(call: ServiceCall) -> None:
        async for api in resolve(call):
            await api.async_reconnect()

    hass.services.async_register(DOMAIN, SERVICE_SEND_KEY, send_key, schema=_SEND_KEY_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_SEND_TEXT, send_text, schema=_SEND_TEXT_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_LAUNCH_APP, launch_app, schema=_LAUNCH_APP_SCHEMA)
    hass.services.async_register(
        DOMAIN,
        SERVICE_RECONNECT,
        reconnect,
        schema=_SERVICE_ENTITY_SCHEMA,
    )
