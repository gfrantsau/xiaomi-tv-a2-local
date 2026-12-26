from __future__ import annotations

import asyncio
from typing import Any, Iterable

from homeassistant.components.remote import RemoteEntity, RemoteEntityFeature
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .api import XiaomiTVA2Api
from .const import DOMAIN, KEY_ALIASES

async def async_setup_entry(hass, entry, async_add_entities):
    api: XiaomiTVA2Api = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([XiaomiTVA2Remote(api)])

class XiaomiTVA2Remote(RemoteEntity):
    _attr_has_entity_name = True
    _attr_name = "Remote"
    _attr_supported_features = RemoteEntityFeature.ACTIVITY

    def __init__(self, api: XiaomiTVA2Api) -> None:
        self.api = api
        self._attr_unique_id = f"{api.entry.entry_id}_remote"

    @property
    def device_info(self) -> DeviceInfo:
        info = self.api.device_info or {}
        return DeviceInfo(
            identifiers={(DOMAIN, self.api.mac)},
            name=self.api.entry.data.get("name", "Xiaomi TV A2"),
            manufacturer=info.get("manufacturer") or "Xiaomi",
            model=info.get("model") or "Xiaomi TV A2",
            sw_version=info.get("sw_version"),
        )

    @property
    def available(self) -> bool:
        return self.api.available

    @property
    def current_activity(self) -> str | None:
        return self.api.current_app

    @property
    def activity_list(self) -> list[str]:
        return [self.api.current_app] if self.api.current_app else []

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        info = self.api.device_info or {}
        return {
            "host": self.api.host,
            "mac": self.api.mac,
            "protocol_model": info.get("model"),
            "protocol_software": info.get("sw_version"),
            "voice_enabled": self.api.is_voice_enabled,
        }

    async def async_turn_on(self, **kwargs: Any) -> None:
        if self.api.is_on is not True:
            await self.api.async_send_key("POWER")
        activity = kwargs.get("activity")
        if activity:
            await self.api.async_launch_app(activity)

    async def async_turn_off(self, **kwargs: Any) -> None:
        if self.api.is_on is not False:
            await self.api.async_send_key("POWER")

    async def async_send_command(self, command: Iterable[str], **kwargs: Any) -> None:
        repeats = max(1, int(kwargs.get("num_repeats", 1)))
        delay = max(0.0, float(kwargs.get("delay_secs", 0.0)))
        hold = max(0.0, float(kwargs.get("hold_secs", 0.0)))

        for _ in range(repeats):
            for raw in command:
                value = raw.strip()
                direction = "SHORT"
                parts = value.rsplit("_", 1)
                if len(parts) == 2 and parts[1].upper() in {"SHORT", "START_LONG", "END_LONG"}:
                    value, direction = parts[0], parts[1].upper()
                value = KEY_ALIASES.get(value.upper(), value)
                await self.api.async_send_key(
                    value,
                    direction=direction,
                    hold=hold,
                )
                if delay:
                    await asyncio.sleep(delay)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(self.hass, self.api.signal, self._async_state_updated)
        )

    @callback
    def _async_state_updated(self) -> None:
        self.async_write_ha_state()
