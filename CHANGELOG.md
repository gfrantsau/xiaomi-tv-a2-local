# Changelog

## 1.0.3 - 2026-12-26

- Treat a successful Android TV Remote pairing acknowledgement as the successful config-flow result.
- Move the TCP 6466 control connection to normal config-entry setup instead of failing pairing on an immediate control handshake.
- Match Home Assistant's Android TV Remote config-flow behavior.

## 1.0.2 - 2026-12-26

- Remove orphaned client certificates before a new initial pairing attempt.

## 1.0.1 - 2026-12-26

- Pin the Xiaomi A2 Android TV Remote TLS transport to TLS 1.2, matching the TV's local remote service.
- Use the Xiaomi-compatible client for probing and pairing.
- Verify the local control channel on TCP 6466 immediately after successful pairing.
- Replace unhandled pairing exceptions with an actionable Home Assistant config-flow error.

## 1.0.0 - 2026-12-26

Initial public release.

- Local Android TV Remote v2 pairing and persistent certificate management.
- Automatic mDNS discovery and reconnect handling.
- Native Home Assistant TV media player entity.
- Full remote entity with arbitrary Android TV key commands.
- Convenience buttons for navigation, media and common TV actions.
- Local text input and application/deep-link launching.
- Diagnostic sensors and diagnostics data without exposing private certificates.
- Re-authentication when the TV forgets the saved pairing.
- HACS-ready repository structure.
