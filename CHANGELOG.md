# Changelog

## 1.0.20 - 2026-12-26

- Do not send duplicate `POWER` commands through Android TV Remote and MiLink during one wake attempt.
- Wait for Android TV Remote to confirm the TV is on before considering a network wake successful.
- Use MiLink `POWER` only when the Android TV Remote wake attempt did not confirm the TV is on.
- Replace the mute-only volume probe with a reversible volume up/down probe so the TV publishes its current volume level.
- Keep the volume probe reversible when the first volume event is delayed.

## 1.0.19 - 2026-12-26

- Wake the TV through an already-paired Android TV Remote `POWER` command when that service is reachable during standby.
- Reconnect to MiLink and send `POWER` after standby before relying on Wake-on-LAN.
- Use Wake-on-LAN as a repeated fallback rather than the only wake mechanism.
- Keep Android TV Remote available as a temporary control path if MiLink is not yet back after wake.
- Preserve the last volume telemetry across Android TV Remote reconnects.

## 1.0.18 - 2026-12-26

- Start Android TV Remote telemetry on every MiLink setup and reconnect path.
- Keep telemetry retry state explicit instead of stopping just because device information arrived.
- Bootstrap an initial volume reading with a balanced mute/unmute probe when the TV does not publish volume telemetry on connect.
- Keep MiLink as the primary control channel while using Android TV Remote only for optional state telemetry.

## 1.0.17 - 2026-12-26

- Retry Android TV Remote telemetry while MiLink remains connected, covering TVs that start the remote service slightly later.
- Cancel the telemetry retry task cleanly when the integration unloads.

## 1.0.16 - 2026-12-26

- Keep the media player and remote entities available while the TV is asleep so Wake-on-LAN can be triggered from Home Assistant.
- Preserve the last known power state across MiLink disconnects instead of treating a closed socket as immediate entity unavailability.
- Use Android TV Remote as an optional background telemetry channel while MiLink remains the primary control protocol.
- Restore live volume level and mute telemetry when the existing Android TV Remote pairing is available.
- Fall back to an ARP cache lookup for the real TV MAC address before attempting Android TV Remote MAC discovery.
- Keep Wake-on-LAN independent from the live MiLink socket state.

## 1.0.15 - 2026-12-26

- Persist the real TV MAC address during MiLink setup when Android TV Remote is reachable.
- Keep the existing MiLink-first setup when the Android TV Remote MAC lookup is unavailable.
- Clarify initial Android TV Remote connection failures with the exception type and details.

## 1.0.14 - 2026-12-26

- Add automatic Wake-on-LAN power-on for TVs that are in standby and no longer accept a live remote connection.
- Learn and persist the TV MAC address from its Android TV Remote service without requiring pairing.
- Retry the local MiLink/Android TV Remote connection after sending the wake packet.
- Use the same wake logic for both the media player and remote entities.

## 1.0.13 - 2026-12-26

- Fix the Home Assistant config schema declaration so config-entry setup reaches the integration setup code correctly.
- Move certificate creation and certificate file checks/removal to the executor instead of blocking the Home Assistant event loop.

## 1.0.12 - 2026-12-26

- Stop rejecting an existing paired certificate based on a local certificate-shape heuristic; the TV remains the authority for TLS identity validation.
- Add a plain TCP 6466 preflight before each Android TV Remote TLS connection.
- Retry initial Android TV Remote authentication failures briefly to tolerate Xiaomi Remote Service startup and certificate propagation.
- Keep MiLink on TCP 6091 as the preferred protocol when available.

## 1.0.11 - 2026-12-26

- Add automatic MiLink detection on TCP 6091 for Xiaomi TVs.
- Existing Android TV Remote entries automatically switch to MiLink when the service is available.
- New setup prefers MiLink and skips Android TV Remote pairing when MiLink is present.
- Keep Android TV Remote as the fallback for TVs without MiLink.
- Fix MiLink volume/mute command paths.

## 1.0.10 - 2026-12-26

- Match the proven Xiaomi Android TV Remote client identity: `clientName = "Mi Remote"`.
- Use the same `CN=Mi Remote` value in the persistent client certificate.
- Keep the pairing request client name and certificate identity identical.

## 1.0.9 - 2026-12-26

- Match the X.509 client certificate common name to the Android TV Remote pairing client name.
- Keep the same identity string in the pairing request and the TLS client certificate.
- Correct the previous `CN=atvremote` assumption; `atvremote` is the Android TV Remote service name, not the working Xiaomi client certificate name.

## 1.0.8 - 2026-12-26

- Fix the legacy certificate migration path that caused every existing entry with the old certificate format to remain `Not loaded`.
- Do not silently replace a stored paired certificate during normal entry setup.
- Let Home Assistant start the standard re-authentication flow when the stored certificate format is incompatible.
- Generate the new Xiaomi-compatible certificate only from the re-auth/pairing flow.

## 1.0.7 - 2026-12-26

- Require `androidtvremote2` 0.3.3 or newer and log the actual runtime version; Home Assistant controls the exact installed dependency version.
- Log all unexpected config-flow exceptions instead of surfacing only "Unknown error occurred".
- Log unexpected config-entry setup exceptions with the integration and entry title.
- Keep network/auth errors mapped to explicit Home Assistant errors.

## 1.0.6 - 2026-12-26

- Replace androidtvremote2's client certificate generator with a Xiaomi-compatible self-signed RSA certificate.
- Use `CN=atvremote), matching working Android TV Remote clients.
- Remove SAN and CA basic constraints from the client certificate.
- Keep the same certificate across discovery, pairing and TCP 6466 control.
- Add a unit test for the expected certificate shape.
- Automatically trigger re-authentication when an older certificate format is detected.

## 1.0.5 - 2026-12-26

- Use a single persistent client certificate from device discovery through pairing and control.
- Remove the temporary certificate probe that created a second TLS identity before pairing.
- Discover the TV name and MAC with the same client identity that is subsequently paired.
- Keep Xiaomi-compatible TLS 1.2 on both pairing and control connections.

## 1.0.4 - 2026-12-26

- Return to the upstream androidtvremote2 TLS implementation instead of the speculative custom TLS override.
- Align pairing behavior with the current Home Assistant Android TV Remote flow.
- A successful pairing no longer depends on an immediate TCP 6466 control handshake.
- If the control channel is temporarily unavailable after pairing, the config entry is created and the integration retries in the background.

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
