# Xiaomi TV A2 Local for Home Assistant

A native Home Assistant custom integration for Xiaomi TV A2 televisions using Xiaomi's local MiLink protocol when available, with Android TV Remote v2 as the fallback.

The integration is deliberately independent of Xiaomi Cloud, Mi Home and ADB. Home Assistant connects directly to the TV on the LAN. It prefers MiLink on TCP 6091, which requires no pairing, and falls back to Android TV Remote v2 with a persistent local client certificate when MiLink is unavailable.

Xiaomi TV A2 units can identify themselves to Android TV services as "MiTV-MOOQ1" (platform "tarzan"). This is the internal platform identifier and does not change the integration's Xiaomi TV A2 target.

## What it provides

The main TV entity exposes:

- power on and standby
- volume up and down
- volume readback and mute state
- best-effort absolute volume setting
- play, pause, stop, next and previous media keys
- application and deep-link launching
- current foreground Android TV application
- local protocol and connection diagnostics

The dedicated remote entity exposes the Android TV Remote key space directly. That means automations can send navigation, TV input, guide, settings, assistant, channel, media, power and other Android key codes without an intermediary service.

Convenience button entities are also created for the most common remote actions.

Text input is available through the integration service when the Android TV input method capability is negotiated.

## Local-only architecture

The integration uses two local protocols:

- TCP 6091 for Xiaomi MiLink when the service is available; no pairing is required
- TCP 6467 for Android TV Remote pairing when MiLink is unavailable
- TCP 6466 for the Android TV Remote persistent control session
- TLS 1.2 for the Android TV Remote path, matching Xiaomi's local remote service
- mDNS service discovery through the Home Assistant zeroconf integration

No inbound server is opened by this integration.

## Installation

### HACS

Add this repository as a custom repository in HACS:

https://github.com/gfrantsau/xiaomi-tv-a2-local

Select the Integration category and install Xiaomi TV A2 Local.

Restart Home Assistant.

### Manual

Copy the directory:

custom_components/xiaomi_tv_a2_local

into:

config/custom_components/

Restart Home Assistant.

## Pairing

Open Settings -> Devices & services -> Add integration and search for Xiaomi TV A2 Local.

Enter the TV's local IP address.

The TV will display an Android TV Remote pairing dialog and a six-character pairing code. Approve the request on the TV and enter the code in Home Assistant.

When MiLink is available, setup finishes without pairing. Otherwise the integration creates one persistent client certificate for the TV and keeps that identity for the later Android TV Remote control connection. The certificate is retained under the Home Assistant configuration directory. The TV can be controlled again after Home Assistant restarts without repeating the pairing process.

The integration also listens for _androidtvremote2._tcp.local. and can discover TVs automatically when the TV advertises the service.

## Configuration options

The integration has two optional protocol flags:

- Enable IME: required for text injection and useful for foreground-app reporting.
- Enable voice capability: asks the TV to negotiate Android TV Remote voice support. This does not create a microphone entity by itself.

## Entities

The device normally contains:

- media_player: the main TV entity
- remote: direct remote command entity
- button: Home, Back, Menu, Settings, Info, Guide, Input, Assistant, Mute, D-pad, media and channel controls
- diagnostic sensors: connection, current application, volume, power state and protocol information

The exact capability set is still negotiated with the TV. Unsupported protocol features are not invented by the integration.

## Services

### xiaomi_tv_a2_local.send_key

Send any Android TV Remote key.

Example:

action: xiaomi_tv_a2_local.send_key
target:
  entity_id: remote.living_room_tv_remote
data:
  key: DPAD_CENTER

Long press:

action: xiaomi_tv_a2_local.send_key
target:
  entity_id: remote.living_room_tv_remote
data:
  key: VOLUME_UP
  hold: 1.0

Repeated keys:

action: xiaomi_tv_a2_local.send_key
target:
  entity_id: remote.living_room_tv_remote
data:
  key: DPAD_RIGHT
  num_repeats: 5
  delay: 0.1

Common aliases include UP, DOWN, LEFT, RIGHT, OK, BACK, HOME, MENU, SETTINGS, GUIDE, INPUT, ASSIST, MUTE, VOL_UP, VOL_DOWN, PLAYPAUSE, STOP, NEXT and PREVIOUS.

### xiaomi_tv_a2_local.send_text

Type text into the currently focused Android TV field.

Example:

action: xiaomi_tv_a2_local.send_text
target:
  entity_id: media_player.living_room_tv
data:
  text: Stranger Things

### xiaomi_tv_a2_local.launch_app

Launch an Android TV application ID or deep link.

Examples:

action: xiaomi_tv_a2_local.launch_app
target:
  entity_id: media_player.living_room_tv
data:
  app: com.google.android.youtube.tv

or:

action: xiaomi_tv_a2_local.launch_app
target:
  entity_id: media_player.living_room_tv
data:
  app: https://www.youtube.com/

The integration also supports Home Assistant media_player.play_media with the same application or URI semantics.

### xiaomi_tv_a2_local.reconnect

Force an immediate reconnect without changing the saved pairing.

## Important protocol limits

The Android TV Remote protocol is not a universal TV control API.

It provides remote keys, power and volume information, current foreground app information, text input, application links and other negotiated features. It does not expose a universal HDMI input list or a guaranteed full playback state for every Android TV application.

Absolute volume setting is therefore implemented as a best-effort sequence of local volume key presses based on the TV's last reported volume level. The authoritative state remains the volume value reported by the TV. On MiLink-only sessions, the integration uses the already-paired Android TV Remote channel for volume telemetry when available.

Voice capability is negotiable, but a full microphone streaming pipeline is intentionally not exposed as a Home Assistant media entity in this first release.

## Troubleshooting

If pairing fails, make sure Home Assistant and the TV are on the same LAN and that the Android TV Remote Service is running.

If the TV shows a pairing request but Home Assistant cannot finish pairing, start a new pairing request from the integration.

If the TV was previously paired to an older installation and now rejects the stored identity, use the integration's re-authentication flow. The old certificate will be replaced.

If the TV's IP address changes, use the integration reconfigure flow or configure a DHCP reservation.

## Security

The client certificate and private key are stored only under the Home Assistant configuration directory. They are never exposed as entity state or diagnostics output.

This integration does not contact Xiaomi servers.

## Development

Basic local validation:

python -m compileall -q custom_components
python -m unittest discover -s tests -v

The GitHub Actions validation workflow performs the same repository-level checks plus JSON validation.

## Credits

The local protocol implementation uses the open-source androidtvremote2 library.

Project license: MIT.

## Power and standby behavior

On Xiaomi TV A2, the normal power command enters Android TV standby rather than cutting mains power. In standby the status LED and USB power behavior can change as part of the TV firmware power-management cycle; this is not the same as a full electrical power-off. Community reports for the A2 also describe standby as the normal power-button mode and confirm Wake-on-LAN support while the TV is in standby. The integration therefore treats standby as the normal OFF state and uses Wake-on-LAN to wake the TV. 
