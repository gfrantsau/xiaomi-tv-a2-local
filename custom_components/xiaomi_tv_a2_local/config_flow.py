from __future__ import annotations

import asyncio
import hashlib
import logging
from pathlib import Path
from typing import Any

import voluptuous as vol
from androidtvremote2 import CannotConnect, ConnectionClosed, InvalidAuth
from homeassistant.config_entries import (
    SOURCE_REAUTH,
    SOURCE_RECONFIGURE,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_HOST, CONF_MAC, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

_LOGGER = logging.getLogger(__name__)

from .api import XiaomiTVA2Remote
from .certificate import generate_client_certificate
from .milink import MILINK_PORT

from .const import (
    CONF_ENABLE_IME,
    CONF_ENABLE_VOICE,
    DEFAULT_ENABLE_IME,
    DEFAULT_ENABLE_VOICE,
    DOMAIN,
)

class XiaomiTVA2ConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1
    MINOR_VERSION = 0

    _host: str
    _name: str
    _mac: str
    _api: XiaomiTVA2Remote
    _certfile: Path
    _keyfile: Path

    @staticmethod
    def _client_name() -> str:
        return "Mi Remote"

    def _paths(self, host: str) -> tuple[Path, Path]:
        root = Path(self.hass.config.path(DOMAIN, "certificates"))
        identity = hashlib.sha256(host.encode()).hexdigest()[:16]
        return root / f"{identity}.pem", root / f"{identity}.key"


    async def _has_milink(self) -> bool:
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(self._host, MILINK_PORT),
                timeout=2.0,
            )
        except (ConnectionError, OSError, TimeoutError):
            return False
        writer.close()
        try:
            await writer.wait_closed()
        except OSError:
            pass
        return True

    async def _prepare_pairing(self, *, reset_certificate: bool = False) -> None:
        self._certfile, self._keyfile = self._paths(self._host)
        if reset_certificate or self.source not in {SOURCE_REAUTH, SOURCE_RECONFIGURE}:
            await self.hass.async_add_executor_job(self._certfile.unlink, True)
            await self.hass.async_add_executor_job(self._keyfile.unlink, True)

        cert_exists, key_exists = await asyncio.gather(
            self.hass.async_add_executor_job(self._certfile.is_file),
            self.hass.async_add_executor_job(self._keyfile.is_file),
        )
        if not cert_exists or not key_exists:
            await self.hass.async_add_executor_job(
                generate_client_certificate,
                self._certfile,
                self._keyfile,
                self._client_name(),
            )

        loop = asyncio.get_running_loop()
        self._api = XiaomiTVA2Remote(
            client_name=self._client_name(),
            certfile=str(self._certfile),
            keyfile=str(self._keyfile),
            host=self._host,
            loop=loop,
            enable_ime=False,
        )

        self._name, raw_mac = await self._api.async_get_name_and_mac()
        self._mac = format_mac(raw_mac) or raw_mac
        await self.async_set_unique_id(self._mac)

        if self.source not in {SOURCE_REAUTH, SOURCE_RECONFIGURE}:
            self._abort_if_unique_id_configured(updates={CONF_HOST: self._host})

        await self._api.async_start_pairing()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._host = user_input[CONF_HOST].strip()
            try:
                if await self._has_milink():
                    name = "Xiaomi TV A2"
                    mac = self._host

                    try:
                        self._certfile, self._keyfile = self._paths(self._host)
                        cert_exists, key_exists = await asyncio.gather(
                            self.hass.async_add_executor_job(self._certfile.is_file),
                            self.hass.async_add_executor_job(self._keyfile.is_file),
                        )
                        if not cert_exists or not key_exists:
                            await self.hass.async_add_executor_job(
                                generate_client_certificate,
                                self._certfile,
                                self._keyfile,
                                self._client_name(),
                            )

                        loop = asyncio.get_running_loop()
                        api = XiaomiTVA2Remote(
                            client_name=self._client_name(),
                            certfile=str(self._certfile),
                            keyfile=str(self._keyfile),
                            host=self._host,
                            loop=loop,
                            enable_ime=False,
                        )
                        name, raw_mac = await api.async_get_name_and_mac()
                        mac = format_mac(raw_mac) or raw_mac
                    except (CannotConnect, ConnectionClosed, InvalidAuth, OSError):
                        _LOGGER.debug(
                            "Could not read the Xiaomi TV MAC from Android TV Remote "
                            "during MiLink setup for %s; continuing without it",
                            self._host,
                        )

                    if mac != self._host:
                        await self.async_set_unique_id(mac)
                    else:
                        await self.async_set_unique_id(f"milink-{self._host}")

                    self._abort_if_unique_id_configured(updates={CONF_HOST: self._host})
                    self._name = name or "Xiaomi TV A2"
                    return self.async_create_entry(
                        title=self._name,
                        data={
                            CONF_HOST: self._host,
                            CONF_NAME: self._name,
                            CONF_MAC: mac,
                            "protocol": "milink",
                        },
                    )
                await self._prepare_pairing()
                return await self.async_step_pair()
            except (CannotConnect, ConnectionClosed, InvalidAuth):
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected Xiaomi TV A2 setup error in user step")
                errors["base"] = "pairing_failed"
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_HOST): str}),
            errors=errors,
        )

    async def async_step_pair(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                await self._api.async_finish_pairing(user_input["pin"].strip())
            except InvalidAuth:
                errors["base"] = "invalid_pin"
            except ConnectionClosed:
                try:
                    await self._api.async_start_pairing()
                except (CannotConnect, ConnectionClosed):
                    return self.async_abort(reason="cannot_connect")
            except Exception:
                _LOGGER.exception("Unexpected Xiaomi TV A2 pairing error")
                errors["base"] = "pairing_failed"
            else:
                if self.source == SOURCE_REAUTH:
                    return self.async_update_reload_and_abort(self._get_reauth_entry())
                if self.source == SOURCE_RECONFIGURE:
                    entry = self._get_reconfigure_entry()
                    return self.async_update_reload_and_abort(
                        entry,
                        data={CONF_HOST: self._host, CONF_NAME: self._name, CONF_MAC: self._mac},
                    )
                return self.async_create_entry(
                    title=self._name or "Xiaomi TV A2",
                    data={
                        CONF_HOST: self._host,
                        CONF_NAME: self._name,
                        CONF_MAC: self._mac,
                        "protocol": "androidtv_remote",
                    },
                )

        return self.async_show_form(
            step_id="pair",
            data_schema=vol.Schema({vol.Required("pin"): str}),
            description_placeholders={"name": self._name or "Xiaomi TV A2"},
            errors=errors,
        )

    async def async_step_zeroconf(self, discovery_info: ZeroconfServiceInfo) -> ConfigFlowResult:
        self._host = discovery_info.host
        self._name = discovery_info.name.removesuffix("._androidtvremote2._tcp.local.")
        raw_mac = discovery_info.properties.get("bt")
        if isinstance(raw_mac, bytes):
            raw_mac = raw_mac.decode(errors="ignore")
        if raw_mac:
            self._mac = format_mac(str(raw_mac)) or str(raw_mac)
        else:
            return self.async_abort(reason="cannot_connect")
        await self.async_set_unique_id(self._mac)
        self._abort_if_unique_id_configured(updates={CONF_HOST: self._host})
        self.context["title_placeholders"] = {"name": self._name}
        return await self.async_step_zeroconf_confirm()

    async def async_step_zeroconf_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            try:
                await self._prepare_pairing()
                return await self.async_step_pair()
            except (CannotConnect, ConnectionClosed, InvalidAuth):
                return self.async_abort(reason="cannot_connect")
            except Exception:
                _LOGGER.exception("Unexpected Xiaomi TV A2 setup error in zeroconf confirmation")
                return self.async_abort(reason="pairing_failed")
        return self.async_show_form(
            step_id="zeroconf_confirm",
            description_placeholders={"name": self._name},
        )

    async def async_step_reauth(self, _: dict[str, Any]) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        self._host = entry.data[CONF_HOST]
        self._name = entry.data.get(CONF_NAME, "Xiaomi TV A2")
        self._mac = entry.data[CONF_MAC]
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            try:
                await self._prepare_pairing(reset_certificate=True)
                return await self.async_step_pair()
            except (CannotConnect, ConnectionClosed, InvalidAuth):
                return self.async_abort(reason="cannot_connect")
            except Exception:
                _LOGGER.exception("Unexpected Xiaomi TV A2 setup error in reauth confirmation")
                return self.async_abort(reason="pairing_failed")
        return self.async_show_form(
            step_id="reauth_confirm",
            description_placeholders={"name": self._name},
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            self._host = user_input[CONF_HOST].strip()
            try:
                await self._prepare_pairing()
                return await self.async_step_pair()
            except (CannotConnect, ConnectionClosed, InvalidAuth):
                return self.async_abort(reason="cannot_connect")
            except Exception:
                _LOGGER.exception("Unexpected Xiaomi TV A2 setup error in reconfigure")
                return self.async_abort(reason="pairing_failed")
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema({vol.Required(CONF_HOST, default=entry.data[CONF_HOST]): str}),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return XiaomiTVA2OptionsFlow()

class XiaomiTVA2OptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ENABLE_IME, default=DEFAULT_ENABLE_IME): bool,
                    vol.Required(CONF_ENABLE_VOICE, default=DEFAULT_ENABLE_VOICE): bool,
                }
            ),
        )
