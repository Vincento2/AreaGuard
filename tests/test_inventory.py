
"""Tests for the AreaGuard inventory."""

import pytest

from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)

from custom_components.area_guard.data import Inventory


async def test_inventory_builds_registry_records_and_indexes(
    hass,
    area_guard_entry,
) -> None:
    """Build records and resolve effective area assignments."""

    area_registry = ar.async_get(hass)
    device_registry = dr.async_get(hass)
    entity_registry = er.async_get(hass)

    living_room = area_registry.async_create("Living Room")
    bedroom = area_registry.async_create("Bedroom")

    device = device_registry.async_get_or_create(
        config_entry_id=area_guard_entry.entry_id,
        identifiers={("inventory_test", "thermostat")},
        name="Thermostat",
        manufacturer="Example",
        model="TRV",
    )

    device_registry.async_update_device(
        device.id,
        area_id=living_room.id,
    )

    battery = entity_registry.async_get_or_create(
        "sensor",
        "inventory_test",
        "thermostat_battery",
        config_entry=area_guard_entry,
        device_id=device.id,
        original_device_class="battery",
        original_name="Battery",
        unit_of_measurement="%",
    )

    direct_area_entity = entity_registry.async_get_or_create(
        "sensor",
        "inventory_test",
        "direct_area_sensor",
        config_entry=area_guard_entry,
        device_id=device.id,
        original_name="Direct Area Sensor",
    )

    entity_registry.async_update_entity(
        direct_area_entity.entity_id,
        area_id=bedroom.id,
    )

    standalone = entity_registry.async_get_or_create(
        "sensor",
        "inventory_test",
        "standalone_sensor",
        config_entry=area_guard_entry,
    )

    inventory = Inventory.from_home_assistant(hass)

    # Entity records.
    battery_record = inventory.get_entity(battery.entity_id)

    assert battery_record is not None
    assert battery_record.device_id == device.id
    assert battery_record.domain == "sensor"
    assert battery_record.original_device_class == "battery"
    assert battery_record.effective_area_id == living_room.id
    assert battery_record.unit_of_measurement == "%"

    direct_record = inventory.get_entity(direct_area_entity.entity_id)

    assert direct_record is not None
    assert direct_record.area_id == bedroom.id
    assert direct_record.effective_area_id == bedroom.id

    standalone_record = inventory.get_entity(standalone.entity_id)

    assert standalone_record is not None
    assert standalone_record.device_id is None
    assert standalone_record.effective_area_id is None

    # Device records.
    device_record = inventory.get_device(device.id)

    assert device_record is not None
    assert device_record.name == "Thermostat"
    assert device_record.manufacturer == "Example"
    assert device_record.model == "TRV"
    assert device_record.effective_area_id == living_room.id

    # Area records.
    area_record = inventory.get_area(living_room.id)

    assert area_record is not None
    assert area_record.name == "Living Room"

    # Device index.
    device_entities = inventory.get_entities_for_device(device.id)

    assert {entity.entity_id for entity in device_entities} == {
        battery.entity_id,
        direct_area_entity.entity_id,
    }

    # Effective area indexes.
    living_room_entities = inventory.get_entities_for_area(living_room.id)

    assert {entity.entity_id for entity in living_room_entities} == {
        battery.entity_id,
    }

    bedroom_entities = inventory.get_entities_for_area(bedroom.id)

    assert {entity.entity_id for entity in bedroom_entities} == {
        direct_area_entity.entity_id,
    }

    living_room_devices = inventory.get_devices_for_area(living_room.id)

    assert {item.device_id for item in living_room_devices} == {
        device.id,
    }


async def test_inventory_includes_child_devices_and_inherited_areas(
    hass,
    area_guard_entry,
) -> None:
    """Include child devices and resolve their inherited areas."""

    area_registry = ar.async_get(hass)
    device_registry = dr.async_get(hass)
    entity_registry = er.async_get(hass)

    living_room = area_registry.async_create("Living Room")

    parent = device_registry.async_get_or_create(
        config_entry_id=area_guard_entry.entry_id,
        identifiers={("inventory_test", "parent")},
        name="Parent Device",
    )

    device_registry.async_update_device(
        parent.id,
        area_id=living_room.id,
    )

    child = device_registry.async_get_or_create_child(
        config_entry_id=area_guard_entry.entry_id,
        identifiers={("inventory_test", "child")},
        parent_device_id=parent.id,
        name="Child Device",
    )

    child_entity = entity_registry.async_get_or_create(
        "sensor",
        "inventory_test",
        "child_temperature",
        config_entry=area_guard_entry,
        device_id=child.id,
        original_device_class="temperature",
    )

    inventory = Inventory.from_home_assistant(hass)

    child_record = inventory.get_device(child.id)

    assert child_record is not None
    assert child_record.parent_device_id == parent.id
    assert child_record.effective_area_id == living_room.id

    entity_record = inventory.get_entity(child_entity.entity_id)

    assert entity_record is not None
    assert entity_record.effective_area_id == living_room.id

    area_devices = inventory.get_devices_for_area(living_room.id)

    assert {device.device_id for device in area_devices} == {
        parent.id,
        child.id,
    }


async def test_inventory_returns_empty_results_for_unknown_ids(
    hass,
) -> None:
    """Return empty results for unknown registry IDs."""

    inventory = Inventory.from_home_assistant(hass)

    assert inventory.get_entity("sensor.does_not_exist") is None
    assert inventory.get_device("unknown_device") is None
    assert inventory.get_area("unknown_area") is None

    assert inventory.get_entities_for_device("unknown_device") == ()
    assert inventory.get_entities_for_area("unknown_area") == ()
    assert inventory.get_devices_for_area("unknown_area") == ()


async def test_inventory_mappings_are_read_only(hass) -> None:
    """Prevent modifications to the inventory indexes."""

    inventory = Inventory.from_home_assistant(hass)

    with pytest.raises(TypeError):
        inventory._entities_by_id["sensor.fake"] = None

    with pytest.raises(TypeError):
        inventory._areas_by_id["fake_area"] = None
