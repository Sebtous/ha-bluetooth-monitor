"""Watch one Home Assistant Bluetooth adapter without initiating connections."""
import asyncio
from datetime import timedelta
import logging
from time import monotonic

import voluptuous as vol
from homeassistant.components import bluetooth
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.helpers import config_validation as cv, issue_registry as ir
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.start import async_at_started

from .monitor import Monitor
from .reader import read

DOMAIN = "bluetooth_link_watch"
_LOGGER = logging.getLogger(__name__)
CONFIG_SCHEMA = vol.Schema({
    DOMAIN: vol.Schema({
        vol.Required("address"): vol.All(cv.string, str.upper,
            vol.Match(r"^(?:[0-9A-F]{2}:){5}[0-9A-F]{2}$")),
        vol.Optional("failure_threshold", default=6): vol.All(vol.Coerce(int), vol.Range(min=1)),
        vol.Optional("notify", default=False): cv.boolean,
    })
}, extra=vol.ALLOW_EXTRA)


async def async_setup(hass, config):
    """Start polling once HA has started. State is local to this HA runtime."""
    options = config[DOMAIN]
    address = options["address"]
    threshold = options["failure_threshold"]
    monitor = Monitor(threshold=threshold)
    active = set()
    lock = asyncio.Lock()
    messages = {
        "connections": (
            f"At least {threshold} failed connections in 15 minutes on {address}, "
            "with no completion observed in that interval. Check device range, "
            "the Bluetooth adapter and the host logs."
        ),
        "unavailable": f"The Bluetooth adapter {address} has been missing or unable to connect for five minutes.",
        "diagnostics": f"Bluetooth Link Watch cannot read the connection counters for {address}. Check the Home Assistant logs.",
    }

    async def report(key, present):
        if present:
            placeholders = {"address": address}
            if key == "connections":
                placeholders["threshold"] = str(threshold)
            ir.async_create_issue(
                hass, DOMAIN, key, is_fixable=False, is_persistent=False,
                severity=ir.IssueSeverity.WARNING, translation_key=key,
                translation_placeholders=placeholders,
            )
            active.add(key)
        else:
            ir.async_delete_issue(hass, DOMAIN, key)
            active.discard(key)
        if options["notify"]:
            data = {"notification_id": f"{DOMAIN}_{key}"}
            if present:
                data.update(title="Bluetooth Link Watch", message=messages[key])
            try:
                await hass.services.async_call(
                    "persistent_notification", "create" if present else "dismiss",
                    data, blocking=True,
                )
            except Exception:
                _LOGGER.exception("Could not update the optional persistent notification")

    async def poll(_now):
        if lock.locked():
            return
        async with lock:
            try:
                async with asyncio.timeout(10):
                    sample, problem = await read(hass, bluetooth, address)
            except Exception:
                if monitor.missing_kind != "diagnostics":
                    _LOGGER.exception("Error reading Bluetooth diagnostics for %s", address)
                sample, problem = None, "diagnostics"
            if problem == "diagnostics" and monitor.missing_kind != "diagnostics":
                _LOGGER.warning("Bluetooth connection counters unavailable for %s", address)
            _LOGGER.debug("Adapter %s sample=%s problem=%s", address, sample, problem)
            wanted = monitor.update(monotonic(), sample, problem)
            for key in active - wanted:
                await report(key, False)
            for key in wanted - active:
                await report(key, True)

    async def start(_hass=None):
        cancel = async_track_time_interval(hass, poll, timedelta(seconds=30))
        async def stop(_event):
            cancel()
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, stop)
        await poll(None)

    async_at_started(hass, start)
    return True
