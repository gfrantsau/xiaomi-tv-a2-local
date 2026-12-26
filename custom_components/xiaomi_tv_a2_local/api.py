from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import socket
import ssl
from pathlib import Path
from typing import Any

from androidtvremote2 import AndroidTVRemote, CannotConnect, ConnectionClosed, InvalidAuth
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send

from .milink import MiLinkClient
from .certificate import generate_client_certificate
from .const import (
    CONF_ENABLE_IME,
    CONF_ENABLE_VOICE,
    DEFAULT_ENABLE_IME,
    DEFAULT_ENABLE_VOICE,
    DOMAIN,
)


_LOGGER = logging.getLogger(__name__)


class XiaomiTVA2Remote(AndroidTVRemote):
    """Android TV Remote client using the TLS version required by Xiaomi TVs."""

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
            self._ssl_context = await self._loop.run_in_executor(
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
        self._power_state: bool | None = None
        self._telemetry_volume: dict[str, Any] | None = None
        self._lock = asyncio.Lock()
        self._retry_task: asyncio.Task[None] | None = None
        self._telemetry_retry_task: asyncio.Task[None] | None = None
        self._telemetry_connected = False
        self._telemetry_probe_task: asyncio.Task[None] | None = None
        self._wake_atv_power_sent = False
        self._wake_milink_power_sent = False
        self._wake_wol_count = 0

        root = Path(hass.config.path(DOMAIN, "certificates"))
        root.mkdir(parents=True, exist_ok=True)
        identity = hashlib.sha256(self.host.encode()).hexdigest()[:16]
        self.certfile = root / f"{identity}.pem"
        self.keyfile = root / f"{identity}.key"

        self.protocol = entry.data.get("protocol", "androidtv_remote")
        self.milink: MiLinkClient | None = None
        self.client_name = "Mi Remote"

        loop = asyncio.get_running_loop()
        self.client = XiaomiTVA2Remote(
            client_name=self.client_name,
            certfile=str(self.certfile),
            keyfile=str(self.keyfile),
            host=self.host,
            loop=loop,
            enable_ime=entry.options.get(CONF_ENABLE_IME, DEFAULT_ENABLE_IME),
            enable_voice=entry.options.get(CONF_ENABLE_VOICE, DEFAULT_ENABLE_VOICE),
        )
        self.client.add_is_on_updated_callback(self._handle_power_state)
        self.client.add_current_app_updated_callback(self._handle_state)
        self.client.add_volume_info_updated_callback(self._handle_volume_info)
        if self.protocol == "milink":
            self.client.add_is_available_updated_callback(self._handle_telemetry_available)
        else:
            self.client.add_is_available_updated_callback(self._handle_available)

    @property
    def signal(self) -> str:
        return f"{DOMAIN}_update_{self.entry.entry_id}"

    @property
    def can_wake(self) -> bool:
        return self._normalize_mac(self.mac) is not None

    @property
    def available(self) -> bool:
        return self._available

    @property
    def is_on(self) -> bool | None:
        if self.protocol == "milink":
            if self._power_state is not None:
                return self._power_state
            return self.milink.is_on if self.milink else None
        return self.client.is_on

    @property
    def current_app(self) -> str | None:
        if self.protocol == "milink":
            return self.client.current_app
        return self.client.current_app

    @property
    def volume_info(self) -> dict[str, Any] | None:
        if self.protocol == "milink":
            return dict(self._telemetry_volume) if self._telemetry_volume else None
        info = self.client.volume_info
        return dict(info) if info else None

    @property
    def device_info(self) -> dict[str, Any] | None:
        if self.protocol == "milink":
            info = self.client.device_info
            if info:
                return dict(info)
            return {"manufacturer": "Xiaomi", "model": "Xiaomi TV A2 (MiLink)"}
        info = self.client.device_info
        return dict(info) if info else None

    @property
    def is_voice_enabled(self) -> bool | None:
        if self.protocol == "milink" and self.client.is_voice_enabled is None:
            return False
        return self.client.is_voice_enabled

    @staticmethod
    def _read_arp_mac_sync(host: str) -> str | None:
        try:
            text = Path("/proc/net/arp").read_text(encoding="utf-8")
        except OSError:
            return None
        for line in text.splitlines()[1:]:
            fields = line.split()
            if len(fields) >= 4 and fields[0] == host and fields[2] != "0x0":
                return fields[3]
        return None

    @staticmethod
    def _normalize_mac(mac: str | None) -> str | None:
        if not mac:
            return None
        value = re.sub(r"[^0-9A-Fa-f]", "", str(mac))
        if len(value) != 12:
            return None
        return ":".join(value[i:i + 2] for i in range(0, 12, 2)).upper()

    async def _refresh_mac(self) -> None:
        if self._normalize_mac(self.mac):
            return

        arp_mac = await self.hass.async_add_executor_job(
            self._read_arp_mac_sync,
            self.host,
        )
        normalized_arp = self._normalize_mac(arp_mac)
        if normalized_arp:
            self.mac = normalized_arp
            self.hass.config_entries.async_update_entry(
                self.entry,
                data={**self.entry.data, "mac": normalized_arp},
            )
            return

        try:
            cert_exists, key_exists = await asyncio.gather(
                self.hass.async_add_executor_job(self.certfile.is_file),
                self.hass.async_add_executor_job(self.keyfile.is_file),
            )
            if not cert_exists or not key_exists:
                await self.hass.async_add_executor_job(
                    generate_client_certificate,
                    self.certfile,
                    self.keyfile,
                    self.client_name,
                )
            _, raw_mac = await self.client.async_get_name_and_mac()
        except (CannotConnect, ConnectionClosed, InvalidAuth, OSError):
            return

        mac = self._normalize_mac(raw_mac)
        if not mac:
            return

        self.mac = mac
        self.hass.config_entries.async_update_entry(
            self.entry,
            data={**self.entry.data, "mac": mac},
        )

    async def _send_wake_on_lan(self) -> bool:
        mac = self._normalize_mac(self.mac)
        if not mac:
            return False

        await self.hass.async_add_executor_job(
            self._send_wake_on_lan_sync,
            mac,
        )
        return True

    @staticmethod
    def _send_wake_on_lan_sync(mac: str) -> None:
        mac_bytes = bytes.fromhex(mac.replace(":", ""))
        packet = b"\xff" * 6 + mac_bytes * 16
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.sendto(packet, ("255.255.255.255", 9))

    async def async_turn_on(self) -> None:
        if self.is_on is True:
            return

        if self._available:
            await self.async_send_key("POWER")
            self._power_state = True
            self._notify()
            return

        await self._refresh_mac()
        self._wake_atv_power_sent = False
        self._wake_milink_power_sent = False
        self._wake_wol_count = 0

        self._power_state = False
        self._notify()
        self._start_wake_retry_task()

    async def async_turn_off(self) -> None:
        if self._available:
            await self.async_send_key("POWER")
            self._power_state = False
            self._notify()

    def _start_wake_retry_task(self) -> None:
        if self._retry_task and not self._retry_task.done():
            self._retry_task.cancel()
        self._retry_task = self.hass.async_create_task(
            self._async_wake_retry_connection()
        )

    async def _async_wake_retry_connection(self) -> None:
        deadline = asyncio.get_running_loop().time() + 40
        next_wol = asyncio.get_running_loop().time()

        while asyncio.get_running_loop().time() < deadline:
            now = asyncio.get_running_loop().time()

            if not self._telemetry_connected:
                try:
                    async with self._lock:
                        await asyncio.wait_for(
                            self.client.async_connect(),
                            timeout=5.0,
                        )
                    self._telemetry_connected = True
                    self.client.keep_reconnecting()
                    if self.client.volume_info is not None:
                        self._telemetry_volume = dict(self.client.volume_info)
                    self._start_volume_probe_task()

                    if self.client.is_on is True:
                        self._power_state = True
                        self._notify()
                        return

                    if (
                        self.client.is_on is False
                        and not self._wake_atv_power_sent
                    ):
                        self.client.send_key_command("POWER")
                        self._wake_atv_power_sent = True
                except InvalidAuth:
                    self._telemetry_connected = False
                except (CannotConnect, ConnectionClosed, TimeoutError, OSError):
                    pass

            if self._telemetry_connected:
                for _ in range(10):
                    if self.client.is_on is True:
                        self._power_state = True
                        self._notify()
                        return
                    await asyncio.sleep(0.5)

            if self.protocol == "milink" and not self._available and not self._wake_milink_power_sent:
                try:
                    async with self._lock:
                        if self.milink:
                            await self.milink.async_disconnect()
                        self.milink = MiLinkClient(
                            self.host,
                            self._handle_available,
                        )
                        await self.milink.async_connect()
                    await self.milink.async_send_key("POWER")
                    self._wake_milink_power_sent = True
                except (ConnectionError, OSError, TimeoutError):
                    pass

                await asyncio.sleep(2)

                if self._telemetry_connected and self.client.is_on is True:
                    self._power_state = True
                    self._notify()
                    return

            if now >= next_wol and self._wake_wol_count < 3:
                if await self._send_wake_on_lan():
                    self._wake_wol_count += 1
                next_wol = now + 8

            self._notify()
            await asyncio.sleep(2)

    def _start_telemetry_retry_task(self) -> None:
        if self.protocol != "milink":
            return
        if self._telemetry_retry_task and not self._telemetry_retry_task.done():
            return
        self._telemetry_retry_task = self.hass.async_create_task(
            self._async_telemetry_retry()
        )

    async def _async_telemetry_retry(self) -> None:
        for _ in range(6):
            if self.protocol != "milink" or not self._available:
                return
            if self._telemetry_connected:
                return
            await self._start_atv_telemetry()
            if self._telemetry_connected:
                self._start_volume_probe_task()
                return
            await asyncio.sleep(5)

    async def _start_atv_telemetry(self) -> None:
        if self.protocol != "milink":
            return
        try:
            cert_exists, key_exists = await asyncio.gather(
                self.hass.async_add_executor_job(self.certfile.is_file),
                self.hass.async_add_executor_job(self.keyfile.is_file),
            )
            if not cert_exists or not key_exists:
                return
            await asyncio.wait_for(self.client.async_connect(), timeout=5.0)
        except InvalidAuth:
            _LOGGER.debug(
                "Android TV Remote telemetry is not paired for %s; MiLink remains active",
                self.host,
            )
        except (CannotConnect, ConnectionClosed, TimeoutError, OSError) as exc:
            _LOGGER.debug(
                "Android TV Remote telemetry is unavailable for %s (%s: %s)",
                self.host,
                type(exc).__name__,
                str(exc) or "no error details",
            )
        else:
            self._telemetry_connected = True
            if self.client.volume_info is not None:
                self._telemetry_volume = dict(self.client.volume_info)
            self.client.keep_reconnecting()

    def _start_volume_probe_task(self) -> None:
        if self.protocol != "milink" or not self._telemetry_connected:
            return
        if self.client.volume_info is not None:
            return
        if self._telemetry_probe_task and not self._telemetry_probe_task.done():
            return
        self._telemetry_probe_task = self.hass.async_create_task(
            self._async_probe_volume()
        )

    async def _async_probe_volume(self) -> None:
        if self.client.volume_info is not None or not self._telemetry_connected:
            return

        original_volume: int | None = None

        try:
            self.client.send_key_command("VOLUME_UP")
            for _ in range(20):
                info = self.client.volume_info
                if info is not None:
                    original_volume = int(info["level"]) - 1
                    break
                if not self._telemetry_connected:
                    return
                await asyncio.sleep(0.1)

            if self.client.volume_info is None:
                self.client.send_key_command("VOLUME_DOWN")
                for _ in range(20):
                    if self.client.volume_info is not None or not self._telemetry_connected:
                        break
                    await asyncio.sleep(0.1)

            if self._telemetry_connected:
                self.client.send_key_command("VOLUME_DOWN")
                for _ in range(20):
                    if self.client.volume_info is not None:
                        break
                    await asyncio.sleep(0.1)
        except (ConnectionClosed, OSError):
            return

        if original_volume is not None:
            current = self.client.volume_info
            if current is not None:
                delta = original_volume - int(current["level"])
                key = "VOLUME_UP" if delta > 0 else "VOLUME_DOWN"
                for _ in range(abs(delta)):
                    try:
                        self.client.send_key_command(key)
                    except (ConnectionClosed, OSError):
                        return
                    await asyncio.sleep(0.05)

    async def async_setup(self) -> None:
        await self._refresh_mac()

        if self.protocol != "milink":
            try:
                reader, writer = await asyncio.wait_for(
                    asyncio.open_connection(self.host, 6091),
                    timeout=2.0,
                )
            except (ConnectionError, OSError, TimeoutError):
                reader = None
                writer = None
            if writer:
                writer.close()
                try:
                    await writer.wait_closed()
                except OSError:
                    pass
                self.protocol = "milink"
                self.hass.config_entries.async_update_entry(
                    self.entry,
                    data={**self.entry.data, "protocol": "milink"},
                )

        if self.protocol == "milink":
            self.milink = MiLinkClient(self.host, self._handle_available)
            try:
                await self.milink.async_connect()
            except (ConnectionError, OSError, TimeoutError) as exc:
                self._available = False
                raise CannotConnect(f"MiLink connection failed: {exc}") from exc
            self._start_telemetry_retry_task()
            return

        for attempt in range(3):
            try:
                await self._probe_remote_port()
                await asyncio.wait_for(self.client.async_connect(), timeout=5.0)
            except InvalidAuth:
                if attempt < 2:
                    delay = 1.0 + attempt
                    _LOGGER.warning(
                        "Xiaomi TV A2 Android TV Remote rejected the saved TLS identity "
                        "on attempt %s/3 for %s; retrying in %.1f seconds",
                        attempt + 1,
                        self.host,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue
                raise
            except (CannotConnect, ConnectionClosed, TimeoutError) as exc:
                self._available = False
                _LOGGER.info(
                    "Initial Xiaomi TV A2 Android TV Remote connection failed for %s "
                    "(%s: %s). The integration will keep retrying in the background.",
                    self.host,
                    type(exc).__name__,
                    str(exc) or "no error details",
                )
                self._start_retry_task()
                return
            else:
                self._available = True
                self.client.keep_reconnecting(self._handle_reauth)
                self._notify()
                return

    async def _probe_remote_port(self) -> None:
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, 6466),
                timeout=2.0,
            )
        except (ConnectionError, OSError, TimeoutError) as exc:
            _LOGGER.debug(
                "Xiaomi TV A2 TCP 6466 preflight failed for %s: %s",
                self.host,
                exc,
            )
            return

        writer.close()
        try:
            await writer.wait_closed()
        except OSError:
            pass
        del reader


    def _start_retry_task(self) -> None:
        if self._retry_task and not self._retry_task.done():
            return
        self._retry_task = self.hass.async_create_task(
            self._async_retry_connection()
        )

    async def _async_retry_connection(self) -> None:
        while not self._available:
            await asyncio.sleep(5)
            try:
                async with self._lock:
                    await asyncio.wait_for(self.client.async_connect(), timeout=5.0)
                self._available = True
                self.client.keep_reconnecting(self._handle_reauth)
                _LOGGER.info("Connected to Xiaomi TV A2 at %s", self.host)
                self._notify()
                return
            except InvalidAuth:
                _LOGGER.error(
                    "Xiaomi TV A2 at %s rejected the saved pairing identity",
                    self.host,
                )
                self.entry.async_start_reauth(self.hass)
                return
            except (CannotConnect, ConnectionClosed, TimeoutError) as exc:
                _LOGGER.debug(
                    "Retrying Xiaomi TV A2 control connection at %s after failure: %s",
                    self.host,
                    exc,
                )

    async def async_unload(self) -> None:
        if self.milink:
            await self.milink.async_disconnect()
            self.milink = None
        if self._retry_task:
            self._retry_task.cancel()
            self._retry_task = None
        if self._telemetry_retry_task:
            self._telemetry_retry_task.cancel()
            self._telemetry_retry_task = None
        if self._telemetry_probe_task:
            self._telemetry_probe_task.cancel()
            self._telemetry_probe_task = None
        async with self._lock:
            self.client.disconnect()
            self._available = False
        self._notify()

    async def async_reconnect(self) -> None:
        if self.protocol == "milink":
            if self.milink:
                await self.milink.async_disconnect()
            self.milink = MiLinkClient(self.host, self._handle_available)
            await self.milink.async_connect()
            self._start_telemetry_retry_task()
            return
        if self._retry_task:
            self._retry_task.cancel()
            self._retry_task = None
        async with self._lock:
            self.client.disconnect()
            await asyncio.wait_for(self.client.async_connect(), timeout=5.0)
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
        if not self._available and not self._telemetry_connected:
            raise ConnectionClosed("The TV remote session is not available")
        if self.protocol == "milink" and self.milink and self.milink.available:
            for _ in range(num_repeats):
                await self.milink.async_send_key(key, hold=hold)
                if str(key).upper().replace("KEYCODE_", "") == "POWER":
                    self._power_state = self.milink.is_on
                if delay:
                    await asyncio.sleep(delay)
            return
        if self.protocol == "milink":
            if not self._telemetry_connected:
                raise ConnectionClosed("No TV control channel is available")
            for _ in range(num_repeats):
                if hold > 0:
                    self.client.send_key_command(key, "START_LONG")
                    await asyncio.sleep(hold)
                    self.client.send_key_command(key, "END_LONG")
                else:
                    self.client.send_key_command(key, direction)
                if str(key).upper().replace("KEYCODE_", "") == "POWER":
                    self._power_state = True
                if delay:
                    await asyncio.sleep(delay)
            return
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
        if self.protocol == "milink":
            raise NotImplementedError("MiLink does not provide Android TV IME text input")
        self.client.send_text(text)

    async def async_launch_app(self, app: str) -> None:
        if not self._available:
            raise ConnectionClosed("The TV remote session is not available")
        if not app:
            raise ValueError("app must not be empty")
        if self.protocol == "milink":
            raise NotImplementedError("MiLink does not provide application launching")
        self.client.send_launch_app_command(app)

    async def async_set_volume_level(self, level: float) -> None:
        if not 0 <= level <= 1:
            raise ValueError("volume must be between 0 and 1")
        info = self.volume_info
        if self.protocol == "milink" and not info:
            raise ConnectionClosed(
                "Absolute volume is unavailable until Android TV Remote telemetry is connected"
            )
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
        if self.protocol == "milink":
            if self.milink and self.milink.available:
                await self.milink.async_send_key("VOLUME_MUTE")
                return
            if self._telemetry_connected:
                info = self.volume_info
                if info and bool(info.get("muted")) == mute:
                    return
                self.client.send_key_command("VOLUME_MUTE")
                return
            raise ConnectionClosed("No TV control channel is available")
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
    def _handle_power_state(self, is_on: bool) -> None:
        self._power_state = is_on
        self._notify()

    @callback
    def _handle_volume_info(self, volume_info: Any) -> None:
        try:
            self._telemetry_volume = dict(volume_info)
        except (TypeError, ValueError):
            self._telemetry_volume = None
        self._notify()

    @callback
    def _handle_telemetry_available(self, available: bool) -> None:
        if self.protocol != "milink":
            return
        self._telemetry_connected = available
        if available:
            if self.client.volume_info is not None:
                self._telemetry_volume = dict(self.client.volume_info)
            self._start_volume_probe_task()
        elif self._available:
            self._start_telemetry_retry_task()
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
