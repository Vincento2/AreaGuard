
"""Tests for AreaGuard shared data models."""

from dataclasses import FrozenInstanceError

import pytest

from custom_components.area_guard.data import (
    AreaRecord,
    DeviceRecord,
    EntityRecord,
)


@pytest.mark.parametrize(
    "record",
    [
        EntityRecord(
            registry_id="registry-1",
            entity_id="sensor.test",
            unique_id="unique-1",
            domain="sensor",
            platform="test",
        ),
        DeviceRecord(
            device_id="device-1",
        ),
        AreaRecord(
            area_id="area-1",
            name="Living Room",
        ),
    ],
    ids=["entity", "device", "area"],
)
def test_records_are_immutable_and_slotted(record) -> None:
    """Ensure all data records are immutable and use slots."""

    assert not hasattr(record, "__dict__")

    with pytest.raises(FrozenInstanceError):
        record.name = "Changed"


def test_entity_record_defaults() -> None:
    """Verify entity record defaults."""

    record = EntityRecord(
        registry_id="registry-1",
        entity_id="sensor.battery",
        unique_id="battery-1",
        domain="sensor",
        platform="test",
    )

    assert record.device_id is None
    assert record.area_id is None
    assert record.effective_area_id is None
    assert record.device_class is None
    assert record.disabled_by is None
    assert record.has_entity_name is False
    assert record.supported_features == 0
    assert record.labels == frozenset()


def test_device_record_defaults_and_area_inheritance() -> None:
    """Verify device record defaults and effective area."""

    record = DeviceRecord(
        device_id="device-1",
        parent_device_id="parent-1",
        effective_area_id="living_room",
    )

    assert record.area_id is None
    assert record.effective_area_id == "living_room"
    assert record.parent_device_id == "parent-1"
    assert record.config_entry_id is None
    assert record.disabled_by is None
    assert record.labels == frozenset()


def test_area_record_defaults() -> None:
    """Verify area record defaults."""

    record = AreaRecord(
        area_id="area-1",
        name="Living Room",
    )

    assert record.floor_id is None
    assert record.aliases == frozenset()
    assert record.labels == frozenset()
    assert record.icon is None
    assert record.picture is None
    assert record.temperature_entity_id is None
    assert record.humidity_entity_id is None
    assert record.occupancy_entity_id is None


def test_area_record_preserves_occupancy_entity() -> None:
    """Preserve the occupancy entity assigned to an area."""

    record = AreaRecord(
        area_id="area-1",
        name="Living Room",
        occupancy_entity_id="binary_sensor.living_room_occupancy",
    )

    assert (
        record.occupancy_entity_id
        == "binary_sensor.living_room_occupancy"
    )


def test_record_collections_are_immutable() -> None:
    """Ensure record collections cannot be modified."""

    entity = EntityRecord(
        registry_id="registry-1",
        entity_id="sensor.test",
        unique_id="unique-1",
        domain="sensor",
        platform="test",
        labels=frozenset({"important"}),
    )

    assert entity.labels == frozenset({"important"})

    with pytest.raises(AttributeError):
        entity.labels.add("another")
