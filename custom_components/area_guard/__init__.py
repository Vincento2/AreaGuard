
from pathlib import Path

import homeassistant.helpers.config_validation as cv

from homeassistant.components.frontend import (
    add_extra_js_url,
    remove_extra_js_url,
)
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, Event
from homeassistant.helpers import area_registry as ar

from .const import (
    DOMAIN,
    CONF_AREA_ID,
    CONF_IS_CENTRAL,
)
from .helpers import get_entry_settings
from .notifications import async_setup_notifications


CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

CARD_VERSION = "1.3.1"
STATIC_URL = f"/{DOMAIN}"
STATIC_DIR = Path(__file__).parent / "www"
CARD_URL = f"{STATIC_URL}/area-guard-card.js?v={CARD_VERSION}"


def get_area_notification_id(entry: ConfigEntry) -> str:
    """Return a unique notification ID for a missing area."""

    return f"{DOMAIN}_area_missing_{entry.entry_id}"


async def async_check_area(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> None:
    """Check whether the configured area still exists."""

    settings = get_entry_settings(entry)

    if settings.get(CONF_IS_CENTRAL, False):
        return

    area_id = settings.get(CONF_AREA_ID)

    area_registry = ar.async_get(hass)
    area = area_registry.async_get_area(area_id) if area_id else None

    notification_id = get_area_notification_id(entry)

    if area is None:
        await hass.services.async_call(
            "persistent_notification",
            "create",
            {
                "notification_id": notification_id,
                "title": "AreaGuard – Konfigurationsfehler",
                "message": (
                    "Der von AreaGuard überwachte Home-Assistant-Bereich "
                    "wurde gelöscht.\n\n"
                    "Die AreaGuard-Instanz kann diesen Bereich nicht mehr "
                    "überwachen. Bitte weise der Instanz einen neuen Bereich "
                    "zu oder entferne sie."
                ),
            },
            blocking=True,
        )
        return

    await hass.services.async_call(
        "persistent_notification",
        "dismiss",
        {
            "notification_id": notification_id,
        },
        blocking=True,
    )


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

    settings = get_entry_settings(entry)

    if not settings.get(CONF_IS_CENTRAL, False):
        await async_check_area(hass, entry)

        async def async_area_registry_changed(event: Event) -> None:
            """React to area registry changes."""

            if event.data.get("action") == "remove":
                if event.data.get("area_id") == settings.get(CONF_AREA_ID):
                    await async_check_area(hass, entry)

        unsubscribe_area_registry = hass.bus.async_listen(
            "area_registry_updated",
            async_area_registry_changed,
        )

        entry.async_on_unload(unsubscribe_area_registry)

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
        notification_id = get_area_notification_id(entry)

        await hass.services.async_call(
            "persistent_notification",
            "dismiss",
            {
                "notification_id": notification_id,
            },
            blocking=True,
        )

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
