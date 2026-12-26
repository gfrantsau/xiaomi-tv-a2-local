from typing import Final

DOMAIN: Final = "xiaomi_tv_a2_local"
NAME: Final = "Xiaomi TV A2 Local"
VERSION: Final = "1.0.13"

CONF_ENABLE_IME: Final = "enable_ime"
CONF_ENABLE_VOICE: Final = "enable_voice"
DEFAULT_ENABLE_IME: Final = True
DEFAULT_ENABLE_VOICE: Final = False

SERVICE_SEND_KEY: Final = "send_key"
SERVICE_SEND_TEXT: Final = "send_text"
SERVICE_LAUNCH_APP: Final = "launch_app"
SERVICE_RECONNECT: Final = "reconnect"

ATTR_KEY: Final = "key"
ATTR_DIRECTION: Final = "direction"
ATTR_NUM_REPEATS: Final = "num_repeats"
ATTR_DELAY: Final = "delay"
ATTR_HOLD: Final = "hold"
ATTR_TEXT: Final = "text"
ATTR_APP: Final = "app"

DIRECTION_SHORT: Final = "SHORT"
DIRECTION_START_LONG: Final = "START_LONG"
DIRECTION_END_LONG: Final = "END_LONG"

KEY_ALIASES: Final = {
    "UP": "DPAD_UP",
    "DOWN": "DPAD_DOWN",
    "LEFT": "DPAD_LEFT",
    "RIGHT": "DPAD_RIGHT",
    "OK": "DPAD_CENTER",
    "CENTER": "DPAD_CENTER",
    "SELECT": "DPAD_CENTER",
    "ENTER": "ENTER",
    "BACK": "BACK",
    "HOME": "HOME",
    "MENU": "MENU",
    "SETTINGS": "SETTINGS",
    "INFO": "INFO",
    "GUIDE": "GUIDE",
    "INPUT": "TV_INPUT",
    "ASSIST": "ASSIST",
    "MUTE": "VOLUME_MUTE",
    "VOL_UP": "VOLUME_UP",
    "VOL_DOWN": "VOLUME_DOWN",
    "PLAYPAUSE": "MEDIA_PLAY_PAUSE",
    "PLAY_PAUSE": "MEDIA_PLAY_PAUSE",
    "PLAY": "MEDIA_PLAY",
    "PAUSE": "MEDIA_PAUSE",
    "STOP": "MEDIA_STOP",
    "NEXT": "MEDIA_NEXT",
    "PREVIOUS": "MEDIA_PREVIOUS",
    "CHANNEL_UP": "CHANNEL_UP",
    "CHANNEL_DOWN": "CHANNEL_DOWN",
}

BUTTON_COMMANDS: Final = {
    "home": ("Home", "HOME"),
    "back": ("Back", "BACK"),
    "menu": ("Menu", "MENU"),
    "settings": ("Settings", "SETTINGS"),
    "info": ("Info", "INFO"),
    "guide": ("Guide", "GUIDE"),
    "input": ("Input", "TV_INPUT"),
    "assistant": ("Assistant", "ASSIST"),
    "mute": ("Mute", "VOLUME_MUTE"),
    "up": ("Up", "DPAD_UP"),
    "down": ("Down", "DPAD_DOWN"),
    "left": ("Left", "DPAD_LEFT"),
    "right": ("Right", "DPAD_RIGHT"),
    "select": ("Select", "DPAD_CENTER"),
    "play_pause": ("Play/Pause", "MEDIA_PLAY_PAUSE"),
    "stop": ("Stop", "MEDIA_STOP"),
    "previous": ("Previous", "MEDIA_PREVIOUS"),
    "next": ("Next", "MEDIA_NEXT"),
    "channel_up": ("Channel Up", "CHANNEL_UP"),
    "channel_down": ("Channel Down", "CHANNEL_DOWN"),
}
