"""Migration helpers for the AreaGuard configuration."""

import asyncio
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigEntryState,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from ..const import (
    CONF_AREA_ID,
    CONF_AREA_NOTIFICATIONS,
    CONF_AREA_OVERRIDES,
    CONF_BATTERY_CRITICAL,
    CONF_BATTERY_WARNING,
    CONF_ENABLED_MODULES,
    CONF_IS_CENTRAL,
    CONF_LEGACY_INSTANCE_ID,
    CONF_MIGRATION_PENDING,
    CONF_MODULE_OVERRIDES,
    CONF_MONITOR_AVAILABILITY,
    CONF_NOTIFICATION_MODE,
    CONF_NOTIFICATION_SERVICE,
    CONF_NOTIFICATIONS_ENABLED,
    CONF_NOTIFY_BATTERY_CRITICAL,
    CONF_NOTIFY_BATTERY_WARNING,
    CONF_NOTIFY_OFFLINE,
    CONF_NOTIFY_RECOVERY,
    DEFAULT_BATTERY_CRITICAL,
    DEFAULT_BATTERY_WARNING,
    DEFAULT_MONITOR_AVAILABILITY,
    DEFAULT_NOTIFICATIONS_ENABLED,
    DEFAULT_NOTIFY_BATTERY_CRITICAL,
    DEFAULT_NOTIFY_BATTERY_WARNING,
    DEFAULT_NOTIFY_OFFLINE,
    DEFAULT_NOTIFY_RECOVERY,
    NOTIFICATION_MODE_GLOBAL,
    NOTIFICATION_MODE_PER_AREA,
    SUBENTRY_TYPE_AREA,
)
from ..helpers import get_enabled_modules, get_entry_settings

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class RegistryMigrationResult:
    """Result of moving registry ownership to an AreaGuard subentry."""

    entities_moved: int
    devices_moved: int


@dataclass(frozen=True)
class LegacyMigrationPlan:
    """Prepared configuration for migrating legacy AreaGuard entries."""

    global_options: dict[str, Any]
    subentries: tuple[dict[str, Any], ...]


@dataclass(frozen=True)
class LegacyMigrationResult:
    """Result of the complete legacy migration."""

    entries_removed: int
    entities_moved: int
    devices_moved: int
    restart_required: bool


def _notification_profile(
    settings: dict[str, Any],
) -> dict[str, Any]:
    """Return a complete notification profile."""

    return {
        CONF_NOTIFICATIONS_ENABLED: settings.get(
            CONF_NOTIFICATIONS_ENABLED,
            DEFAULT_NOTIFICATIONS_ENABLED,
        ),
        CONF_NOTIFICATION_SERVICE: settings.get(
            CONF_NOTIFICATION_SERVICE,
        ),
        CONF_NOTIFY_BATTERY_WARNING: settings.get(
            CONF_NOTIFY_BATTERY_WARNING,
            DEFAULT_NOTIFY_BATTERY_WARNING,
        ),
        CONF_NOTIFY_BATTERY_CRITICAL: settings.get(
            CONF_NOTIFY_BATTERY_CRITICAL,
            DEFAULT_NOTIFY_BATTERY_CRITICAL,
        ),
        CONF_NOTIFY_OFFLINE: settings.get(
            CONF_NOTIFY_OFFLINE,
            DEFAULT_NOTIFY_OFFLINE,
        ),
        CONF_NOTIFY_RECOVERY: settings.get(
            CONF_NOTIFY_RECOVERY,
            DEFAULT_NOTIFY_RECOVERY,
        ),
    }


def _entry_sort_key(entry: ConfigEntry) -> tuple[str, str]:
    """Sort legacy entries by creation date and stable ID."""

    created_at = getattr(entry, "created_at", None)

    return (
        created_at.isoformat() if created_at is not None else "",
        entry.entry_id,
    )


