"""Tests for the AreaGuard sensor platform."""

from types import MappingProxyType, SimpleNamespace

from custom_components.area_guard.const import (
    CONF_IS_CENTRAL,
    CONF_MONITOR_AVAILABILITY,
)
from custom_components.area_guard.data.context import AreaGuardAreaContext
from custom_components.area_guard.sensor import async_setup_entry


class FakeCoordinator:
    """Minimal coordinator for sensor platform tests."""

    def __init__(self):
        """Initialize the coordinator."""

        self.data = {
            "battery_count": 2,
            "warning_count": 1,
            "critical_count": 0,
            "offline_battery_count": 0,
            "offline_device_count": 0,
            "battery_details": [],
        }

        self.last_update_success = True

    def async_add_listener(self, listener):
        """Register a coordinator listener."""

        return lambda: None


def create_context(
    *,
    entry_id: str,
    subentry_id: str,
    title: str,
    monitor_availability: bool,
) -> AreaGuardAreaContext:
    """Create an area context for a sensor test."""

    return AreaGuardAreaContext(
        entry_id=entry_id,
        subentry_id=subentry_id,
        title=title,
        data=MappingProxyType({
            CONF_IS_CENTRAL: False,
            CONF_MONITOR_AVAILABILITY: monitor_availability,
        }),
        options=MappingProxyType({}),
    )


async def test_sensor_platform_creates_separate_groups_per_subentry():
    """Create independent sensor groups for active monitoring subentries."""

    living_room_context = create_context(
        entry_id="legacy_living_room",
        subentry_id="subentry_living_room",
        title="Wohnzimmer",
        monitor_availability=True,
    )

    bedroom_context = create_context(
        entry_id="legacy_bedroom",
        subentry_id="subentry_bedroom",
        title="Schlafzimmer",
        monitor_availability=False,
    )

    living_room_coordinator = FakeCoordinator()
    bedroom_coordinator = FakeCoordinator()

    runtime = SimpleNamespace(
        area_contexts={
            "subentry_living_room": living_room_context,
            "subentry_bedroom": bedroom_context,
        },
        coordinators={
            "subentry_living_room": living_room_coordinator,
            "subentry_bedroom": bedroom_coordinator,
        },
    )

    entry = SimpleNamespace(
        runtime_data=runtime,
        subentries={
            "subentry_living_room": object(),
            "subentry_bedroom": object(),
        },
    )

    added_groups = []

    def async_add_entities(entities, *, config_subentry_id):
        """Capture entities and their subentry assignment."""

        added_groups.append({
            "subentry_id": config_subentry_id,
            "entities": entities,
        })

    await async_setup_entry(
        hass=SimpleNamespace(),
        entry=entry,
        async_add_entities=async_add_entities,
    )

    assert len(added_groups) == 2

    groups = {
        group["subentry_id"]: group["entities"]
        for group in added_groups
    }

    assert len(groups["subentry_living_room"]) == 5
    assert len(groups["subentry_bedroom"]) == 3

    living_room_ids = {
        entity.unique_id
        for entity in groups["subentry_living_room"]
    }

    bedroom_ids = {
        entity.unique_id
        for entity in groups["subentry_bedroom"]
    }

    assert living_room_ids == {
        "legacy_living_room_battery_count",
        "legacy_living_room_battery_warnings",
        "legacy_living_room_battery_critical",
        "legacy_living_room_offline_batteries",
        "legacy_living_room_offline_devices",
    }

    assert bedroom_ids == {
        "legacy_bedroom_battery_count",
        "legacy_bedroom_battery_warnings",
        "legacy_bedroom_battery_critical",
    }


async def test_sensor_platform_skips_subentries_without_battery_coordinator():
    """Do not create battery sensors when the battery module is inactive."""

    context = create_context(
        entry_id="legacy_disabled",
        subentry_id="subentry_disabled",
        title="Arbeitszimmer",
        monitor_availability=True,
    )

    runtime = SimpleNamespace(
        area_contexts={
            "subentry_disabled": context,
        },
        coordinators={},
    )

    entry = SimpleNamespace(
        runtime_data=runtime,
        subentries={
            "subentry_disabled": object(),
        },
    )

    added_groups = []

    def async_add_entities(entities, *, config_subentry_id):
        added_groups.append((entities, config_subentry_id))

    await async_setup_entry(
        hass=SimpleNamespace(),
        entry=entry,
        async_add_entities=async_add_entities,
    )

    assert added_groups == []


async def test_legacy_sensor_group_is_registered_without_subentry():
    """Keep legacy sensors attached to their original ConfigEntry."""

    context = create_context(
        entry_id="legacy_entry_123",
        subentry_id="legacy_entry_123",
        title="Altes Wohnzimmer",
        monitor_availability=False,
    )

    runtime = SimpleNamespace(
        area_contexts={
            "legacy_entry_123": context,
        },
        coordinators={
            "legacy_entry_123": FakeCoordinator(),
        },
    )

    entry = SimpleNamespace(
        runtime_data=runtime,
        subentries={},
    )

    added_groups = []

    def async_add_entities(entities, **kwargs):
        added_groups.append({
            "entities": entities,
            "kwargs": kwargs,
        })

    await async_setup_entry(
        hass=SimpleNamespace(),
        entry=entry,
        async_add_entities=async_add_entities,
    )

    assert len(added_groups) == 1
    assert len(added_groups[0]["entities"]) == 3

    assert added_groups[0]["kwargs"] == {}

    assert {
        entity.unique_id
        for entity in added_groups[0]["entities"]
    } == {
        "legacy_entry_123_battery_count",
        "legacy_entry_123_battery_warnings",
        "legacy_entry_123_battery_critical",
    }