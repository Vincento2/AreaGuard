
"""Tests for the AreaGuard runtime lifecycle."""

import asyncio

import pytest

from custom_components.area_guard.data.runtime import AreaGuardRuntime


async def test_first_entry_initializes_shared_data_manager(hass) -> None:
    """Initialize the shared data manager for the first entry."""
    runtime = AreaGuardRuntime(hass)

    data_manager = await runtime.async_add_entry("entry_1")

    assert runtime.data_manager is data_manager
    assert runtime.active_entry_ids == frozenset({"entry_1"})
    assert data_manager.inventory is not None

    await runtime.async_remove_entry("entry_1")


async def test_multiple_entries_share_one_data_manager(hass) -> None:
    """Share one data manager between multiple entries."""
    runtime = AreaGuardRuntime(hass)

    first_manager = await runtime.async_add_entry("entry_1")
    second_manager = await runtime.async_add_entry("entry_2")

    assert first_manager is second_manager
    assert runtime.data_manager is first_manager
    assert runtime.active_entry_ids == frozenset(
        {"entry_1", "entry_2"}
    )

    await runtime.async_remove_entry("entry_1")
    await runtime.async_remove_entry("entry_2")


async def test_removing_one_entry_keeps_shared_manager_active(hass) -> None:
    """Keep shared resources while another entry is active."""
    runtime = AreaGuardRuntime(hass)

    data_manager = await runtime.async_add_entry("entry_1")
    await runtime.async_add_entry("entry_2")

    await runtime.async_remove_entry("entry_1")

    assert runtime.data_manager is data_manager
    assert runtime.active_entry_ids == frozenset({"entry_2"})
    assert data_manager.inventory is not None

    await runtime.async_remove_entry("entry_2")


async def test_removing_last_entry_unloads_shared_manager(hass) -> None:
    """Unload shared resources after the last entry is removed."""
    runtime = AreaGuardRuntime(hass)

    data_manager = await runtime.async_add_entry("entry_1")

    await runtime.async_remove_entry("entry_1")

    assert runtime.data_manager is None
    assert runtime.active_entry_ids == frozenset()

    with pytest.raises(
        RuntimeError,
        match="has not been set up",
    ):
        data_manager.get_inventory()


async def test_duplicate_entry_registration_is_idempotent(hass) -> None:
    """Do not count the same config entry more than once."""
    runtime = AreaGuardRuntime(hass)

    first_manager = await runtime.async_add_entry("entry_1")
    second_manager = await runtime.async_add_entry("entry_1")

    assert first_manager is second_manager
    assert runtime.active_entry_ids == frozenset({"entry_1"})

    await runtime.async_remove_entry("entry_1")

    assert runtime.data_manager is None


async def test_removing_unknown_entry_does_nothing(hass) -> None:
    """Ignore attempts to remove entries that were never registered."""
    runtime = AreaGuardRuntime(hass)

    data_manager = await runtime.async_add_entry("entry_1")

    await runtime.async_remove_entry("unknown_entry")

    assert runtime.data_manager is data_manager
    assert runtime.active_entry_ids == frozenset({"entry_1"})

    await runtime.async_remove_entry("entry_1")


async def test_runtime_can_be_initialized_again_after_full_unload(
    hass,
) -> None:
    """Create a fresh data manager after the previous one was unloaded."""
    runtime = AreaGuardRuntime(hass)

    first_manager = await runtime.async_add_entry("entry_1")
    await runtime.async_remove_entry("entry_1")

    second_manager = await runtime.async_add_entry("entry_2")

    assert second_manager is not first_manager
    assert runtime.data_manager is second_manager
    assert runtime.active_entry_ids == frozenset({"entry_2"})

    await runtime.async_remove_entry("entry_2")


async def test_concurrent_entries_share_one_data_manager(hass) -> None:
    """Serialize concurrent acquisitions of shared resources."""
    runtime = AreaGuardRuntime(hass)

    first_manager, second_manager = await asyncio.gather(
        runtime.async_add_entry("entry_1"),
        runtime.async_add_entry("entry_2"),
    )

    assert first_manager is second_manager
    assert runtime.active_entry_ids == frozenset(
        {"entry_1", "entry_2"}
    )

    await runtime.async_remove_entry("entry_1")
    await runtime.async_remove_entry("entry_2")