def build_legacy_migration_plan(
    legacy_entries: Sequence[ConfigEntry],
) -> LegacyMigrationPlan:
    """Build a migration plan from legacy AreaGuard entries.

    The oldest legacy entry provides the global baseline.

    Settings that differ between entries are retained as individual
    area overrides. Notification settings become individual profiles
    only when the legacy entries have different notification settings.
    """

    if not legacy_entries:
        raise ValueError(
            "At least one legacy AreaGuard entry is required"
        )

    entry_ids = [entry.entry_id for entry in legacy_entries]

    if len(entry_ids) != len(set(entry_ids)):
        raise ValueError(
            "Legacy AreaGuard entry IDs must be unique"
        )

    ordered_entries = sorted(
        legacy_entries,
        key=_entry_sort_key,
    )

    snapshots = [
        (
            entry,
            get_entry_settings(entry),
            get_enabled_modules(entry),
        )
        for entry in ordered_entries
    ]

    _, baseline_settings, _ = snapshots[0]

    global_options: dict[str, Any] = {
        CONF_BATTERY_WARNING: baseline_settings.get(
            CONF_BATTERY_WARNING,
            DEFAULT_BATTERY_WARNING,
        ),
        CONF_BATTERY_CRITICAL: baseline_settings.get(
            CONF_BATTERY_CRITICAL,
            DEFAULT_BATTERY_CRITICAL,
        ),
        CONF_MONITOR_AVAILABILITY: baseline_settings.get(
            CONF_MONITOR_AVAILABILITY,
            DEFAULT_MONITOR_AVAILABILITY,
        ),
        CONF_NOTIFICATION_MODE: NOTIFICATION_MODE_GLOBAL,
    }

    # Make every module enabled by at least one legacy entry
    # globally available. Individual entries retain their exclusions.
    globally_enabled_modules = frozenset().union(
        *(enabled_modules for _, _, enabled_modules in snapshots)
    )

    global_options[CONF_ENABLED_MODULES] = sorted(
        globally_enabled_modules
    )

    notification_profiles = [
        _notification_profile(settings)
        for _, settings, _ in snapshots
    ]

    notifications_differ = any(
        profile != notification_profiles[0]
        for profile in notification_profiles[1:]
    )

    if notifications_differ:
        global_options[CONF_NOTIFICATION_MODE] = (
            NOTIFICATION_MODE_PER_AREA
        )

        global_options.update({
            CONF_NOTIFICATIONS_ENABLED: DEFAULT_NOTIFICATIONS_ENABLED,
            CONF_NOTIFICATION_SERVICE: None,
            CONF_NOTIFY_BATTERY_WARNING: DEFAULT_NOTIFY_BATTERY_WARNING,
            CONF_NOTIFY_BATTERY_CRITICAL: DEFAULT_NOTIFY_BATTERY_CRITICAL,
            CONF_NOTIFY_OFFLINE: DEFAULT_NOTIFY_OFFLINE,
            CONF_NOTIFY_RECOVERY: DEFAULT_NOTIFY_RECOVERY,
        })

    else:
        global_options.update(notification_profiles[0])

    subentries = []

    for entry, settings, enabled_modules in snapshots:
        area_data: dict[str, Any] = {
            CONF_IS_CENTRAL: settings.get(
                CONF_IS_CENTRAL,
                False,
            ),
            CONF_LEGACY_INSTANCE_ID: entry.entry_id,
        }

        if CONF_AREA_ID in settings:
            area_data[CONF_AREA_ID] = settings[CONF_AREA_ID]

        # Preserve threshold and availability differences.
        area_overrides = {}

        area_setting_defaults = {
            CONF_BATTERY_WARNING: DEFAULT_BATTERY_WARNING,
            CONF_BATTERY_CRITICAL: DEFAULT_BATTERY_CRITICAL,
            CONF_MONITOR_AVAILABILITY: DEFAULT_MONITOR_AVAILABILITY,
        }

        for key, default in area_setting_defaults.items():
            value = settings.get(key, default)

            if value != global_options[key]:
                area_overrides[key] = value

        if area_overrides:
            area_data[CONF_AREA_OVERRIDES] = area_overrides

        # Preserve modules that were disabled only in this area.
        module_overrides = {
            module_id: False
            for module_id in globally_enabled_modules
            if module_id not in enabled_modules
        }

        if module_overrides:
            area_data[CONF_MODULE_OVERRIDES] = module_overrides

        # Preserve different notification configurations individually.
        if notifications_differ:
            area_data[CONF_AREA_NOTIFICATIONS] = (
                _notification_profile(settings)
            )

        subentries.append({
            "subentry_type": SUBENTRY_TYPE_AREA,
            "title": entry.title,
            "unique_id": entry.entry_id,
            "data": area_data,
        })

    return LegacyMigrationPlan(
        global_options=global_options,
        subentries=tuple(subentries),
    )


