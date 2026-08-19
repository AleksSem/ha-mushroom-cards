"""HA Mushroom Cards - Custom Lovelace cards for Home Assistant."""

import hashlib
import logging
from pathlib import Path

from aiohttp import web

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import HomeAssistantView
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_when_setup

from .const import DOMAIN
from .scheduler import HacScheduler
from .websocket_api import async_register_websocket_api

_LOGGER = logging.getLogger(__name__)

URL_BASE = f"/{DOMAIN}/ha-mushroom-cards.js"
JS_FILENAME = "ha-mushroom-cards.js"


class HacJsView(HomeAssistantView):
    """Serve the card bundle with revalidation-friendly cache headers.

    The bundle is served with `no-cache` so the browser always revalidates and
    gets a cheap 304 when nothing changed. Long-lived caching combined with a
    stale cache-busting query string used to pin browsers (especially the
    Android companion app WebView) to an outdated bundle.
    """

    url = URL_BASE
    name = f"{DOMAIN}:bundle"
    requires_auth = False

    def __init__(self, js_path: Path) -> None:
        """Initialize the view with the path of the bundle."""
        self._js_path = js_path

    async def get(self, request: web.Request) -> web.FileResponse:
        """Return the bundle, letting aiohttp handle ETag/conditional requests."""
        return web.FileResponse(
            self._js_path,
            headers={
                "Cache-Control": "no-cache, must-revalidate",
                "Content-Type": "application/javascript; charset=utf-8",
            },
        )


def _get_js_version(js_path: Path) -> str:
    """Get MD5 hash of the JS bundle for cache busting."""
    try:
        return hashlib.md5(js_path.read_bytes()).hexdigest()[:8]
    except OSError:
        return "0"


async def _async_remove_legacy_lovelace_resources(hass: HomeAssistant, _: str) -> None:
    """Drop Lovelace resources pointing at our bundle.

    Releases up to 1.0.6 registered the bundle both as a Lovelace resource and
    via add_extra_js_url. The module was then loaded twice under two different
    cache-busting URLs, which registered custom elements from two bundle copies
    in a non-deterministic order and produced intermittent "Configuration error"
    cards. add_extra_js_url is now the single source of truth.
    """
    lovelace_data = hass.data.get("lovelace")
    if isinstance(lovelace_data, dict):
        resources = lovelace_data.get("resources")
    else:
        resources = getattr(lovelace_data, "resources", None)
    if resources is None:
        return

    try:
        # Storage-backed resources load lazily: async_get_info() is the public,
        # idempotent way to force the load. Calling async_load() directly would
        # skip the `loaded` flag and re-emit CHANGE_ADDED for every resource on
        # the next access. YAML collections are always loaded.
        await resources.async_get_info()

        stale = [
            item
            for item in resources.async_items() or []
            if JS_FILENAME in item.get("url", "")
        ]
        if not stale:
            return

        if not hasattr(resources, "async_delete_item"):
            _LOGGER.warning(
                "Lovelace resources are managed in YAML: remove the %s entry "
                "manually, it loads the card bundle a second time",
                JS_FILENAME,
            )
            return

        for item in stale:
            await resources.async_delete_item(item["id"])
            _LOGGER.info(
                "Removed duplicate Lovelace resource %s (bundle is loaded "
                "automatically by the integration)",
                item["url"],
            )
    except Exception:  # noqa: BLE001 - never block setup on cleanup
        _LOGGER.exception("Failed to clean up duplicate Lovelace resources")


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up HA Mushroom Cards component."""
    hass.data.setdefault(DOMAIN, {})

    if hass.data[DOMAIN].get("frontend_registered"):
        return True

    js_path = Path(__file__).parent / JS_FILENAME
    version = await hass.async_add_executor_job(_get_js_version, js_path)

    hass.http.register_view(HacJsView(js_path))
    add_extra_js_url(hass, f"{URL_BASE}?v={version}")

    async_when_setup(hass, "lovelace", _async_remove_legacy_lovelace_resources)

    hass.data[DOMAIN]["frontend_registered"] = True
    _LOGGER.info("HA Mushroom Cards frontend registered (v=%s)", version)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up HA Mushroom Cards from a config entry."""
    hass.data.setdefault(DOMAIN, {})

    scheduler = HacScheduler(hass)
    hass.data[DOMAIN]["scheduler"] = scheduler
    await scheduler.async_load()

    async_register_websocket_api(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    data = hass.data.get(DOMAIN)
    if not data:
        return True

    scheduler = data.pop("scheduler", None)
    if scheduler:
        await scheduler.async_unload()

    # Keep "frontend_registered": the view and the extra JS URL stay registered
    # for the lifetime of the process, async_setup will not run again.
    return True
