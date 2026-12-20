"""Read and discard scanner references on every check."""
from collections.abc import Mapping
from inspect import isawaitable
from .monitor import Sample


def parse(data):
    get = data.get if isinstance(data, Mapping) else lambda k: getattr(data, k, None)
    if get("connectable") is False:
        return None, "unavailable"
    failed, completed = get("connect_failed_total"), get("connect_completed_total")
    if type(failed) is int and type(completed) is int and min(failed, completed) >= 0:
        return Sample(failed, completed, get("start_time")), None
    return None, "diagnostics"


async def resolve(value):
    return await value if isawaitable(value) else value


async def read(hass, bluetooth, address):
    """Prefer simple properties. Fall back to the scanner's own diagnostic mapping."""
    lookup = getattr(bluetooth, "async_scanner_by_source", None)
    if lookup is not None:
        try:
            scanner = await resolve(lookup(hass, address))
        except KeyError:
            scanner = None
    else:
        scanners = await resolve(bluetooth.async_current_scanners(hass))
        if isinstance(scanners, Mapping):
            scanners = scanners.values()
        scanner = next((s for s in scanners if s.source.upper() == address), None)
    if scanner is None:
        return None, "unavailable"
    sample, problem = parse(scanner)
    if problem != "diagnostics":
        return sample, problem
    for name in ("async_diagnostics", "diagnostics"):
        method = getattr(scanner, name, None)
        if method is not None:
            data = await resolve(method() if callable(method) else method)
            if isinstance(data, Mapping):
                sample, problem = parse(data)
                if problem != "diagnostics":
                    return sample, problem
    return None, "diagnostics"