def _get_area_subentry(
    target_entry: ConfigEntry,
    legacy_entry_id: str,
):
    """Find the target area subentry by its legacy entry ID."""

    return next(
        (
            subentry
            for subentry in target_entry.subentries.values()
            if (
                subentry.subentry_type == SUBENTRY_TYPE_AREA
                and subentry.unique_id == legacy_entry_id
            )
        ),
        None,
    )


async def _async_wait_for_entry_stable(
    entry: ConfigEntry,
) -> ConfigEntryState:
    """Wait until a config entry is no longer being set up or unloaded.

    Config entries can be set up concurrently by Home Assistant. A newly
    created main AreaGuard entry may begin migration while an old entry is
    still in SETUP_IN_PROGRESS.

    Home Assistant exposes async_on_state_change() for observing these
    transitions. The listener is removed as soon as the entry is stable.
    """

    transitional_states = {
        ConfigEntryState.SETUP_IN_PROGRESS,
        ConfigEntryState.UNLOAD_IN_PROGRESS,
    }

    if entry.state not in transitional_states:
        return entry.state

    state_changed = asyncio.Event()

    @callback
    def _on_state_change() -> None:
        """Wake the waiter when the config entry changes state."""

        state_changed.set()

    unsubscribe = entry.async_on_state_change(_on_state_change)

    try:
        # Check again after registering to avoid missing a state transition
        # between the initial state check and listener registration.
        while entry.state in transitional_states:
            state_changed.clear()

            if entry.state not in transitional_states:
                break

            await state_changed.wait()

    finally:
        unsubscribe()

    return entry.state


def move_registry_ownership(
    hass: HomeAssistant,
    source_entry_id: str,
    target_entry: ConfigEntry,
    target_subentry_id: str,
) -> RegistryMigrationResult:
    """Move entities and devices from a legacy entry to an AreaGuard subentry.

    Existing entity IDs and device IDs are retained.

    Entities are moved before devices to avoid device registry cleanup
    removing entities during the migration.

    The target subentry must already exist.
    """

    source_entry = hass.config_entries.async_get_entry(source_entry_id)

    if source_entry is None:
        raise ValueError(
            f"Source config entry '{source_entry_id}' does not exist"
        )

    registered_target = hass.config_entries.async_get_entry(
        target_entry.entry_id
    )

    if registered_target is not target_entry:
        raise ValueError(
            "Target config entry is not registered in Home Assistant"
        )

    if target_subentry_id not in target_entry.subentries:
        raise ValueError(
            f"Target subentry '{target_subentry_id}' does not exist"
        )

    entity_registry = er.async_get(hass)
    device_registry = dr.async_get(hass)

    entities = er.async_entries_for_config_entry(
        entity_registry,
        source_entry_id,
    )

    devices = dr.async_entries_for_config_entry(
        device_registry,
        source_entry_id,
    )

    # Preflight all devices before changing registry ownership.
    for device in devices:
        if dr.async_entries_for_parent_device(
            device_registry,
            device.id,
        ):
            raise ValueError(
                f"Device '{device.id}' has child devices and cannot be "
                "migrated automatically"
            )

    moved_entities = []
    moved_devices = []

    try:
        # Move entities first.
        for entity in entities:
            if (
                entity.config_entry_id == target_entry.entry_id
                and entity.config_subentry_id == target_subentry_id
            ):
                continue

            moved_entities.append((
                entity.entity_id,
                entity.config_entry_id,
                entity.config_subentry_id,
            ))

            entity_registry.async_update_entity(
                entity.entity_id,
                config_entry_id=target_entry.entry_id,
                config_subentry_id=target_subentry_id,
            )

        # Move devices after their entities.
        for device in devices:
            if (
                device.config_entry_id == target_entry.entry_id
                and device.config_subentry_id == target_subentry_id
            ):
                continue

            moved_devices.append((
                device.id,
                device.config_entry_id,
                device.config_subentry_id,
            ))

            device_registry.async_update_device(
                device.id,
                new_config_entry_id=target_entry.entry_id,
                new_config_subentry_id=target_subentry_id,
            )

    except Exception as migration_error:
        rollback_errors = []

        # Roll back devices and entities in reverse dependency order.
        for device_id, old_entry_id, old_subentry_id in reversed(
            moved_devices
        ):
            try:
                device_registry.async_update_device(
                    device_id,
                    new_config_entry_id=old_entry_id,
                    new_config_subentry_id=old_subentry_id,
                )
            except Exception as err:
                rollback_errors.append(err)

        for entity_id, old_entry_id, old_subentry_id in reversed(
            moved_entities
        ):
            try:
                entity_registry.async_update_entity(
                    entity_id,
                    config_entry_id=old_entry_id,
                    config_subentry_id=old_subentry_id,
                )
            except Exception as err:
                rollback_errors.append(err)

        if rollback_errors:
            raise RuntimeError(
                "Registry migration failed and rollback was incomplete"
            ) from migration_error

        raise

    return RegistryMigrationResult(
        entities_moved=len(moved_entities),
        devices_moved=len(moved_devices),
    )


