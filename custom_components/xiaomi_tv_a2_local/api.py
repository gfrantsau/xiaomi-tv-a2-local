from __future__ import annotations

import asyncio
import hashlib
import ssl
from pathlib import Path
from typing import Any

from androidtvremote2 import AndroidTVRemote, CannotConnect, ConnectionClosed, InvalidAuth
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send

from .const import (
    CONF_ENABLE_IME,
    CONF_ENABLE_VOICE,
    DEFAULT_ENABLE_IME,
    DEFAULT_ENABLE_VOICE,
    DOMAIN,
)


class XiaomiTVA2Remote(AndroidTVRemote):
    """Android TV Remote client with Xiaomi-compatible TLS 1.2."""

    async def _create_ssl_context(self) -> ssl.SSLContext:
        if self._ssl_context:
            return self._ssl_context

        def load_context() -> ssl.SSLContext:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.maximum_version = ssl.TLSVersion.TLSv1_2
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
            context.load_cert_chain(self._certfile, self._keyfile)
            return context

        try:
            self._ssl_context = await asyncio.get_running_loop().run_in_executor(
                None,
                load_context,
            )
        except FileNotFoundError as exc:
            raise InvalidAuth from exc
        return self._ssl_context


class XiaomiTVA2Api:
    def __init__(self, hass: HomeAssistant, entry) -> None:
        self.hass = hass
        self.entry = entry
        self.host = entry.data["host"]
        self.mac = entry.data["mac"]
        self._available = False
        self._lock = asyncio.Lock()

        root = Path(hass.config.path(DOMAIN, "certificates"))
        root.mkdir(parents=True, exist_ok=True)
        identity = hashlib.sha256(self.mac.lower().encode()).hexdigest()[:16]
        self.certfile = root / f"{identity}.pem"
        self.keyfile = root / f"{identity}.key"

        loop = asyncio.get_running_loop()
        self.client = XiaomiTVA2Remote(
            client_name="Home Assistant - Xiaomi TV A2 Local",
            certfile=str(self.certfile),
            keyfile=str(self.keyfile),
            host=self.host,
            loop=loop,
            enable_ime=entry.options.get(CONF_ENABLE_IME, DEFAULT_ENABLE_IME),
            enable_voice=entry.options.get(CONF_ENABLE_VOICE, DEFAULT_ENABLE_VOICE),
        )
        self.client.add_is_on_updated_callback(self._handle_state)
        self.client.add_current_app_updated_callback(self._handle_state)
        self.client.add_volume_info_updated_callback(self._handle_state)
        self.client.add_is_available_updated_callback(self._handle_available)

    @property
    def signal(self) -> str:
        return f"{DOMAIN}_update_{self.entry.entry_id}"

    @property
    def available(self) -> bool:
        return self._available

    @property
    def is_on(self) -> bool | None:
        return self.client.is_on

    @property
    def current_app(self) -> str | None:
        return self.client.current_app

    @property
    def volume_info(self) -> dict[str, Any] | None:
        info = self.client.volume_info
        return dict(info) if info else None

    @property
    def device_info(self) -> dict[str, Any] | None:
        info = self.client.device_info
        return dict(info) if info else None

    @property
    def is_voice_enabled(self) -> bool | None:
        return self.client.is_voice_enabled

    async def async_setup(self) -> None:
        await self.client.async_generate_cert_if_missing()
        try:
            await self.client.async_connect()
        except InvalidAuth:
            raise
        except (CannotConnect, ConnectionClosed):
            self._available = False
            raise
        self._available = True
        self.client.keep_reconnecting(self._handle_reauth)
        self._notify()

    async def async_unload(self) -> None:
        async with self._lock:
            self.client.disconnect()
            self._available = False
        self._notify()

    async def async_reconnect(self) -> None:
        async with self._lock:
            self.client.disconnect()
            await self.client.async_connect()
            self._available = True
            self.client.keep_reconnecting(self._handle_reauth)
        self._notify()

    async def async_send_key(
        self,
        key: str | int,
        *,
        direction: str = "SHORT",
        num_repeats: int = 1,
        delay: float = 0.0,
        hold: float = 0.0,
    ) -> None:
        if not self._available:
            raise ConnectionClosed("The TV remote session is not available")
        if num_repeats < 1:
            raise ValueError("num_repeats must be at least 1")
        for _ in range(num_repeats):
            if hold > 0:
                self.client.send_key_command(key, "START_LONG")
                await asyncio.sleep(hold)
                self.client.send_key_command(key, "END_LONG")
            else:
                self.client.send_key_command(key, direction)
            if delay > 0:
                await asyncio.sleep(delay)

    async def async_send_text(self, text: str) -> None:
        if not self._available:
            raise ConnectionClosed("The TV remote session is not available")
        if not text:
            raise ValueError("text must not be empty")
        self.client.send_text(text)

    async def async_launch_app(self, app: str) -> None:
        if not self._available:
            raise ConnectionClosed("The TV remote session is not available")
        if not app:
            raise ValueError("app must not be empty")
        self.client.send_launch_app_command(app)

    async def async_set_volume_level(self, level: float) -> None:
        if not 0 <= level <= 1:
            raise ValueError("volume must be between 0 and 1")
        info = self.volume_info
        if not info or not info.get("max"):
            raise ConnectionClosed("The TV has not reported volume information")
        current = int(info["level"])
        target = round(level * int(info["max"]))
        delta = target - current
        key = "VOLUME_UP" if delta > 0 else "VOLUME_DOWN"
        for _ in range(abs(delta)):
            self.client.send_key_command(key)
            await asyncio.sleep(0.03)

    async def async_mute(self, mute: bool) -> None:
        info = self.volume_info
        if info and bool(info.get("muted")) == mute:
            return
        self.client.send_key_command("VOLUME_MUTE")

    async def async_media_key(self, key: str) -> None:
        await self.async_send_key(key)

    async def async_diagnostics(self) -> dict[str, Any]:
        return {
            "host": self.host,
            "mac": self.mac,
            "available": self.available,
            "is_on": self.is_on,
            "current_app": self.current_app,
            "volume": self.volume_info,
            "device_info": self.device_info,
            "voice_enabled": self.is_voice_enabled,
        }

    @callback
    def _handle_state(self, *_args: Any) -> None:
        self._notify()

    @callback
    def _handle_available(self, available: bool) -> None:
        self._available = available
        self._notify()

    @callback
    def _handle_reauth(self) -> None:
        self._available = False
        self._notify()
        self.entry.async_start_reauth(self.hass)

    @callback
    def _notify(self) -> None:
        async_dispatcher_send(self.hass, self.signal)
