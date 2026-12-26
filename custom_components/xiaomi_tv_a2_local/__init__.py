from __future__ import annotations

from androidtvremote2 import InvalidAuth
import logging
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import config_validation as cv

from .api import XiaomiTVA2Api
from .const import DOMAIN
from .services import async_setup_services

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema

PLATFORMS: list[Platform] = [
    Platform.MEDIA_PLAYER,
    Platform.REMOTE,
    Platform.BUTTON,
    Platform.SENSOR,
]

async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    hass.data.setdefault(DOMAIN, {})
    await async_setup_services(hass)
    return True

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    api = XiaomiTVA2Api(hass, entry)
    try:
        await api.async_setup()
    except InvalidAuth as exc:
        _LOGGER.warning("Xiaomi TV A2 authentication failed during setup for %s", entry.title)
        raise ConfigEntryAuthFailed("The TV rejected the saved pairing") from exc
    except Exception:
        _LOGGER.exception("Unexpected Xiaomi TV A2 setup error for %s", entry.title)
        raise

    hass.data[DOMAIN][entry.entry_id] = api
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True

async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    api: XiaomiTVA2Api = hass.data[DOMAIN].pop(entry.entry_id)
    await api.async_unload()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