def restore_registry_ownership(
    hass: HomeAssistant,
    source_entry_id: str,
    target_entry: ConfigEntry,
    target_subentry_id: str,
) -> RegistryMigrationResult:
    """Restore registry ownership after an incomplete migration."""

    entity_registry = er.async_get(hass)
    device_registry = dr.async_get(hass)

    entities = [
        entity
        for entity in er.async_entries_for_config_entry(
            entity_registry,
            target_entry.entry_id,
        )
        if entity.config_subentry_id == target_subentry_id
    ]

    devices = [
        device
        for device in dr.async_entries_for_config_entry(
            device_registry,
            target_entry.entry_id,
        )
        if device.config_subentry_id == target_subentry_id
    ]

    moved_devices = 0
    moved_entities = 0

    # Restore device ownership before restoring its entities.
    for device in devices:
        device_registry.async_update_device(
            device.id,
            new_config_entry_id=source_entry_id,
            new_config_subentry_id=None,
        )

        moved_devices += 1

    for entity in entities:
        entity_registry.async_update_entity(
            entity.entity_id,
            config_entry_id=source_entry_id,
            config_subentry_id=None,
        )

        moved_entities += 1

    return RegistryMigrationResult(
        entities_moved=moved_entities,
        devices_moved=moved_devices,
    )


def _schedule_reload(
    hass: HomeAssistant,
    entry_ids: Sequence[str],
) -> None:
    """Schedule reloads for existing config entries."""

    for entry_id in entry_ids:
        if hass.config_entries.async_get_entry(entry_id) is not None:
            hass.config_entries.async_schedule_reload(entry_id)


