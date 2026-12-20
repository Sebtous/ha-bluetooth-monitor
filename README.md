# Bluetooth Link Watch 1.0.0

A local, YAML-configured custom integration for one Bluetooth adapter. This package was designed for the scanner diagnostics in Home Assistant Core 2026.12.2. It has not been run on a live Home Assistant instance. The example uses your Realtek adapter address. Change it before using it on a different installation.

## Installation

1. Copy the folder `custom_components/bluetooth_link_watch` into your existing `/config/custom_components/` folder. Confirm that `/config/custom_components/bluetooth_link_watch/manifest.json` exists. Keep all other components.
2. Append the block from `configuration.example.yaml` to `/config/configuration.yaml` once. The block belongs at the top level, outside the automations section. Set `notify: false` for Repairs alone. The extra notification is in the Home Assistant frontend. No messages are sent to phone apps.
3. Check the configuration under Developer Tools → YAML and restart Home Assistant Core. No VM reboot is required.
4. Check Settings → System → Logs for setup errors. The standard warning about a custom integration is expected. For a live check, run the following in Developer Tools → Actions in YAML mode.

```yaml
action: logger.set_level
data:
  custom_components.bluetooth_link_watch: debug
```

Wait about 60 seconds and look in the full logs for the adapter address and `Sample(failed=..., completed=..., started=...)`. To check the connection counter, let a device disconnect and then reconnect through the monitored adapter. A connection that stays open will not increment the counter. Change the log level back to `warning` using the same action.

## How to interpret an alert

- The monitor samples the scanner every 30 seconds. It never initiates a Bluetooth connection, resets the adapter or sends data outside Home Assistant.
- Six new failures within a rolling 15-minute window without a completed connection raise a warning in Settings → System → Repairs. `failure_threshold` adjusts the count. One device with poor reception can cause this. Check HA's Bluetooth diagnostics for the per-device breakdown and check the host logs before changing hardware.
- The next observed increase in completed connections through the adapter clears that warning, even if a different device connected. A poll containing both failures and successes counts as a success. No connection attempts means no new evidence. Keep the separate toothbrush freshness automation for device-specific failures.
- A missing or non-connectable scanner lasting five minutes raises its own issue. If the diagnostic format is unavailable for five minutes, a separate issue reports the monitoring problem. These warnings clear when their conditions resolve. Disabling the Bluetooth integration itself can prevent this dependent integration from loading.
- Counts are sampled in memory. Startup and scanner resets establish a baseline. Core restarts clear the monitoring history and nonpersistent Repairs issues. A scanner reset alone does not clear an existing connection warning unless completion is observed. No prior failures are replayed.
- The scanner interface may change in later HA versions. This integration is separate from Home Assistant Core, uses no third-party packages beyond HA, and exposes no automatic Fix button. Repairs text is available in English and Dutch.

## Removing the integration

Remove its block from configuration.yaml, restart Home Assistant Core, then remove only the bluetooth_link_watch directory. Dismiss any remaining notification.
