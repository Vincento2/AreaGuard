"""Tests for migrating AreaGuard registry ownership to config subentries."""

from types import MappingProxyType

import pytest

from homeassistant.config_entries import ConfigSubentry
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from pytest_homeassistant.common import MockConfigEntry

from custom_components.area_guard.const import DOMAIN
from custom_components.area_guard.data.migration import (
    move_registry_ownership,
)


SUBENTRY_TYPE_AREA = "area"


def create_parent_entry(hass):
    """Create the new AreaGuard main config entry."""

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="AreaGuard",
        data={},
    )

    entry.add_to_hass(hass)

    return entry


def create_subentry(hass, parent_entry):
    """Create a target area subentry."""

    subentry = ConfigSubentry(
        data=MappingProxyType({
            "area_id": "living_room",
            "is_central": False,
            "legacy_instance_id": "legacy_living_room",
        }),
        subentry_type=SUBENTRY_TYPE_AREA,
        title="AreaGuard – Living Room",
        unique_id="living_room",
    )

    hass.config_entries.async_add_subentry(
        parent_entry,
        subentry,
    )

    return parent_entry.subentries[subentry.subentry_id]


def create_legacy_entry(hass):
    """Create a legacy AreaGuard config entry."""

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="AreaGuard – Living Room",
        data={
            "area_id": "living_room",
            "is_central": False,
        },
    )

    entry.add_to_hass(hass)

    return entry


def create_area_guard_device(hass, entry):
    """Create the AreaGuard device owned by a legacy entry."""

    registry = dr.async_get(hass)

    return registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={
            (DOMAIN, entry.entry_id),
        },
        name=entry.title,
        manufacturer="AreaGuard",
        model="Area Monitoring",
    )


def create_area_guard_entity(
    hass,
    entry,
    device,
):
    """Create an AreaGuard sensor owned by a legacy entry."""

    registry = er.async_get(hass)

    return registry.async_get_or_create(
        "sensor",
        DOMAIN,
        f"{entry.entry_id}_battery_count",
        config_entry=entry,
        device_id=device.id,
    )


async def test_migration_moves_entities_and_devices(
    hass,
) -> None:
    """Move legacy registry ownership to a new area subentry."""

    parent_entry = create_parent_entry(hass)
    legacy_entry = create_legacy_entry(hass)

    subentry = create_subentry(
        hass,
        parent_entry,
    )

    device = create_area_guard_device(
        hass,
        legacy_entry,
    )

    entity = create_area_guard_entity(
        hass,
        legacy_entry,
        device,
    )

    original_entity_id = entity.entity_id
    original_device_id = device.id

    result = move_registry_ownership(
        hass,
        legacy_entry.entry_id,
        parent_entry,
        subentry.subentry_id,
    )

    entity_registry = er.async_get(hass)
    device_registry = dr.async_get(hass)

    migrated_entity = entity_registry.async_get(
        original_entity_id
    )

    migrated_device = device_registry.async_get(
        original_device_id
    )

    assert migrated_entity is not None
    assert migrated_device is not None

    assert migrated_entity.entity_id == original_entity_id
    assert migrated_entity.config_entry_id == parent_entry.entry_id
    assert migrated_entity.config_subentry_id == subentry.subentry_id

    assert migrated_device.id == original_device_id
    assert migrated_device.config_entry_id == parent_entry.entry_id
    assert migrated_device.config_subentry_id == subentry.subentry_id

    assert result.entities_moved == 1
    assert result.devices_moved == 1


async def test_migration_is_idempotent(
    hass,
) -> None:
    """Do not move registry records a second time."""

    parent_entry = create_parent_entry(hass)
    legacy_entry = create_legacy_entry(hass)

    subentry = create_subentry(
        hass,
        parent_entry,
    )

    device = create_area_guard_device(
        hass,
        legacy_entry,
    )

    create_area_guard_entity(
        hass,
        legacy_entry,
        device,
    )

    first_result = move_registry_ownership(
        hass,
        legacy_entry.entry_id,
        parent_entry,
        subentry.subentry_id,
    )

    second_result = move_registry_ownership(
        hass,
        legacy_entry.entry_id,
        parent_entry,
        subentry.subentry_id,
    )

    assert first_result.entities_moved == 1
    assert first_result.devices_moved == 1

    assert second_result.entities_moved == 0
    assert second_result.devices_moved == 0


async def test_migration_rejects_missing_target_subentry(
    hass,
) -> None:
    """Do not modify registry records when the target is missing."""

    parent_entry = create_parent_entry(hass)
    legacy_entry = create_legacy_entry(hass)

    device = create_area_guard_device(
        hass,
        legacy_entry,
    )

    entity = create_area_guard_entity(
        hass,
        legacy_entry,
        device,
    )

    with pytest.raises(
        ValueError,
        match="does not exist",
    ):
        move_registry_ownership(
            hass,
            legacy_entry.entry_id,
            parent_entry,
            "missing_subentry",
        )

    entity_registry = er.async_get(hass)
    device_registry = dr.async_get(hass)

    unchanged_entity = entity_registry.async_get(
        entity.entity_id
    )

    unchanged_device = device_registry.async_get(
        device.id
    )

    assert unchanged_entity is not None
    assert unchanged_device is not None

    assert unchanged_entity.config_entry_id == legacy_entry.entry_id
    assert unchanged_device.config_entry_id == legacy_entry.entry_id