async def async_migrate_legacy_entries(
    hass: HomeAssistant,
    target_entry: ConfigEntry,
    legacy_entries: Sequence[ConfigEntry],
    *,
    schedule_target_reload: bool = True,
) -> LegacyMigrationResult:
    """Migrate legacy config entries into the new AreaGuard parent entry.

    All existing legacy entries are unloaded before registry ownership
    is changed.

    Registry ownership is rolled back if the migration fails before removal
    starts. Once removal starts, the migration remains pending if an error
    occurs. A subsequent run can continue because registry moves are
    idempotent and already removed legacy entries are skipped.

    The target entry must initially carry CONF_MIGRATION_PENDING.

    Set schedule_target_reload to False when this function runs from the
    target entry's own async_setup_entry. Setup can then continue directly
    without scheduling a reload of the entry that is currently loading.
    """

    registered_target = hass.config_entries.async_get_entry(
        target_entry.entry_id
    )

    if registered_target is not target_entry:
        raise ValueError(
            "Target config entry is not registered in Home Assistant"
        )

    if not target_entry.data.get(CONF_MIGRATION_PENDING, False):
        raise ValueError(
            "Target config entry is not marked as migration pending"
        )

    supplied_entries = tuple(legacy_entries)

    supplied_ids = [
        legacy_entry.entry_id
        for legacy_entry in supplied_entries
    ]

    if target_entry.entry_id in supplied_ids:
        raise ValueError(
            "Target config entry cannot also be a legacy entry"
        )

    if len(supplied_ids) != len(set(supplied_ids)):
        raise ValueError(
            "Legacy AreaGuard entry IDs must be unique"
        )

    # Use only entries that still exist in Home Assistant.
    # This makes retries safe when a previous run already removed
    # some legacy entries.
    legacy_entries = tuple(
        registered_entry
        for legacy_entry in supplied_entries
        if (
            registered_entry := hass.config_entries.async_get_entry(
                legacy_entry.entry_id
            )
        ) is not None
    )

    # Validate that every remaining legacy entry has a prepared subentry.
    subentries_by_legacy_id = {}

    for legacy_entry in legacy_entries:
        subentry = _get_area_subentry(
            target_entry,
            legacy_entry.entry_id,
        )

        if subentry is None:
            raise ValueError(
                f"No target subentry exists for legacy entry "
                f"'{legacy_entry.entry_id}'"
            )

        subentries_by_legacy_id[legacy_entry.entry_id] = subentry

    # Phase 1: wait for concurrent setup/unload operations to finish,
    # then unload every legacy entry before touching the registries.
    unloaded_entry_ids = []

    try:
        for legacy_entry in legacy_entries:
            stable_state = await _async_wait_for_entry_stable(
                legacy_entry,
            )

            if stable_state is ConfigEntryState.NOT_LOADED:
                continue

            if stable_state is not ConfigEntryState.LOADED:
                raise RuntimeError(
                    f"Legacy entry '{legacy_entry.entry_id}' reached "
                    f"unsupported state '{stable_state}' while preparing "
                    "for migration"
                )

            unload_success = await hass.config_entries.async_unload(
                legacy_entry.entry_id
            )

            if not unload_success:
                raise RuntimeError(
                    f"Could not unload legacy entry "
                    f"'{legacy_entry.entry_id}'"
                )

            unloaded_entry_ids.append(legacy_entry.entry_id)

    except Exception:
        _schedule_reload(hass, unloaded_entry_ids)
        raise

    # Phase 2: transfer all registry ownership.
    migrated_subentries: list[tuple[str, str]] = []

    total_entities_moved = 0
    total_devices_moved = 0

    try:
        for legacy_entry in legacy_entries:
            subentry = subentries_by_legacy_id[
                legacy_entry.entry_id
            ]

            # Record the current source before starting the move.
            # If a partial transfer and its internal rollback both fail,
            # the outer rollback can still attempt to restore this source.
            migrated_subentries.append((
                legacy_entry.entry_id,
                subentry.subentry_id,
            ))

            result = move_registry_ownership(
                hass,
                legacy_entry.entry_id,
                target_entry,
                subentry.subentry_id,
            )

            total_entities_moved += result.entities_moved
            total_devices_moved += result.devices_moved

    except Exception as migration_error:
        rollback_errors = []

        for source_entry_id, subentry_id in reversed(
            migrated_subentries
        ):
            try:
                restore_registry_ownership(
                    hass,
                    source_entry_id,
                    target_entry,
                    subentry_id,
                )
            except Exception as err:
                rollback_errors.append(err)

                _LOGGER.exception(
                    "Failed to restore registry ownership for legacy "
                    "entry %s",
                    source_entry_id,
                )

        if rollback_errors:
            raise RuntimeError(
                "AreaGuard migration failed and registry rollback "
                "was incomplete. Legacy entries remain unloaded."
            ) from migration_error

        _schedule_reload(hass, unloaded_entry_ids)
        raise

    # Phase 3: remove old entries only after every registry migration
    # has completed successfully.
    entries_removed = 0
    restart_required = False

    for legacy_entry in legacy_entries:
        # The source entry may already have been removed by a previous run.
        if (
            hass.config_entries.async_get_entry(
                legacy_entry.entry_id
            )
            is None
        ):
            continue

        try:
            removal_result = await hass.config_entries.async_remove(
                legacy_entry.entry_id
            )
        except Exception as err:
            raise RuntimeError(
                "Registry ownership has been migrated, but removal of "
                f"legacy entry '{legacy_entry.entry_id}' failed. "
                "Migration remains pending and can be retried."
            ) from err

        entries_removed += 1

        restart_required = (
            restart_required
            or removal_result.get("require_restart", False)
        )

        if removal_result.get("require_restart", False):
            _LOGGER.warning(
                "Removing legacy AreaGuard entry %s requires a Home "
                "Assistant restart to complete cleanup",
                legacy_entry.entry_id,
            )

    # Phase 4: release the new parent entry for normal setup.
    updated_data = dict(target_entry.data)
    updated_data.pop(CONF_MIGRATION_PENDING, None)

    hass.config_entries.async_update_entry(
        target_entry,
        data=updated_data,
    )

    if schedule_target_reload:
        hass.config_entries.async_schedule_reload(
            target_entry.entry_id
        )

    _LOGGER.info(
        "AreaGuard migration completed: %s entries removed, "
        "%s entities and %s devices transferred",
        entries_removed,
        total_entities_moved,
        total_devices_moved,
    )

    return LegacyMigrationResult(
        entries_removed=entries_removed,
        entities_moved=total_entities_moved,
        devices_moved=total_devices_moved,
        restart_required=restart_required,
    )