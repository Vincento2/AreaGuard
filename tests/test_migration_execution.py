"""Tests for the AreaGuard legacy migration execution."""

from types import SimpleNamespace

import pytest

from homeassistant.config_entries import ConfigEntryState

from custom_components.area_guard.const import (
    CONF_MIGRATION_PENDING,
    SUBENTRY_TYPE_AREA,
)
from custom_components.area_guard.data import migration


class FakeConfigEntries:
    """Minimal config entry manager for migration tests."""

    def __init__(self, entries, events):
        """Initialize the fake manager."""

        self.entries = {
            entry.entry_id: entry
            for entry in entries
        }
        self.events = events

    def async_get_entry(self, entry_id):
        """Return a registered entry."""

        return self.entries.get(entry_id)

    async def async_unload(self, entry_id):
        """Unload a legacy entry."""

        self.events.append(("unload", entry_id))
        self.entries[entry_id].state = ConfigEntryState.NOT_LOADED
        return True

    async def async_remove(self, entry_id):
        """Remove a previously unloaded legacy entry."""

        self.events.append(("remove", entry_id))
        self.entries.pop(entry_id)

        return {
            "require_restart": False,
        }

    def async_update_entry(self, entry, *, data):
        """Update the target entry."""

        self.events.append(("update", entry.entry_id))
        entry.data = data

    def async_schedule_reload(self, entry_id):
        """Record a scheduled reload."""

        self.events.append(("reload", entry_id))


def create_migration_environment():
    """Create a target entry, legacy entries and a fake HA manager."""

    events = []

    target_entry = SimpleNamespace(
        entry_id="area_guard_main",
        data={
            CONF_MIGRATION_PENDING: True,
        },
        subentries={},
    )

    legacy_entries = []

    for index in range(1, 3):
        legacy_id = f"legacy_{index}"

        legacy_entry = SimpleNamespace(
            entry_id=legacy_id,
            state=ConfigEntryState.LOADED,
        )

        legacy_entries.append(legacy_entry)

        subentry = SimpleNamespace(
            subentry_id=f"subentry_{index}",
            subentry_type=SUBENTRY_TYPE_AREA,
            unique_id=legacy_id,
        )

        target_entry.subentries[subentry.subentry_id] = subentry

    manager = FakeConfigEntries(
        [target_entry, *legacy_entries],
        events,
    )

    hass = SimpleNamespace(
        config_entries=manager,
    )

    return (
        hass,
        target_entry,
        legacy_entries,
        events,
    )


async def test_migration_unloads_moves_and_removes_in_order(
    monkeypatch,
) -> None:
    """Unload all entries before moving registries and removing old entries."""

    (
        hass,
        target_entry,
        legacy_entries,
        events,
    ) = create_migration_environment()

    def move_registry(
        hass,
        source_entry_id,
        target_entry,
        target_subentry_id,
    ):
        """Record a successful registry migration."""

        events.append((
            "move",
            source_entry_id,
            target_subentry_id,
        ))

        return migration.RegistryMigrationResult(
            entities_moved=2,
            devices_moved=1,
        )

    monkeypatch.setattr(
        migration,
        "move_registry_ownership",
        move_registry,
    )

    result = await migration.async_migrate_legacy_entries(
        hass,
        target_entry,
        legacy_entries,
    )

    assert result.entries_removed == 2
    assert result.entities_moved == 4
    assert result.devices_moved == 2
    assert result.restart_required is False

    event_types = [
        event[0]
        for event in events
    ]

    # Both legacy entries must be unloaded first.
    assert event_types[:2] == [
        "unload",
        "unload",
    ]

    # Both registry migrations must finish before removal starts.
    first_remove = event_types.index("remove")
    last_move = max(
        index
        for index, event_type in enumerate(event_types)
        if event_type == "move"
    )

    assert last_move < first_remove

    # The target entry is released only after all old entries are removed.
    assert event_types[-2:] == [
        "update",
        "reload",
    ]

    assert CONF_MIGRATION_PENDING not in target_entry.data
    assert hass.config_entries.async_get_entry("legacy_1") is None
    assert hass.config_entries.async_get_entry("legacy_2") is None


async def test_registry_failure_rolls_back_and_reloads_legacy_entries(
    monkeypatch,
) -> None:
    """Restore earlier migrations if a later registry migration fails."""

    (
        hass,
        target_entry,
        legacy_entries,
        events,
    ) = create_migration_environment()

    def move_registry(
        hass,
        source_entry_id,
        target_entry,
        target_subentry_id,
    ):
        """Fail on the second registry migration."""

        events.append(("move", source_entry_id))

        if source_entry_id == "legacy_2":
            raise RuntimeError("Simulated registry migration failure")

        return migration.RegistryMigrationResult(
            entities_moved=2,
            devices_moved=1,
        )

    def restore_registry(
        hass,
        source_entry_id,
        target_entry,
        target_subentry_id,
    ):
        """Record restored registry ownership."""

        events.append(("restore", source_entry_id))

        return migration.RegistryMigrationResult(
            entities_moved=2,
            devices_moved=1,
        )

    monkeypatch.setattr(
        migration,
        "move_registry_ownership",
        move_registry,
    )

    monkeypatch.setattr(
        migration,
        "restore_registry_ownership",
        restore_registry,
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated registry migration failure",
    ):
        await migration.async_migrate_legacy_entries(
            hass,
            target_entry,
            legacy_entries,
        )

    assert ("restore", "legacy_1") in events

    assert ("reload", "legacy_1") in events
    assert ("reload", "legacy_2") in events

    assert not any(
        event[0] == "remove"
        for event in events
    )

    assert hass.config_entries.async_get_entry("legacy_1") is not None
    assert hass.config_entries.async_get_entry("legacy_2") is not None

    assert CONF_MIGRATION_PENDING in target_entry.data