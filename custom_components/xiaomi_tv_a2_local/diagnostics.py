from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry

from .api import XiaomiTVA2Api
from .const import DOMAIN

async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict:
    api: XiaomiTVA2Api = hass.data[DOMAIN][entry.entry_id]
    return await api.async_diagnostics()
