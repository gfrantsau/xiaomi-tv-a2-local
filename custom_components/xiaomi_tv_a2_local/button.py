from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .api import XiaomiTVA2Api
from .const import BUTTON_COMMANDS, DOMAIN

async def async_setup_entry(hass, entry, async_add_entities):
    api: XiaomiTVA2Api = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [XiaomiTVA2Button(api, key, name, command) for key, (name, command) in BUTTON_COMMANDS.items()]
    )

class XiaomiTVA2Button(ButtonEntity):
    _attr_has_entity_name = True

    def __init__(self, api: XiaomiTVA2Api, key: str, name: str, command: str) -> None:
        self.api = api
        self._command = command
        self._attr_name = name
        self._attr_unique_id = f"{api.entry.entry_id}_{key}"

    @property
    def available(self) -> bool:
        return self.api.available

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

    async def async_press(self) -> None:
        await self.api.async_send_key(self._command)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(self.hass, self.api.signal, self._async_state_updated)
        )

    @callback
    def _async_state_updated(self) -> None:
        self.async_write_ha_state()
