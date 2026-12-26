from __future__ import annotations

from typing import Any

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.const import ATTR_MEDIA_CONTENT_ID
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .api import XiaomiTVA2Api
from .const import DOMAIN

async def async_setup_entry(hass, entry, async_add_entities):
    api: XiaomiTVA2Api = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([XiaomiTVA2MediaPlayer(api)])

class XiaomiTVA2MediaPlayer(MediaPlayerEntity):
    _attr_has_entity_name = True
    _attr_name = "TV"
    _attr_device_class = MediaPlayerDeviceClass.TV
    _attr_supported_features = (
        MediaPlayerEntityFeature.TURN_ON
        | MediaPlayerEntityFeature.TURN_OFF
        | MediaPlayerEntityFeature.VOLUME_STEP
        | MediaPlayerEntityFeature.VOLUME_SET
        | MediaPlayerEntityFeature.VOLUME_MUTE
        | MediaPlayerEntityFeature.PLAY
        | MediaPlayerEntityFeature.PAUSE
        | MediaPlayerEntityFeature.STOP
        | MediaPlayerEntityFeature.NEXT_TRACK
        | MediaPlayerEntityFeature.PREVIOUS_TRACK
        | MediaPlayerEntityFeature.PLAY_MEDIA
    )

    def __init__(self, api: XiaomiTVA2Api) -> None:
        self.api = api
        self._attr_unique_id = f"{api.entry.entry_id}_media_player"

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
    def state(self) -> MediaPlayerState | None:
        if self.api.is_on is True:
            return MediaPlayerState.ON
        if self.api.is_on is False:
            return MediaPlayerState.OFF
        return None

    @property
    def volume_level(self) -> float | None:
        info = self.api.volume_info
        if not info or not info.get("max"):
            return None
        return float(info["level"]) / float(info["max"])

    @property
    def is_volume_muted(self) -> bool | None:
        info = self.api.volume_info
        return bool(info["muted"]) if info else None

    @property
    def source(self) -> str | None:
        return self.api.current_app

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        info = self.api.device_info or {}
        volume = self.api.volume_info or {}
        return {
            "host": self.api.host,
            "mac": self.api.mac,
            "current_app": self.api.current_app,
            "volume_level_raw": volume.get("level"),
            "volume_max": volume.get("max"),
            "voice_enabled": self.api.is_voice_enabled,
            "protocol_model": info.get("model"),
            "protocol_software": info.get("sw_version"),
        }

    async def async_turn_on(self, **kwargs: Any) -> None:
        if self.api.is_on is not True:
            await self.api.async_send_key("POWER")

    async def async_turn_off(self, **kwargs: Any) -> None:
        if self.api.is_on is not False:
            await self.api.async_send_key("POWER")

    async def async_volume_up(self) -> None:
        await self.api.async_send_key("VOLUME_UP")

    async def async_volume_down(self) -> None:
        await self.api.async_send_key("VOLUME_DOWN")

    async def async_set_volume_level(self, volume: float) -> None:
        await self.api.async_set_volume_level(volume)

    async def async_mute_volume(self, mute: bool) -> None:
        await self.api.async_mute(mute)

    async def async_media_play(self) -> None:
        await self.api.async_media_key("MEDIA_PLAY")

    async def async_media_pause(self) -> None:
        await self.api.async_media_key("MEDIA_PAUSE")

    async def async_media_stop(self) -> None:
        await self.api.async_media_key("MEDIA_STOP")

    async def async_media_next_track(self) -> None:
        await self.api.async_media_key("MEDIA_NEXT")

    async def async_media_previous_track(self) -> None:
        await self.api.async_media_key("MEDIA_PREVIOUS")

    async def async_play_media(self, media_type: str, media_id: str, **kwargs: Any) -> None:
        if media_id:
            await self.api.async_launch_app(media_id)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(self.hass, self.api.signal, self._async_state_updated)
        )

    @callback
    def _async_state_updated(self) -> None:
        self.async_write_ha_state()
