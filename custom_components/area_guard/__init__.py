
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
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.storage import Store

from .const import (
    DOMAIN,
    CONF_AREA_ID,
    CONF_IS_CENTRAL,
)
from .helpers import get_entry_settings
from .coordinator import async_setup_area_guard_coordinator
from .notifications import async_setup_notifications


CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

CARD_VERSION = "1.3.4"
STATIC_URL = f"/{DOMAIN}"
STATIC_DIR = Path(__file__).parent / "www"
CARD_URL = f"{STATIC_URL}/area-guard-card.js?v={CARD_VERSION}"

AREA_DEVICE_STORE_VERSION = 1
CENTRAL_AREA_NAME = "Zentral"


def get_area_notification_id(entry: ConfigEntry) -> str:
    """Return a unique notification ID for a missing area."""

    return f"{DOMAIN}_area_missing_{entry.entry_id}"


def get_area_device_store(hass: HomeAssistant, entry: ConfigEntry) -> Store:
    """Return the persistent store for the AreaGuard device area."""

    return Store(
        hass,
        AREA_DEVICE_STORE_VERSION,
        f"{DOMAIN}_{entry.entry_id}_device_area",
    )


def get_target_area(
    hass: HomeAssistant,
    entry: ConfigEntry,
):
    """Return the target area for an AreaGuard device."""

    settings = get_entry_settings(entry)
    area_registry = ar.async_get(hass)

    if settings.get(CONF_IS_CENTRAL, False):
        return next(
            (
                area
                for area in area_registry.areas.values()
                if area.name.casefold() == CENTRAL_AREA_NAME.casefold()
            ),
            None,
        )

    area_id = settings.get(CONF_AREA_ID)

    return (
        area_registry.async_get_area(area_id)
        if area_id
        else None
    )


async def async_sync_device_area(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> None:
    """Synchronize the AreaGuard device area with its configured area."""

    device_registry = dr.async_get(hass)

    device = device_registry.async_get_device(
        identifiers={(DOMAIN, entry.entry_id)}
    )

    if device is None:
        return

    target_area = get_target_area(hass, entry)

    if target_area is None:
        return

    target_area_id = target_area.id

    store = get_area_device_store(hass, entry)
    stored_data = await store.async_load()

    if stored_data is None:
        stored_data = {
            "area_id": device.area_id,
            "manual_override": False,
        }

    previous_area_id = stored_data.get("area_id")
    manual_override = stored_data.get("manual_override", False)

    if manual_override:
        return

    if previous_area_id is None:
        if device.area_id is not None and device.area_id != target_area_id:
            stored_data["manual_override"] = True
            await store.async_save(stored_data)
            return

        device_registry.async_update_device(
            device.id,
            area_id=target_area_id,
        )

        stored_data["area_id"] = target_area_id
        await store.async_save(stored_data)
        return

    if device.area_id == previous_area_id or device.area_id is None:
        if device.area_id != target_area_id:
            device_registry.async_update_device(
                device.id,
                area_id=target_area_id,
            )

        stored_data["area_id"] = target_area_id
        await store.async_save(stored_data)
        return

    stored_data["manual_override"] = True
    await store.async_save(stored_data)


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

    # Create the shared coordinator before setting up the sensors.
    coordinator = await async_setup_area_guard_coordinator(
        hass,
        entry,
    )

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = coordinator

    entry.async_on_unload(coordinator.async_unload)

    await hass.config_entries.async_forward_entry_setups(
        entry,
        ["sensor"],
    )

    await async_sync_device_area(hass, entry)

    unsubscribe_notifications = await async_setup_notifications(
        hass,
        entry,
        coordinator,
    )

    entry.async_on_unload(unsubscribe_notifications)

    entry.async_on_unload(
        entry.add_update_listener(async_reload_entry)
    )

    await async_check_area(hass, entry)

    async def async_area_registry_changed(event: Event) -> None:
        """React to area registry changes."""

        await async_sync_device_area(hass, entry)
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

        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)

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
