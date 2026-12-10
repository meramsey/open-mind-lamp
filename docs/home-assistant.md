# Optional Home Assistant integration

Requires the smart-light v1 API in **0.3.1-dev.1**, not stock v0.3.0. This is a
development candidate; software tests do not authorize flashing your lamp.

## Install and connect

1. From this checkout, copy `integrations/homeassistant/custom_components/open_mind_lamp`
   into Home Assistant's `/config/custom_components/open_mind_lamp` directory. This
   is a custom integration, not an integration already bundled with HA or HACS.
2. Restart Home Assistant deliberately, then choose **Settings → Devices & services
   → Add integration → Open Mind Lamp**.
3. On the lamp dashboard, open **Smart Home and quiet hours**, enable local control,
   and save. Privately copy the one-time integration credential. Do not use the
   administrative token or put a credential in YAML, URLs, logs or screenshots.
4. Enter the measurement lamp's numeric private IPv4 LAN address and credential in
   the HA config flow. Reserve that address in your router. AP-only use also works
   if the HA host is actually on that AP; unrelated Docker routes can intercept
   `192.168.4.1`. Do not expose the lamp through public port forwarding.

The credential stays in HA's configuration entry. Treat backups of HA configuration
as private. Replacing the credential on the lamp revokes the old one; HA's reauth
flow accepts a new address/token only for the same stable device identity.
The integration rejects administrative credentials to avoid accidentally storing
broader privileges than it needs.
Interactive alert/cancel actions also check the caller's Home Assistant permission
to control the lamp's Light entity; config-entry targeting does not grant extra access.
Use the integration's **Reconfigure** option if its LAN address changes; it also
checks that the new address belongs to the same lamp.

## Entities and behavior

- Native **Light**: on/off, brightness, HS color (HA converts RGB requests), all ten
  existing modes/effects, and finite transitions. Brightness 100% means the lamp's
  existing safe maximum, not unrestricted hardware output.
- Diagnostic sensors: current/underlying mode, uptime and sample count.
- Binary sensors: RNG health, recording, schedule enabled, quiet-hours gate,
  active rendered alert and clock validity.
- Actions: `open_mind_lamp.alert` and `open_mind_lamp.cancel_overrides`.

State is read every 15 seconds while entities have listeners and refreshed after
commands. Polling/setup/reconnect send no mutation. The Light follows effective
output; its attributes distinguish the continuing underlying mode and output layer.
The `underlying_persistence` attribute distinguishes RAM-only lighting settings from
saved settings; alerts themselves are always temporary.
An alert/quiet interval is not a request to switch the underlying mode permanently.
RNG/LED failures make the Light unavailable; diagnostic sensors still report their
readable state. A LAN outage makes entities unavailable without changing the lamp.

Normal Light commands are RAM-only until another change or reboot. An explicit
REST `persist:true` command is available only if the owner has separately permitted
persistence. Transitions are output ramps, not changes in RNG sampling or the
walk's smoothing parameter. During an alert the underlying walk keeps advancing;
expiration/cancellation returns to its current output. Short alerts may finish
between normal HA polls—HA state history is not an experimental frame trace.

## Example automations

Replace entity IDs with those HA assigned. Replace `YOUR_LAMP_ENTRY_ID` using the
integration-entry selector in the action editor. Values below are deliberately
low-brightness notification examples, not alarm-system guarantees.

```yaml
alias: Hall motion lights the lamp
triggers:
  - trigger: state
    entity_id: binary_sensor.hall_motion
    to: "on"
actions:
  - action: light.turn_on
    target:
      entity_id: light.open_mind_lamp
    data:
      effect: Free Color Walk
      brightness_pct: 40
      transition: 2
```

```yaml
alias: Door notification
triggers:
  - trigger: state
    entity_id: binary_sensor.front_door
    to: "on"
actions:
  - action: open_mind_lamp.alert
    data:
      config_entry_id: YOUR_LAMP_ENTRY_ID
      hue: 240
      saturation: 1
      brightness: 0.16
      pattern: pulse
      duration_s: 10
      priority: 1
      bypass_quiet: false
```

```yaml
alias: Water leak visual notification
triggers:
  - trigger: state
    entity_id: binary_sensor.water_leak
    to: "on"
actions:
  - action: open_mind_lamp.alert
    data:
      config_entry_id: YOUR_LAMP_ENTRY_ID
      hue: 0
      saturation: 1
      brightness: 0.32
      pattern: flash
      duration_s: 60
      priority: 2
      bypass_quiet: true
```

The leak action requires the owner to enable urgent quiet-hours bypass first.
Requests can fail (offline, protected study, queue full); retain a primary leak
alarm and use HA's normal automation error handling rather than relying on this lamp.

```yaml
alias: Bedtime light off
triggers:
  - trigger: time
    at: "22:00:00"
actions:
  - action: light.turn_off
    target:
      entity_id: light.open_mind_lamp
    data:
      transition: 3
```

Bedtime off does not stop random acquisition. For an independent recurring bedtime
rule, use the lamp's quiet-hours schedule instead; it requires a trusted clock after
reboot but does not require HA to remain online. To cancel all overlays without
changing normal lighting, call `open_mind_lamp.cancel_overrides` with only the entry ID.
Priority 0 in the alert action provides an expiring manual override.
Cancellation optionally accepts `target_id` from the local API's override list;
without it, all temporary output is cancelled. The dashboard lists active slots
and provides a per-alert Cancel button.

## Scope, testing and optional transports

Tested against **Home Assistant 2026.12.1 / Python 3.14.2** using actual HA entity,
coordinator/config-flow classes and a loopback HTTP fixture. This is not a claim of
physical HA/lamp deployment. Test commands and pins are in
`integrations/homeassistant/requirements-test.txt`:

```sh
python -m pytest integrations/homeassistant/tests
```

Automatic zeroconf pairing is deferred: the existing generic `_http._tcp` service
does not carry a scoped-API capability and authenticated stable identity. Manual
address setup avoids pairing unrelated HTTP services. No mDNS network traffic is
required by this integration.

MQTT discovery was evaluated and deferred. A second connection stack, broker
credentials, subscriptions, reconnect logic and retained-command semantics would
add RAM and another mutation path to the acquisition-critical firmware. The REST
adapter already provides a native Light without a broker. Future MQTT work must
use HA's current MQTT Light schema, unique discovery/device IDs, availability and
non-retained commands with the same precedence/idempotency policy—not bypass it.
The reviewed [current JSON Light schema](https://www.home-assistant.io/integrations/light.mqtt/#json-schema)
supports effects, transitions and explicit `supported_color_modes`; a future bridge
would publish confirmed `state_topic` feedback and availability rather than optimistic
state, and must reject stale retained commands. No MQTT topics or discovery payloads
are advertised by this candidate.

See [API contract and limitations](smart-light-api.md) for precise ranges, DST rules,
scope permissions, retry deadlines, reboot behavior and recording audit semantics.
