"""Set up the AreaGuard integration."""

import logging
from pathlib import Path
from types import MappingProxyType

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
    CONF_ENABLED_MODULES,
    CONF_IS_CENTRAL,
    CONF_MIGRATION_PENDING,
    CONF_NAME,
    DEFAULT_ENABLED_MODULES,
    SUBENTRY_TYPE_AREA,
)
from .coordinator_adapter import (
    async_setup_area_guard_coordinator_adapter,
)
from .data.context import (
    AreaGuardAreaContext,
    create_area_context,
)
from .data.migration import async_migrate_legacy_entries
from .data.runtime import AreaGuardRuntime
from .helpers import get_entry_settings
from .modules.battery import BatteryMonitoringModule
from .modules.manager import ModuleManager
from .notifications import async_setup_notifications
from .panel import async_setup_panel
from .translation_helper import async_get_translation
from .websocket_api import async_setup as async_setup_websocket


_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

MAIN_CONFIG_UNIQUE_ID = "area_guard_main"

CARD_VERSION = "1.3.6"
STATIC_URL = f"/{DOMAIN}"
STATIC_DIR = Path(__file__).parent / "www"
CARD_URL = f"{STATIC_URL}/area-guard-card.js?v={CARD_VERSION}"

AREA_DEVICE_STORE_VERSION = 1
CENTRAL_AREA_NAME = "Zentral"

RUNTIME_KEY = "runtime"
MODULE_MANAGERS_KEY = "module_managers"

# The custom panel belongs to the integration lifecycle, not to the
# ConfigEntry lifecycle. This keeps it registered during entry reloads.
PANEL_UNLOAD_KEY = "panel_unload"


def get_area_notification_id(
    context: AreaGuardAreaContext,
) -> str:
    """Return a unique notification ID for a missing area."""

    return f"{DOMAIN}_area_missing_{context.entry_id}"


def get_area_device_store(
    hass: HomeAssistant,
    context: AreaGuardAreaContext,
) -> Store:
    """Return the persistent store for the AreaGuard device area."""

    return Store(
        hass,
        AREA_DEVICE_STORE_VERSION,
        f"{DOMAIN}_{context.entry_id}_device_area",
    )


def get_target_area(
    hass: HomeAssistant,
    context: AreaGuardAreaContext,
):
    """Return the target area for an AreaGuard monitoring instance."""

    settings = context.data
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
    context: AreaGuardAreaContext,
) -> None:
    """Synchronize the AreaGuard device area with its configured area."""

    device_registry = dr.async_get(hass)

    # Device identifiers retain their previous instance ID.
    # Registry ownership belongs to the main ConfigEntry.
    device = device_registry.async_get_device_by_identifier(
        (DOMAIN, context.entry_id),
        entry.entry_id,
    )

    if device is None:
        return

    target_area = get_target_area(hass, context)

    if target_area is None:
        return

    target_area_id = target_area.id

    store = get_area_device_store(hass, context)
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
    context: AreaGuardAreaContext,
) -> None:
    """Check whether the configured area still exists."""

    settings = context.data

    if settings.get(CONF_IS_CENTRAL, False):
        return

    area_id = settings.get(CONF_AREA_ID)

    area_registry = ar.async_get(hass)
    area = area_registry.async_get_area(area_id) if area_id else None

    notification_id = get_area_notification_id(context)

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


def _get_area_contexts(
    entry: ConfigEntry,
) -> list[tuple[str, AreaGuardAreaContext]]:
    """Build the monitoring contexts for a main or legacy entry."""

    subentries = getattr(entry, "subentries", {})

    if subentries:
        return [
            (
                subentry.subentry_id,
                create_area_context(entry, subentry),
            )
            for subentry in subentries.values()
            if subentry.subentry_type == SUBENTRY_TYPE_AREA
        ]

    # A newly created main entry can temporarily have no subentries
    # while its first subentry flow is being completed.
    if getattr(entry, "unique_id", None) == MAIN_CONFIG_UNIQUE_ID:
        return []

    # Transitional compatibility for existing installations.
    # Legacy entries continue working until the new main entry migrates them.
    settings = dict(get_entry_settings(entry))
    settings[CONF_NAME] = entry.title

    legacy_context = AreaGuardAreaContext(
        entry_id=entry.entry_id,
        subentry_id=entry.entry_id,
        title=entry.title,
        data=MappingProxyType(settings),
        options=MappingProxyType(dict(entry.options)),
    )

    return [
        (entry.entry_id, legacy_context),
    ]


