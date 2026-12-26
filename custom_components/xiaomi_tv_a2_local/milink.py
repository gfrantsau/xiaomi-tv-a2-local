from __future__ import annotations

import asyncio
import struct
from typing import Final

MILINK_PORT: Final = 6091
_FRAME_KEY: Final = 4
_FRAME_HEARTBEAT: Final = 2
_ACTION_DOWN: Final = 0
_ACTION_UP: Final = 1

KEY_CODES: Final = {
    "POWER": 26,
    "HOME": 3,
    "BACK": 4,
    "MENU": 82,
    "SETTINGS": 176,
    "INFO": 165,
    "GUIDE": 172,
    "TV_INPUT": 178,
    "DPAD_UP": 19,
    "DPAD_DOWN": 20,
    "DPAD_LEFT": 21,
    "DPAD_RIGHT": 22,
    "DPAD_CENTER": 23,
    "ENTER": 66,
    "VOLUME_UP": 24,
    "VOLUME_DOWN": 25,
    "VOLUME_MUTE": 164,
    "MEDIA_PLAY": 126,
    "MEDIA_PAUSE": 127,
    "MEDIA_PLAY_PAUSE": 85,
    "MEDIA_STOP": 86,
    "MEDIA_NEXT": 87,
    "MEDIA_PREVIOUS": 88,
    "CHANNEL_UP": 166,
    "CHANNEL_DOWN": 167,
}

class MiLinkClient:
    def __init__(self, host: str, on_available) -> None:
        self.host = host
        self._on_available = on_available
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._heartbeat_task: asyncio.Task[None] | None = None
        self._read_task: asyncio.Task[None] | None = None
        self._key_id = 0
        self.available = False
        self.is_on: bool | None = None

    async def async_connect(self) -> None:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(self.host, MILINK_PORT),
            timeout=3.0,
        )
        self._reader = reader
        self._writer = writer
        self.available = True
        self._on_available(True)
        self._heartbeat_task = asyncio.create_task(self._heartbeat_loop())
        self._read_task = asyncio.create_task(self._read_loop())

    async def async_disconnect(self) -> None:
        for task in (self._heartbeat_task, self._read_task):
            if task:
                task.cancel()
        self._heartbeat_task = None
        self._read_task = None
        if self._writer:
            self._writer.close()
            try:
                await self._writer.wait_closed()
            except Exception:
                pass
        self._writer = None
        self._reader = None
        self.available = False
        self._on_available(False)

    async def async_send_key(
        self,
        key: str | int,
        *,
        hold: float = 0.0,
    ) -> None:
        if not self._writer or self._writer.is_closing():
            raise ConnectionError("MiLink is not connected")

        key_code = self._normalize_key(key)
        if hold > 0:
            await self._send_key_event(key_code, _ACTION_DOWN, 0)
            end = asyncio.get_running_loop().time() + hold
            while asyncio.get_running_loop().time() < end:
                await asyncio.sleep(0.1)
                await self._send_key_event(key_code, _ACTION_DOWN, 0)
            await self._send_key_event(key_code, _ACTION_UP, 0)
        else:
            await self._send_key_event(key_code, _ACTION_DOWN, 0)
            await asyncio.sleep(0.03)
            await self._send_key_event(key_code, _ACTION_UP, 0)

        if key_code == KEY_CODES["POWER"]:
            self.is_on = not self.is_on if self.is_on is not None else None
            self._on_available(True)

    async def _send_key_event(self, key_code: int, action: int, repeat: int) -> None:
        self._key_id = (self._key_id + 1) & 0xFFFFFFFF
        event_time = 0
        down_time = 0
        payload = b"".join(
            (
                self._tlv_i32(1, 0),
                self._tlv_i32(2, action),
                self._tlv_i32(3, key_code),
                self._tlv_i32(4, 0),
                self._tlv_i32(5, repeat),
                self._tlv_i32(6, 0),
                self._tlv_i64(7, down_time),
                self._tlv_i64(8, event_time),
                self._tlv_i32(10, -1),
                self._tlv_i32(11, 0x101),
            )
        )
        packet = struct.pack(">BIH", 1, self._key_id, len(payload)) + payload
        frame = struct.pack(">BH", _FRAME_KEY, len(packet)) + packet
        self._writer.write(frame)
        await self._writer.drain()

    async def _heartbeat_loop(self) -> None:
        while True:
            await asyncio.sleep(5)
            if not self._writer or self._writer.is_closing():
                return
            self._writer.write(struct.pack(">BH", _FRAME_HEARTBEAT, 0))
            await self._writer.drain()

    async def _read_loop(self) -> None:
        try:
            while self._reader is not None:
                header = await self._reader.readexactly(3)
                frame_type, length = struct.unpack(">BH", header)
                payload = await self._reader.readexactly(length)
                if frame_type == _FRAME_KEY and len(payload) >= 5:
                    continue
        except (asyncio.IncompleteReadError, ConnectionError, OSError):
            pass
        finally:
            self.available = False
            self._on_available(False)

    @staticmethod
    def _normalize_key(key: str | int) -> int:
        if isinstance(key, int):
            return key
        normalized = key.upper()
        if normalized.startswith("KEYCODE_"):
            normalized = normalized[8:]
        if normalized in KEY_CODES:
            return KEY_CODES[normalized]
        raise ValueError(f"Unsupported MiLink key: {key}")

    @staticmethod
    def _tlv_i32(tag: int, value: int) -> bytes:
        return struct.pack(">Bi", tag, value)

    @staticmethod
    def _tlv_i64(tag: int, value: int) -> bytes:
        return struct.pack(">Bq", tag, value)
