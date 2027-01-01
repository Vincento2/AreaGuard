
"""Tests for the AreaGuard data manager."""

import asyncio

import pytest

from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)

from custom_components.area_guard.data import AreaGuardDataManager


async def wait_for_inventory_refresh(hass) -> None:
    """Wait for the debounced inventory refresh."""
    await asyncio.sleep(0.15)
    await hass.async_block_till_done()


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
    """Coalesce registry changes into one inventory refresh."""

    manager = AreaGuardDataManager(hass)

    await manager.async_setup()

    updates = []
    manager.async_add_inventory_listener(updates.append)

    area_registry = ar.async_get(hass)
    device_registry = dr.async_get(hass)
    entity_registry = er.async_get(hass)

    # Generate multiple registry changes within one refresh window.
    area = area_registry.async_create("Living Room")

    device = device_registry.async_get_or_create(
        config_entry_id=area_guard_entry.entry_id,
        identifiers={("data_manager_test", "thermostat")},
        name="Thermostat",
    )

    entity = entity_registry.async_get_or_create(
        "sensor",
        "data_manager_test",
        "thermostat_temperature",
        config_entry=area_guard_entry,
        device_id=device.id,
        original_device_class="temperature",
    )

    await wait_for_inventory_refresh(hass)

    assert manager.inventory.get_area(area.id) is not None
    assert manager.inventory.get_device(device.id) is not None
    assert manager.inventory.get_entity(entity.entity_id) is not None

    # All registry events should have caused only one refresh.
    assert len(updates) == 1
    assert updates[0] is manager.inventory

    await manager.async_unload()


async def test_setup_is_idempotent(hass) -> None:
    """Do not register duplicate registry listeners."""

    manager = AreaGuardDataManager(hass)

    await manager.async_setup()
    await manager.async_setup()

    updates = []
    manager.async_add_inventory_listener(updates.append)

    ar.async_get(hass).async_create("Living Room")

    await wait_for_inventory_refresh(hass)

    assert len(updates) == 1

    await manager.async_unload()


async def test_inventory_listener_can_be_unsubscribed(hass) -> None:
    """Stop notifying a listener after unsubscribe."""

    manager = AreaGuardDataManager(hass)

    await manager.async_setup()

    updates = []
    unsubscribe = manager.async_add_inventory_listener(updates.append)

    ar.async_get(hass).async_create("Living Room")

    await wait_for_inventory_refresh(hass)

    assert len(updates) == 1

    unsubscribe()

    ar.async_get(hass).async_create("Bedroom")

    await wait_for_inventory_refresh(hass)

    assert len(updates) == 1

    await manager.async_unload()


async def test_unload_releases_inventory_and_listeners(hass) -> None:
    """Cancel pending refreshes and release all listeners."""

    manager = AreaGuardDataManager(hass)

    await manager.async_setup()

    updates = []
    manager.async_add_inventory_listener(updates.append)

    # Schedule a refresh before unloading.
    ar.async_get(hass).async_create("Pending Area")
    await hass.async_block_till_done()

    assert manager._pending_refresh_unsubscribe is not None

    await manager.async_unload()

    assert manager._registry_unsubscribers == []
    assert manager._inventory_listeners == {}
    assert manager._pending_refresh_unsubscribe is None

    with pytest.raises(RuntimeError, match="has not been set up"):
        manager.get_inventory()

    # The pending refresh must not execute after unloading.
    await wait_for_inventory_refresh(hass)

    assert updates == []

    # Registry changes after unload must not trigger notifications.
    ar.async_get(hass).async_create("Living Room")

    await wait_for_inventory_refresh(hass)

    assert updates == []


async def test_data_manager_provides_current_state(hass) -> None:
    """Provide current Home Assistant states through the data manager."""

    manager = AreaGuardDataManager(hass)
    await manager.async_setup()

    hass.states.async_set("sensor.temperature", "21.5")

    state = manager.get_state("sensor.temperature")

    assert state is not None
    assert state.state == "21.5"

    assert manager.get_state("sensor.unknown") is None

    await manager.async_unload()


async def test_state_changes_are_shared_through_data_manager(hass) -> None:
    """Forward state changes to multiple subscribers."""

    manager = AreaGuardDataManager(hass)
    await manager.async_setup()

    first_received = []
    second_received = []

    unsubscribe_first = manager.subscribe_state_changes(
        {"sensor.shared"},
        first_received.append,
    )

    unsubscribe_second = manager.subscribe_state_changes(
        {"sensor.shared"},
        second_received.append,
    )

    hass.states.async_set("sensor.shared", "10")
    await hass.async_block_till_done()

    assert len(first_received) == 1
    assert len(second_received) == 1

    unsubscribe_first()

    hass.states.async_set("sensor.shared", "20")
    await hass.async_block_till_done()

    assert len(first_received) == 1
    assert len(second_received) == 2

    unsubscribe_second()

    await manager.async_unload()


async def test_unload_removes_state_subscriptions_and_allows_setup_again(
    hass,
) -> None:
    """Remove state subscriptions during unload and support reinitialization."""

    manager = AreaGuardDataManager(hass)

    await manager.async_setup()

    received = []

    manager.subscribe_state_changes(
        {"sensor.tracked"},
        received.append,
    )

    await manager.async_unload()

    with pytest.raises(
        RuntimeError,
        match="before the data manager is set up",
    ):
        manager.subscribe_state_changes(
            {"sensor.tracked"},
            received.append,
        )

    hass.states.async_set("sensor.tracked", "10")
    await hass.async_block_till_done()

    assert received == []

    await manager.async_setup()

    manager.subscribe_state_changes(
        {"sensor.tracked"},
        received.append,
    )

    hass.states.async_set("sensor.tracked", "20")
    await hass.async_block_till_done()

    assert len(received) == 1

    await manager.async_unload()
