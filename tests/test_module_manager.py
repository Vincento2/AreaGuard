
"""Tests for the AreaGuard monitoring module manager."""

import pytest

from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.area_guard.modules import (
    ModuleManager,
    MonitoringModule,
)


class FakeMonitoringModule(MonitoringModule):
    """Test implementation of a monitoring module."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: MockConfigEntry,
        module_id: str,
        calls: list[str],
        *,
        setup_error: bool = False,
        unload_result: bool = True,
        unload_error: bool = False,
    ) -> None:
        """Initialize the fake module."""
        super().__init__(hass, entry)
        self.module_id = module_id
        self.calls = calls
        self.setup_error = setup_error
        self.unload_result = unload_result
        self.unload_error = unload_error

    async def async_setup(self) -> None:
        """Simulate module setup."""
        self.calls.append(f"setup:{self.module_id}")

        if self.setup_error:
            raise RuntimeError("Simulated setup error")

    async def async_unload(self) -> bool:
        """Simulate module unload."""
        self.calls.append(f"unload:{self.module_id}")

        if self.unload_error:
            raise RuntimeError("Simulated unload error")

        return self.unload_result


def create_module(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    module_id: str,
    calls: list[str],
    **kwargs: bool,
) -> FakeMonitoringModule:
    """Create a fake monitoring module."""
    return FakeMonitoringModule(
        hass,
        entry,
        module_id,
        calls,
        **kwargs,
    )


def test_register_rejects_duplicate_module_ids(
    hass: HomeAssistant,
    area_guard_entry: MockConfigEntry,
) -> None:
    """Reject modules with duplicate IDs."""
    manager = ModuleManager(hass, area_guard_entry)
    calls: list[str] = []

    manager.register(
        create_module(hass, area_guard_entry, "battery", calls)
    )

    with pytest.raises(ValueError, match="already registered"):
        manager.register(
            create_module(hass, area_guard_entry, "battery", calls)
        )


async def test_setup_starts_only_enabled_modules_in_sorted_order(
    hass: HomeAssistant,
    area_guard_entry: MockConfigEntry,
) -> None:
    """Start only enabled modules in deterministic order."""
    manager = ModuleManager(hass, area_guard_entry)
    calls: list[str] = []

    manager.register(
        create_module(hass, area_guard_entry, "zeta", calls)
    )
    manager.register(
        create_module(hass, area_guard_entry, "alpha", calls)
    )
    manager.register(
        create_module(hass, area_guard_entry, "disabled", calls)
    )

    await manager.async_setup({"zeta", "alpha"})

    assert calls == [
        "setup:alpha",
        "setup:zeta",
    ]

    assert await manager.async_unload()


async def test_unknown_module_ids_are_rejected(
    hass: HomeAssistant,
    area_guard_entry: MockConfigEntry,
) -> None:
    """Reject enabled module IDs that have not been registered."""
    manager = ModuleManager(hass, area_guard_entry)
    calls: list[str] = []

    manager.register(
        create_module(hass, area_guard_entry, "battery", calls)
    )

    with pytest.raises(ValueError, match="Unknown monitoring modules"):
        await manager.async_setup({"unknown"})

    assert calls == []


async def test_setup_error_does_not_prevent_other_modules(
    hass: HomeAssistant,
    area_guard_entry: MockConfigEntry,
) -> None:
    """Continue setting up other modules after a module failure."""
    manager = ModuleManager(hass, area_guard_entry)
    calls: list[str] = []

    manager.register(
        create_module(
            hass,
            area_guard_entry,
            "battery",
            calls,
            setup_error=True,
        )
    )
    manager.register(
        create_module(hass, area_guard_entry, "connectivity", calls)
    )

    await manager.async_setup({"battery", "connectivity"})

    assert calls == [
        "setup:battery",
        "unload:battery",
        "setup:connectivity",
    ]

    assert await manager.async_unload()

    assert calls[-1] == "unload:connectivity"


async def test_failed_unloads_are_retained_for_retry(
    hass: HomeAssistant,
    area_guard_entry: MockConfigEntry,
) -> None:
    """Keep modules active when unloading fails and retry them later."""
    manager = ModuleManager(hass, area_guard_entry)
    calls: list[str] = []

    manager.register(
        create_module(hass, area_guard_entry, "alpha", calls)
    )
    manager.register(
        create_module(
            hass,
            area_guard_entry,
            "beta",
            calls,
            unload_error=True,
        )
    )
    manager.register(
        create_module(
            hass,
            area_guard_entry,
            "gamma",
            calls,
            unload_result=False,
        )
    )

    await manager.async_setup({"alpha", "beta", "gamma"})

    assert await manager.async_unload() is False

    assert calls[-3:] == [
        "unload:gamma",
        "unload:beta",
        "unload:alpha",
    ]

    assert await manager.async_unload() is False

    assert calls[-2:] == [
        "unload:gamma",
        "unload:beta",
    ]


async def test_setup_does_not_start_active_modules_twice(
    hass: HomeAssistant,
    area_guard_entry: MockConfigEntry,
) -> None:
    """Do not start a module again if it is already active."""
    manager = ModuleManager(hass, area_guard_entry)
    calls: list[str] = []

    manager.register(
        create_module(hass, area_guard_entry, "battery", calls)
    )

    await manager.async_setup({"battery"})
    await manager.async_setup({"battery"})

    assert calls == ["setup:battery"]

    assert await manager.async_unload()

    assert calls == [
        "setup:battery",
        "unload:battery",
    ]


async def test_setup_cleanup_failure_is_retried_during_unload(
    hass: HomeAssistant,
    area_guard_entry: MockConfigEntry,
) -> None:
    """Retry cleanup if setup and its initial cleanup both fail."""
    manager = ModuleManager(hass, area_guard_entry)
    calls: list[str] = []

    module = create_module(
        hass,
        area_guard_entry,
        "battery",
        calls,
        setup_error=True,
        unload_result=False,
    )
    manager.register(module)

    await manager.async_setup({"battery"})

    assert calls == [
        "setup:battery",
        "unload:battery",
    ]

    module.unload_result = True

    assert await manager.async_unload()

    assert calls == [
        "setup:battery",
        "unload:battery",
        "unload:battery",
    ]
