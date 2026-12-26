from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .api import XiaomiTVA2Api
from .const import DOMAIN

SENSORS = (
    ("connection", "Connection", "mdi:lan-connect"),
    ("application", "Current application", "mdi:application"),
    ("volume", "Volume", "mdi:volume-high"),
    ("power", "Power state", "mdi:power"),
    ("protocol", "Protocol", "mdi:remote"),
)

async def async_setup_entry(hass, entry, async_add_entities):
    api: XiaomiTVA2Api = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([XiaomiTVA2Sensor(api, key, name, icon) for key, name, icon in SENSORS])

class XiaomiTVA2Sensor(SensorEntity):
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, api: XiaomiTVA2Api, key: str, name: str, icon: str) -> None:
        self.api = api
        self._key = key
        self._attr_name = name
        self._attr_icon = icon
        self._attr_unique_id = f"{api.entry.entry_id}_{key}_sensor"
        if key == "volume":
            self._attr_native_unit_of_measurement = "%"
            self._attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def available(self) -> bool:
        return True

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

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(self.hass, self.api.signal, self._async_state_updated)
        )

    @callback
    def _async_state_updated(self) -> None:
        self.async_write_ha_state()

    @property
    def native_value(self) -> Any:
        if self._key == "connection":
            return "connected" if self.api.available else "disconnected"
        if self._key == "application":
            return self.api.current_app
        if self._key == "volume":
            info = self.api.volume_info
            if not info or not info.get("max"):
                return None
            return round(float(info["level"]) * 100 / float(info["max"]), 1)
        if self._key == "power":
            if self.api.is_on is None:
                return None
            return "on" if self.api.is_on else "off"
        if self._key == "protocol":
            info = self.api.device_info or {}
            return info.get("sw_version") or info.get("model")
        return None


