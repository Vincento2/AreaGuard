"""Register the AreaGuard custom panel."""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

PANEL_URL_PATH = "area-guard"
PANEL_ELEMENT = "area-guard-panel"
PANEL_TITLE = "AreaGuard"
PANEL_ICON = "mdi:shield-check"

PANEL_DIRECTORY = Path(__file__).parent / "www" / "panel"
PANEL_FILENAME = "area-guard-panel.js"
PANEL_BUNDLE_PATH = PANEL_DIRECTORY / PANEL_FILENAME


def _get_panel_content_hash() -> str | None:
    """Return a short content hash for the built panel bundle."""

    if not PANEL_BUNDLE_PATH.is_file():
        return None

    try:
        content = PANEL_BUNDLE_PATH.read_bytes()
    except OSError:
        _LOGGER.exception("Could not read the AreaGuard panel bundle")
        return None

    return hashlib.sha256(content).hexdigest()[:16]


async def async_setup_panel(
    hass: HomeAssistant,
) -> Callable[[], None]:
    """Register the AreaGuard panel and return its unload callback."""

    content_hash = await hass.async_add_executor_job(
        _get_panel_content_hash
    )

    if content_hash is None:
        _LOGGER.warning(
            "AreaGuard panel bundle was not found. "
            "Build the frontend with 'npm run build' in the frontend directory."
        )

        @callback
        def _async_nothing_to_remove() -> None:
            """Nothing was registered, so nothing needs removing."""

        return _async_nothing_to_remove

    module_url = (
        f"/{DOMAIN}/panel/{PANEL_FILENAME}?v={content_hash}"
    )

    if frontend.async_panel_exists(hass, PANEL_URL_PATH):
        _LOGGER.warning(
            "Replacing an existing AreaGuard panel registration"
        )
        frontend.async_remove_panel(
            hass,
            PANEL_URL_PATH,
            warn_if_unknown=False,
        )

    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name=PANEL_ELEMENT,
        module_url=module_url,
        sidebar_title=PANEL_TITLE,
        sidebar_icon=PANEL_ICON,
        embed_iframe=True,
        require_admin=True,
        config_panel_domain=DOMAIN,
    )

    _LOGGER.info("AreaGuard panel registered at /%s", PANEL_URL_PATH)

    @callback
    def _async_remove_panel() -> None:
        """Remove the AreaGuard panel when the integration unloads."""

        frontend.async_remove_panel(
            hass,
            PANEL_URL_PATH,
            warn_if_unknown=False,
        )

        _LOGGER.debug("AreaGuard panel removed")

    return _async_remove_panel