async def _async_setup_area_context(
    hass: HomeAssistant,
    entry: ConfigEntry,
    runtime: AreaGuardRuntime,
    runtime_id: str,
    context: AreaGuardAreaContext,
) -> None:
    """Set up modules and resources belonging to one monitoring context."""

    data_manager = await runtime.async_add_entry(runtime_id)

    runtime.area_contexts[runtime_id] = context

    # ---------------------------------------------------------
    # 1. Register cleanup for the shared runtime reference.
    # This callback is registered first, so it runs last.
    # ---------------------------------------------------------

    async def async_release_runtime() -> None:
        """Release the shared runtime reference for this area."""

        await runtime.async_remove_entry(runtime_id)

        if (
            not runtime.active_entry_ids
            and entry.runtime_data is runtime
        ):
            entry.runtime_data = None

    entry.async_on_unload(async_release_runtime)

    # ---------------------------------------------------------
    # 2. Create the area-specific ModuleManager.
    # ---------------------------------------------------------

    module_manager = ModuleManager(
        hass,
        entry,
    )

    runtime.module_managers[runtime_id] = module_manager

    async def async_release_module_manager() -> None:
        """Unload modules belonging to this area."""

        unload_success = await module_manager.async_unload()

        if not unload_success:
            raise RuntimeError(
                f"Could not unload all monitoring modules for "
                f"area context '{runtime_id}'"
            )

        if runtime.module_managers.get(runtime_id) is module_manager:
            runtime.module_managers.pop(runtime_id, None)

    entry.async_on_unload(async_release_module_manager)

    # ---------------------------------------------------------
    # 3. Register and initialize enabled monitoring modules.
    # ---------------------------------------------------------

    battery_module = BatteryMonitoringModule(
        hass,
        entry,
        data_manager,
        context=context,
    )

    module_manager.register(battery_module)

    enabled_modules = set(
        context.data.get(
            CONF_ENABLED_MODULES,
            DEFAULT_ENABLED_MODULES,
        )
    )

    await module_manager.async_setup(
        enabled_modules=enabled_modules,
    )

    if (
        "battery" in enabled_modules
        and not module_manager.is_active("battery")
    ):
        raise RuntimeError(
            f"Battery monitoring could not be initialized for "
            f"area context '{runtime_id}'"
        )

    # ---------------------------------------------------------
    # 4. Create a coordinator only when Battery Monitoring is active.
    # ---------------------------------------------------------

    if module_manager.is_active("battery"):
        active_battery_module = module_manager.get_active_module(
            "battery",
        )

        coordinator = await async_setup_area_guard_coordinator_adapter(
            hass,
            entry,
            active_battery_module,
            coordinator_id=runtime_id,
        )

        runtime.coordinators[runtime_id] = coordinator

        async def async_release_coordinator() -> None:
            """Disconnect this area's coordinator."""

            await coordinator.async_unload()

            if runtime.coordinators.get(runtime_id) is coordinator:
                runtime.coordinators.pop(runtime_id, None)

        entry.async_on_unload(async_release_coordinator)

        unsubscribe_notifications = await async_setup_notifications(
            hass,
            entry,
            coordinator,
            context=context,
        )

        entry.async_on_unload(unsubscribe_notifications)

    # ---------------------------------------------------------
    # 5. Check the configured area and register its listener.
    # Device synchronization happens after the sensor platform creates
    # the AreaGuard device.
    # ---------------------------------------------------------

    await async_check_area(
        hass,
        context,
    )

    async def async_area_registry_changed(
        event: Event,
        area_context: AreaGuardAreaContext = context,
    ) -> None:
        """React to area registry changes."""

        await async_sync_device_area(
            hass,
            entry,
            area_context,
        )

        await async_check_area(
            hass,
            area_context,
        )

    unsubscribe_area_registry = hass.bus.async_listen(
        "area_registry_updated",
        async_area_registry_changed,
    )

    entry.async_on_unload(unsubscribe_area_registry)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up AreaGuard."""

    # Register the AreaGuard panel configuration WebSocket commands.
    async_setup_websocket(hass)

    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                url_path=STATIC_URL,
                path=str(STATIC_DIR),
                cache_headers=False,
            )
        ]
    )

    # The panel belongs to the integration lifecycle, not the ConfigEntry.
    # Therefore, it is registered once and remains available during
    # ConfigEntry reloads caused by settings changes.
    main_entry = hass.config_entries.async_entry_for_domain_unique_id(
        DOMAIN,
        MAIN_CONFIG_UNIQUE_ID,
    )

    if main_entry is not None:
        domain_data = hass.data.setdefault(DOMAIN, {})

        domain_data[PANEL_UNLOAD_KEY] = await async_setup_panel(hass)

    return True


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> bool:
    """Set up AreaGuard from its main or legacy config entry."""

    # ---------------------------------------------------------
    # 1. Complete a pending migration before creating runtime resources.
    # ---------------------------------------------------------

    if entry.data.get(CONF_MIGRATION_PENDING, False):
        legacy_entries = [
            other_entry
            for other_entry in hass.config_entries.async_entries(DOMAIN)
            if (
                other_entry.entry_id != entry.entry_id
                and getattr(other_entry, "unique_id", None)
                != MAIN_CONFIG_UNIQUE_ID
            )
        ]

        migration_result = await async_migrate_legacy_entries(
            hass,
            entry,
            legacy_entries,
            schedule_target_reload=False,
        )

        if migration_result.restart_required:
            _LOGGER.warning(
                "AreaGuard migration completed, but Home Assistant "
                "requires a restart to finish removing legacy entries"
            )

    # ---------------------------------------------------------
    # 2. Create the shared runtime and initialize its area contexts.
    # ---------------------------------------------------------

    runtime = AreaGuardRuntime(hass)
    entry.runtime_data = runtime

    for runtime_id, context in _get_area_contexts(entry):
        await _async_setup_area_context(
            hass,
            entry,
            runtime,
            runtime_id,
            context,
        )

    # ---------------------------------------------------------
    # 3. Forward the sensor platform once for the parent entry.
    # The platform creates one sensor group per active context.
    # ---------------------------------------------------------

    await hass.config_entries.async_forward_entry_setups(
        entry,
        ["sensor"],
    )

    # The AreaGuard device is created by the sensor platform.
    # Synchronize its area only after platform setup.
    for context in runtime.area_contexts.values():
        await async_sync_device_area(
            hass,
            entry,
            context,
        )

    entry.async_on_unload(
        entry.add_update_listener(async_reload_entry)
    )

    # ---------------------------------------------------------
    # 4. Register the existing Lovelace card.
    # ---------------------------------------------------------

    add_extra_js_url(hass, CARD_URL)

    return True


async def async_reload_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> None:
    """Reload AreaGuard when options or subentries change."""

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

    if not unload_ok:
        return False

    runtime: AreaGuardRuntime | None = entry.runtime_data

    if runtime is not None:
        for context in runtime.area_contexts.values():
            await hass.services.async_call(
                "persistent_notification",
                "dismiss",
                {
                    "notification_id": get_area_notification_id(context),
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

    return True


async def async_remove_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> None:
    """Remove integration resources after a ConfigEntry is deleted."""

    # A normal reload must not remove the panel.
    # This callback is only called after the ConfigEntry was actually deleted.
    if entry.unique_id != MAIN_CONFIG_UNIQUE_ID:
        return

    domain_data = hass.data.get(DOMAIN)

    if domain_data is None:
        return

    remove_panel = domain_data.pop(PANEL_UNLOAD_KEY, None)

    if remove_panel is not None:
        remove_panel()

        _LOGGER.info(
            "AreaGuard panel removed because the main ConfigEntry "
            "was deleted"
        )