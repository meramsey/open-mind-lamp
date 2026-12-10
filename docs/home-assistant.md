# Connect Open Mind Lamp to Home Assistant

Use Home Assistant as an optional local remote control. The lamp still works when
Home Assistant is stopped, and ordinary phone control needs no desktop or cloud account.

**Compatibility:** the package below is built from reviewed commit `8268d77` for the
smart-light v1 API in firmware **0.3.1-dev.1**, tested with **Home Assistant 2026.12.1**.
Stock v0.3.0 does not provide this API. The newer guided dashboard described here is
a source update after 8268d77; it is **not** silently installed by upgrading to that
authorized image. On 8268d77, use **Smart Home and quiet hours → Manage integrations
and schedule** for the equivalent Enable, Create/replace, Test and Cancel controls.

![Live Solo dashboard after the authorized upgrade; this is a commanded-color preview, not a photograph or optical measurement.](manuals/assets/solo-live-home.png)

## Quick start — no YAML required

1. Put the lamp and Home Assistant on a mutually reachable local network. Use the
   lamp's home-network IPv4 address, not an assumed AP address.
2. In the lamp dashboard, open **Settings → Connect to Home Assistant**. Enable local
   control, then create/copy its dedicated connection key. Do not use the admin token.
3. [Download the verified integration ZIP](https://raw.githubusercontent.com/meramsey/open-mind-lamp/mobile-ux-v0.3.1/docs/downloads/open-mind-lamp-ha-0.3.1-dev.1-8268d77.zip).
   Extract its `custom_components` folder into HA's configuration directory and restart HA.
4. In HA, select **Settings → Devices & services → Add integration → Open Mind Lamp**.
   Enter the lamp's numeric LAN IPv4 address and paste the key into **Integration credential**.
5. Open the new Light card. Try on/off, brightness, a fixed color and an effect.
   Then use HA's Actions editor to test and cancel a short notification.

The dashboard checklist records your confirmations for installation and HA testing;
it cannot install files into HA or verify your HA instance automatically.

## Before you begin

- A provisioned Solo/Measurement lamp running compatible firmware and its existing
  admin login for dashboard setup. No new firmware write is part of this guide.
- Home Assistant with permission to install a custom integration and restart it.
- Access to HA's configuration directory, using a file manager, an appropriate
  editor/app, Samba or SSH. A phone can use a web file manager, but installation
  requires file access that ordinary lamp control does not.
- Internet access to download the ZIP/guide, or an offline copy transferred beforehand.
  Normal lamp operation and subsequent local control do not require the internet.

If your phone is joined only to the lamp's **OpenMindLamp-…** access point, the page
can work while Home Assistant remains unreachable. Configure home Wi-Fi in the lamp's
Settings, then use that LAN address from HA. Joining the lamp AP does not bridge your
phone or HA onto the home network. Router/client isolation and guest Wi-Fi may also
block access. Reserve the lamp's address in your router when possible.

## 1. Enable local control

Open **Connect to Home Assistant → Start the five-step setup**. The network panel
shows the lamp's reported LAN address, or explains that home Wi-Fi must be configured.
Press **Enable local control**. This enables only lighting commands; it does not grant
access to recording exports/deletion, Wi-Fi settings, calibration administration or
firmware updates. The guided action preserves the existing schedule configuration.

The connection key may be created automatically on first enable. If it appears,
copy that key rather than generating another one unnecessarily.

![Guided connection checklist rendered from the actual dashboard source with synthetic demonstration data.](manuals/assets/ha-onboarding-guide.png)

## 2. Copy the connection key

Press **Create connection key** if no key has been created, or **Replace connection key**
if you lost its private copy. Replacement invalidates the previous key and cancels
temporary output. Existing HA entries then need their key updated.

The key is masked by default. **Copy connection key** copies only the dedicated
lighting credential—not the admin token. On local HTTP, some mobile browsers block
automatic clipboard access. The panel then explains the manual method: press Show,
select the key and choose Copy in the browser menu. Keep it out of URLs, public logs
and screenshots. **Forget this copy** clears the browser field, not HA's saved key.

Keys cannot be read back from ordinary status. Logout and authentication failure
clear the displayed copy. The key lives in HA's private configuration entry after
setup; protect HA backups accordingly. The integration rejects the lamp's full
admin token and checks HA entity-control permissions for interactive alert actions.

## 3. Download and install

**Download:** [Open Mind Lamp API-v1 integration ZIP](https://raw.githubusercontent.com/meramsey/open-mind-lamp/mobile-ux-v0.3.1/docs/downloads/open-mind-lamp-ha-0.3.1-dev.1-8268d77.zip)
· [Package manifest and file hashes](downloads/open-mind-lamp-ha-0.3.1-dev.1-8268d77.json)

ZIP SHA-256:

```text
7537b84d5e66844cfb3928b7516ffce3ad83afeaaf9687f7a7871e1096d23416
```

1. Download and extract the ZIP. It contains `custom_components/open_mind_lamp/`.
2. Find HA's configuration directory—the directory containing `configuration.yaml`.
   Inside Home Assistant Core/Container this is normally `/config`. Some HA OS file
   tools show the same configuration volume as `/homeassistant`; Container installations
   may use a different host-side bind-mount path.
3. Copy or merge the ZIP's `custom_components` folder into that directory. The result
   must be **`/config/custom_components/open_mind_lamp/manifest.json`**, not an extra
   nested ZIP-name directory or `custom_components/custom_components/...`.
4. Restart **Home Assistant Core** through its restart menu. Do not reset the lamp.
   Refresh the HA browser page after startup.

An existing `custom_components` folder may contain other integrations: merge the
folder, never replace or delete those integrations. No edit to `configuration.yaml`
is necessary. The ZIP is a versioned development download committed to the repository,
not a newly published GitHub Release.

### HACS / Marketplace

Manual ZIP installation is the supported method. HACS requirements were reviewed:
this monorepo keeps the source under `integrations/homeassistant/custom_components`,
not its required root-level integration layout. No HACS/Marketplace installation or
automatic discovery is claimed. See the [current HACS integration requirements](https://www.hacs.xyz/docs/publish/integration/).

## 4. Add the lamp in HA

Select **Settings → Devices & services → Add integration → Open Mind Lamp**.

- **Local IPv4 address:** the numeric home-network address shown by the lamp.
This integration version does not accept `.local` hostnames or public addresses.
- **Integration credential:** paste the dedicated connection key.

The lamp is identified by a stable device ID, not its display name. Duplicate setup
is prevented. If its address changes later, use the integration's **Reconfigure**
option; it checks that the new address belongs to the same lamp. Use the measurement
board, not the Duo Details/Display board.

REST has no permanent connected session. The dashboard reports local API support;
HA reports reachability through entity availability and refreshes approximately every
15 seconds. Polling and reconnecting do not apply settings or restart the lamp.

## 5. Test the controls and notification

In the native HA Light card:

1. Turn the lamp off and on. Random acquisition continues while LEDs are off.
2. Adjust brightness. HA's 100% means the lamp's existing safe maximum, not unrestricted PWM.
3. Choose a color; this selects Steady Color. HA also accepts RGB commands through
   its standard color conversion.
4. Choose **Rainbow** or **Free Color Walk** from the effect selector.
5. Open **Developer tools → Actions**, select **Open Mind Lamp: Temporary notification**,
   choose the lamp integration entry, and use a five-second solid or pulse notification.
6. Let it expire, or select **Open Mind Lamp: Cancel temporary output** to stop it.
   The current underlying lighting resumes without restarting its walk. The resumed
   random color may differ from the color shown before the alert—that is expected.

The dashboard's **Test lamp notification** and **Cancel notification** buttons offer
a local check too, but do not prove that HA has connected. Quiet hours, calibration,
recording protections and alert priority can suppress a notification. Check the
active-output state before assuming it failed. Human visual confirmation is separate
from a successful LED-command report.

## Temporary changes, schedules and recordings

Normal HA Light commands change RAM settings until another change or reboot. They
do not write flash. The `underlying_persistence` attribute and **Temporary on lamp**
dashboard message make that distinction visible. Explicit permanent REST changes
require a separate owner-enabled permission. Finite transitions do not change random
sampling or the walk's smoothing parameter.

The lamp's quiet-hours schedule is independent of HA once its clock is set. It supports
one weekly/overnight interval and seven documented timezone presets. After reboot,
enabled quiet hours stay dark until an administrator uses **Set clock from browser**.
RNG acquisition continues. Alerts bypass quiet hours only if explicitly requested
and permitted by the owner. Locked studies require integration and schedules disabled;
exploratory visual-intervention records remain descriptive.

## Notifications without writing YAML

Use **Settings → Automations & scenes → Create automation** and the visual action editor:

| Example | Trigger to select | Action and suggested settings |
|---|---|---|
| Hall motion | Your motion sensor changes to detected/on | Light: Turn on; lamp target; Free Color Walk; brightness 40%; transition 2 s |
| Door opens | Your door sensor changes to open/on | Open Mind Lamp: Temporary notification; hue 240, saturation 1, brightness 0.16, pulse, 10 s, priority 1, no quiet bypass |
| Water leak | Your leak sensor changes to wet/on | Temporary notification; hue 0, saturation 1, brightness 0.32, flash, 60 s, priority 2; enable urgent quiet bypass on the lamp first if desired |
| Bedtime | A time trigger, for example 22:00 | Light: Turn off with a 3 s transition, or use the independent lamp quiet-hours schedule |

The lamp is not a safety-certified leak alarm. Keep a primary alarm; actions can fail
when offline, locked or at capacity. The action editor exposes the real supported
fields; priority 0 gives an expiring manual override. Cancel optionally accepts one
request ID, or cancels all transient output if omitted.

## Troubleshooting

| Symptom | What to check |
|---|---|
| Integration is not listed | Check the exact `manifest.json` path, restart HA Core, then refresh the browser. This package is a custom integration, not an already bundled HA integration. |
| Cannot connect | Confirm the numeric LAN address, same reachable network and no guest isolation. A phone's isolated lamp AP connection does not establish HA reachability. |
| Invalid key | Enable control on the lamp. Use the dedicated key, not the admin token or Wi-Fi password. After replacement, complete HA reauthentication. |
| Version/API mismatch | Use the linked API-v1 package and compatible firmware. Stock v0.3.0 and older dev.6 do not implement these endpoints. Do not flash another image without approval. |
| Copy button cannot copy | Local HTTP may block clipboard APIs. Use the explained manual Show/select/Copy method; do not put the key in a URL. |
| HA shows unavailable | Check lamp power/network and RNG/LED diagnostics. Use Reconfigure if DHCP changed its address. Reconnection does not reset or reconfigure the lamp. |
| HA change is not visible | Check quiet hours, active alerts and calibration. The Light entity follows effective output; its attributes identify the underlying mode. |
| Notification returns an error | Review recording locks, bypass permission, duration and capacity. Do not repeatedly submit commands hoping to bypass a protection. |
| Schedule remains dark after reboot | Set the lamp clock from a trusted browser; there is no battery-backed or internet-synchronized clock in this implementation. |

## Remove or replace the integration

1. In HA, remove the Open Mind Lamp entry under **Devices & services**. This stops
   its polling; it does not erase lamp settings, recordings or calibration.
2. In the lamp dashboard, disable local smart-home control, or replace the connection
   key to revoke old clients. Disabling cancels transient output; quiet hours are separate.
3. If no lamp entries remain and you want to remove the software, remove only
   `/config/custom_components/open_mind_lamp/` and restart HA. Keep other custom integrations.

MQTT and automatic zeroconf pairing remain deferred. See the [versioned API contract](smart-light-api.md)
for exact limits, authenticated endpoints, retry windows and recording/replay semantics.
