
"""Tests for the AreaGuard data manager."""

import pytest

from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)

from custom_components.area_guard.data import AreaGuardDataManager


async def test_data_manager_builds_initial_inventory(hass) -> None:
    """Build the initial inventory during setup."""

    area_registry = ar.async_get(hass)
    area = area_registry.async_create("Living Room")

    manager = AreaGuardDataManager(hass)

    await manager.async_setup()

    assert manager.inventory.get_area(area.id) is not None
    assert manager.get_inventory() is manager.inventory

    await manager.async_unload()


async def test_registry_changes_refresh_inventory(
    hass,
    area_guard_entry,
) -> None:
    """Refresh inventory after area, device and entity registry changes."""

    manager = AreaGuardDataManager(hass)

    await manager.async_setup()

    updates = []
    manager.async_add_inventory_listener(updates.append)

    area_registry = ar.async_get(hass)
    device_registry = dr.async_get(hass)
    entity_registry = er.async_get(hass)

    # Area registry update.
    area = area_registry.async_create("Living Room")
    await hass.async_block_till_done()

    assert manager.inventory.get_area(area.id) is not None

    # Device registry update.
    device = device_registry.async_get_or_create(
        config_entry_id=area_guard_entry.entry_id,
        identifiers={("data_manager_test", "thermostat")},
        name="Thermostat",
    )

    await hass.async_block_till_done()

    assert manager.inventory.get_device(device.id) is not None

    # Entity registry update.
    entity = entity_registry.async_get_or_create(
        "sensor",
        "data_manager_test",
        "thermostat_temperature",
        config_entry=area_guard_entry,
        device_id=device.id,
        original_device_class="temperature",
    )

    await hass.async_block_till_done()

    assert manager.inventory.get_entity(entity.entity_id) is not None
    assert len(updates) >= 3

    assert updates[-1] is manager.inventory

    await manager.async_unload()


async def test_setup_is_idempotent(hass) -> None:
    """Do not register duplicate registry listeners."""

    manager = AreaGuardDataManager(hass)

    await manager.async_setup()
    await manager.async_setup()

    updates = []
    manager.async_add_inventory_listener(updates.append)

    ar.async_get(hass).async_create("Living Room")

    await hass.async_block_till_done()

    assert len(updates) == 1

    await manager.async_unload()


async def test_inventory_listener_can_be_unsubscribed(hass) -> None:
    """Stop notifying a listener after unsubscribe."""

    manager = AreaGuardDataManager(hass)

    await manager.async_setup()

    updates = []
    unsubscribe = manager.async_add_inventory_listener(updates.append)

    ar.async_get(hass).async_create("Living Room")

    await hass.async_block_till_done()

    assert len(updates) == 1

    unsubscribe()

    ar.async_get(hass).async_create("Bedroom")

    await hass.async_block_till_done()

    assert len(updates) == 1

    await manager.async_unload()


async def test_unload_releases_inventory_and_listeners(hass) -> None:
    """Release inventory and all listeners during unload."""

    manager = AreaGuardDataManager(hass)

    await manager.async_setup()

    updates = []
    manager.async_add_inventory_listener(updates.append)

    await manager.async_unload()

    assert manager._registry_unsubscribers == []
    assert manager._inventory_listeners == {}

    with pytest.raises(RuntimeError, match="has not been set up"):
        manager.get_inventory()

    ar.async_get(hass).async_create("Living Room")

    await hass.async_block_till_done()

    assert updates == []
