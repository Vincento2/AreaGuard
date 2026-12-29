
from pathlib import Path

import homeassistant.helpers.config_validation as cv

from homeassistant.components.frontend import (
    add_extra_js_url,
    remove_extra_js_url,
)
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .notifications import async_setup_notifications


CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

CARD_VERSION = "1.3.0"
STATIC_URL = f"/{DOMAIN}"
STATIC_DIR = Path(__file__).parent / "www"
CARD_URL = f"{STATIC_URL}/area-guard-card.js?v={CARD_VERSION}"


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up AreaGuard."""

    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                url_path=STATIC_URL,
                path=str(STATIC_DIR),
                cache_headers=False,
            )
        ]
    )

    return True


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> bool:
    """Set up AreaGuard from a config entry."""

    await hass.config_entries.async_forward_entry_setups(
        entry,
        ["sensor"],
    )

    unsubscribe_notifications = await async_setup_notifications(
        hass,
        entry,
    )

    entry.async_on_unload(unsubscribe_notifications)

    entry.async_on_unload(
        entry.add_update_listener(async_reload_entry)
    )

    add_extra_js_url(hass, CARD_URL)

    return True


async def async_reload_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> None:
    """Reload AreaGuard when options change."""

    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> bool:
    """Unload AreaGuard."""

    unload_ok = await hass.config_entries.async_unload_platforms(
        entry,
        ["sensor"],
    )

    if unload_ok:
        other_loaded_entries = [
            other_entry
            for other_entry in hass.config_entries.async_entries(DOMAIN)
            if (
                other_entry.entry_id != entry.entry_id
                and other_entry.state is ConfigEntryState.LOADED
            )
        ]

        if not other_loaded_entries:
            remove_extra_js_url(hass, CARD_URL)

    return unload_ok
