
"""Set up the AreaGuard integration."""

import logging
from pathlib import Path

import homeassistant.helpers.config_validation as cv

from homeassistant.components.frontend import (
    add_extra_js_url,
    remove_extra_js_url,
)
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.storage import Store

from .const import (
    DOMAIN,
    CONF_AREA_ID,
    CONF_IS_CENTRAL,
)
from .coordinator_adapter import (
    async_setup_area_guard_coordinator_adapter,
)
from .data.runtime import AreaGuardRuntime
from .helpers import get_entry_settings
from .modules.battery import BatteryMonitoringModule
from .modules.manager import ModuleManager
from .notifications import async_setup_notifications
from .translation_helper import async_get_translation


_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

CARD_VERSION = "1.3.5"
STATIC_URL = f"/{DOMAIN}"
STATIC_DIR = Path(__file__).parent / "www"
CARD_URL = f"{STATIC_URL}/area-guard-card.js?v={CARD_VERSION}"

AREA_DEVICE_STORE_VERSION = 1
CENTRAL_AREA_NAME = "Zentral"

RUNTIME_KEY = "runtime"
MODULE_MANAGERS_KEY = "module_managers"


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

    device = device_registry.async_get_device_by_identifier(
        (DOMAIN, entry.entry_id),
        entry.entry_id,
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
        title = await async_get_translation(
            hass,
            "missing_area_notification_title",
        )
        message = await async_get_translation(
            hass,
            "missing_area_notification_message",
        )

        await hass.services.async_call(
            "persistent_notification",
            "create",
            {
                "notification_id": notification_id,
                "title": title,
                "message": message,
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

    domain_data = hass.data.setdefault(DOMAIN, {})

    # ---------------------------------------------------------
    # 1. Acquire the shared runtime and DataManager.
    # This cleanup callback is registered first, so it runs last.
    # ---------------------------------------------------------

    runtime = domain_data.get(RUNTIME_KEY)

    if runtime is None:
        runtime = AreaGuardRuntime(hass)
        domain_data[RUNTIME_KEY] = runtime

    try:
        await runtime.async_add_entry(entry.entry_id)
    except Exception:
        if not runtime.active_entry_ids:
            domain_data.pop(RUNTIME_KEY, None)
        raise

    async def async_release_runtime() -> None:
        """Release shared resources after entry-specific resources."""

        module_managers = domain_data.get(
            MODULE_MANAGERS_KEY,
            {},
        )

        if (
            entry.entry_id in module_managers
            or entry.entry_id in domain_data
        ):
            _LOGGER.error(
                "Keeping the shared AreaGuard runtime because "
                "resources for entry %s are still registered",
                entry.entry_id,
            )
            return

        await runtime.async_remove_entry(entry.entry_id)

        if not runtime.active_entry_ids:
            hass.data.get(DOMAIN, {}).pop(RUNTIME_KEY, None)

    entry.async_on_unload(async_release_runtime)

    # ---------------------------------------------------------
    # 2. Create the entry-specific ModuleManager.
    # Its cleanup callback runs after the coordinator adapter.
    # ---------------------------------------------------------

    module_managers = domain_data.setdefault(
        MODULE_MANAGERS_KEY,
        {},
    )

    module_manager = ModuleManager(hass, entry)
    module_managers[entry.entry_id] = module_manager

    async def async_release_module_manager() -> None:
        """Unload this entry's monitoring modules."""

        unload_success = await module_manager.async_unload()

        if not unload_success:
            _LOGGER.error(
                "Could not unload all monitoring modules for entry %s; "
                "keeping their manager and shared resources",
                entry.entry_id,
            )
            return

        if module_managers.get(entry.entry_id) is module_manager:
            module_managers.pop(entry.entry_id, None)

        if not module_managers:
            domain_data.pop(MODULE_MANAGERS_KEY, None)

    entry.async_on_unload(async_release_module_manager)

    # ---------------------------------------------------------
    # 3. Register and start Battery Monitoring.
    # ---------------------------------------------------------

    battery_module = BatteryMonitoringModule(
        hass,
        entry,
        runtime.data_manager,
    )

    module_manager.register(battery_module)

    await module_manager.async_setup(
        enabled_modules={"battery"},
    )

    if not module_manager.is_active("battery"):
        raise RuntimeError(
            "Battery monitoring module could not be initialized"
        )

    active_battery_module = module_manager.get_active_module(
        "battery",
    )

    # ---------------------------------------------------------
    # 4. Create the compatibility coordinator adapter.
    # Its cleanup callback runs before the ModuleManager cleanup.
    # ---------------------------------------------------------

    coordinator = await async_setup_area_guard_coordinator_adapter(
        hass,
        entry,
        active_battery_module,
    )

    domain_data[entry.entry_id] = coordinator

    async def async_release_coordinator() -> None:
        """Disconnect the coordinator from its monitoring module."""

        await coordinator.async_unload()

        if domain_data.get(entry.entry_id) is coordinator:
            domain_data.pop(entry.entry_id, None)

    entry.async_on_unload(async_release_coordinator)

    # ---------------------------------------------------------
    # 5. Set up the existing sensor platform.
    # ---------------------------------------------------------

    await hass.config_entries.async_forward_entry_setups(
        entry,
        ["sensor"],
    )

    await async_sync_device_area(hass, entry)

    # ---------------------------------------------------------
    # 6. Set up notifications and the remaining entry listeners.
    # These callbacks are registered after the coordinator callback
    # and therefore run before it during unload.
    # ---------------------------------------------------------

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
