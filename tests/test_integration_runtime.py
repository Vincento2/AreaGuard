
"""Tests for the AreaGuard integration runtime lifecycle."""

import inspect
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from homeassistant.config_entries import ConfigEntryState

import custom_components.area_guard as integration
import custom_components.area_guard.data.data_manager as data_manager_module
from custom_components.area_guard.const import DOMAIN
from custom_components.area_guard.data.runtime import AreaGuardRuntime
from custom_components.area_guard.modules.manager import ModuleManager


class FakeConfigEntry:
    """Minimal config entry for integration lifecycle tests."""

    def __init__(self, entry_id: str) -> None:
        """Initialize the fake config entry."""
        self.entry_id = entry_id
        self.title = f"AreaGuard {entry_id}"
        self.state = ConfigEntryState.LOADED
        self._unload_callbacks = []

    def async_on_unload(self, callback) -> None:
        """Register an unload callback."""
        self._unload_callbacks.append(callback)

    def add_update_listener(self, listener):
        """Register a dummy update listener."""
        return lambda: None

    async def async_process_on_unload(self) -> None:
        """Execute registered unload callbacks in reverse order."""
        while self._unload_callbacks:
            callback = self._unload_callbacks.pop()
            result = callback()

            if inspect.isawaitable(result):
                await result


class FakeBatteryModule:
    """Minimal battery monitoring module for integration tests."""

    module_id = "battery"

    def __init__(
        self,
        hass,
        entry,
        data_manager,
    ) -> None:
        """Initialize the fake battery module."""
        self.hass = hass
        self.entry = entry
        self.data_manager = data_manager
        self.setup_calls = 0
        self.unload_calls = 0

    async def async_setup(self) -> None:
        """Record module setup."""
        self.setup_calls += 1

    async def async_unload(self) -> bool:
        """Record module unload."""
        self.unload_calls += 1
        return True


class FakeCoordinator:
    """Minimal coordinator adapter for integration tests."""

    def __init__(self, battery_module) -> None:
        """Initialize the fake coordinator."""
        self.battery_module = battery_module
        self.unloaded = False

    async def async_unload(self) -> None:
        """Record coordinator unload."""
        self.unloaded = True


@pytest.fixture
def integration_environment(hass, monkeypatch):
    """Prepare mocked dependencies for integration lifecycle tests."""

    entries = []
    coordinators = {}
    battery_modules = {}

    # Avoid initializing Home Assistant's entity registry and its
    # periodic cleanup timer in these lifecycle tests.
    test_inventory = SimpleNamespace(
        entities=(),
        devices=(),
        areas=(),
    )

    monkeypatch.setattr(
        data_manager_module.Inventory,
        "from_home_assistant",
        staticmethod(lambda hass: test_inventory),
    )

    def create_battery_module(hass, entry, data_manager):
        """Create and record a fake battery monitoring module."""
        module = FakeBatteryModule(
            hass,
            entry,
            data_manager,
        )
        battery_modules[entry.entry_id] = module
        return module

    async def setup_coordinator_adapter(
        hass,
        entry,
        battery_module,
    ):
        """Create a fake coordinator adapter for an active module."""
        coordinator = FakeCoordinator(battery_module)
        coordinators[entry.entry_id] = coordinator
        return coordinator

    async def setup_notifications(hass, entry, coordinator):
        """Return a dummy notification unsubscribe callback."""
        return lambda: None

    async def async_noop(*args, **kwargs):
        """Replace unrelated integration setup operations."""
        return None

    monkeypatch.setattr(
        integration,
        "BatteryMonitoringModule",
        create_battery_module,
    )
    monkeypatch.setattr(
        integration,
        "async_setup_area_guard_coordinator_adapter",
        setup_coordinator_adapter,
    )
    monkeypatch.setattr(
        integration,
        "async_setup_notifications",
        setup_notifications,
    )
    monkeypatch.setattr(
        integration,
        "async_sync_device_area",
        async_noop,
    )
    monkeypatch.setattr(
        integration,
        "async_check_area",
        async_noop,
    )

    monkeypatch.setattr(
        integration,
        "add_extra_js_url",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        integration,
        "remove_extra_js_url",
        lambda *args, **kwargs: None,
    )

    config_entries_class = type(hass.config_entries)

    monkeypatch.setattr(
        config_entries_class,
        "async_forward_entry_setups",
        AsyncMock(),
    )

    platform_unload = AsyncMock(return_value=True)

    monkeypatch.setattr(
        config_entries_class,
        "async_unload_platforms",
        platform_unload,
    )

    # Fake entries are visible only to AreaGuard.
    # Home Assistant's own teardown uses the original method.
    original_async_entries = config_entries_class.async_entries

    def async_entries(self, domain=None):
        """Return fake entries only for the AreaGuard integration."""
        if domain == DOMAIN:
            return entries

        return original_async_entries(self, domain)

    monkeypatch.setattr(
        config_entries_class,
        "async_entries",
        async_entries,
    )

    service_registry_class = type(hass.services)

    monkeypatch.setattr(
        service_registry_class,
        "async_call",
        AsyncMock(),
    )

    def create_entry(entry_id: str) -> FakeConfigEntry:
        """Create and register a fake config entry."""
        entry = FakeConfigEntry(entry_id)
        entries.append(entry)
        return entry

    async def unload_entry(entry: FakeConfigEntry) -> bool:
        """Unload an entry and process callbacks on success."""
        unload_success = await integration.async_unload_entry(
            hass,
            entry,
        )

        if unload_success:
            await entry.async_process_on_unload()
            entry.state = ConfigEntryState.NOT_LOADED

        return unload_success

    return {
        "create_entry": create_entry,
        "coordinators": coordinators,
        "battery_modules": battery_modules,
        "platform_unload": platform_unload,
        "unload_entry": unload_entry,
    }


async def test_setup_creates_shared_runtime_and_battery_module(
    hass,
    integration_environment,
) -> None:
    """Set up the runtime, module manager and battery module."""

    entry = integration_environment["create_entry"]("entry_1")

    await integration.async_setup_entry(hass, entry)

    runtime = hass.data[DOMAIN][integration.RUNTIME_KEY]
    module_managers = hass.data[DOMAIN][integration.MODULE_MANAGERS_KEY]
    module_manager = module_managers["entry_1"]
    battery_module = integration_environment["battery_modules"]["entry_1"]
    coordinator = integration_environment["coordinators"]["entry_1"]

    assert isinstance(runtime, AreaGuardRuntime)
    assert runtime.active_entry_ids == frozenset({"entry_1"})
    assert runtime.data_manager is not None

    assert isinstance(module_manager, ModuleManager)
    assert module_manager.is_active("battery")
    assert module_manager.get_active_module("battery") is battery_module

    assert battery_module.setup_calls == 1
    assert battery_module.data_manager is runtime.data_manager

    domain_data_coordinator = hass.data[DOMAIN][entry.entry_id]
    assert domain_data_coordinator is coordinator
    assert coordinator.battery_module is battery_module

    await integration_environment["unload_entry"](entry)

    assert integration.RUNTIME_KEY not in hass.data[DOMAIN]
    assert integration.MODULE_MANAGERS_KEY not in hass.data[DOMAIN]
    assert entry.entry_id not in hass.data[DOMAIN]

    assert battery_module.unload_calls == 1
    assert coordinator.unloaded


async def test_multiple_entries_share_runtime_but_not_modules(
    hass,
    integration_environment,
) -> None:
    """Share the DataManager while keeping modules entry-specific."""

    first_entry = integration_environment["create_entry"]("entry_1")
    second_entry = integration_environment["create_entry"]("entry_2")

    await integration.async_setup_entry(hass, first_entry)
    await integration.async_setup_entry(hass, second_entry)

    runtime = hass.data[DOMAIN][integration.RUNTIME_KEY]
    module_managers = hass.data[DOMAIN][integration.MODULE_MANAGERS_KEY]

    first_module = integration_environment["battery_modules"]["entry_1"]
    second_module = integration_environment["battery_modules"]["entry_2"]

    assert runtime.active_entry_ids == frozenset(
        {"entry_1", "entry_2"}
    )

    assert module_managers["entry_1"] is not module_managers["entry_2"]
    assert first_module is not second_module

    assert first_module.data_manager is runtime.data_manager
    assert second_module.data_manager is runtime.data_manager

    assert integration_environment["coordinators"]["entry_1"].battery_module is first_module
    assert integration_environment["coordinators"]["entry_2"].battery_module is second_module

    await integration_environment["unload_entry"](first_entry)
    await integration_environment["unload_entry"](second_entry)


async def test_unloading_one_entry_keeps_other_entry_active(
    hass,
    integration_environment,
) -> None:
    """Keep the other entry's runtime and module active."""

    first_entry = integration_environment["create_entry"]("entry_1")
    second_entry = integration_environment["create_entry"]("entry_2")

    await integration.async_setup_entry(hass, first_entry)
    await integration.async_setup_entry(hass, second_entry)

    runtime = hass.data[DOMAIN][integration.RUNTIME_KEY]

    first_module = integration_environment["battery_modules"]["entry_1"]
    second_module = integration_environment["battery_modules"]["entry_2"]

    first_coordinator = integration_environment["coordinators"]["entry_1"]
    second_coordinator = integration_environment["coordinators"]["entry_2"]

    unload_success = await integration_environment["unload_entry"](
        first_entry
    )

    assert unload_success is True

    assert runtime.active_entry_ids == frozenset({"entry_2"})
    assert runtime.data_manager is not None
    assert hass.data[DOMAIN][integration.RUNTIME_KEY] is runtime

    assert first_module.unload_calls == 1
    assert second_module.unload_calls == 0

    assert first_coordinator.unloaded
    assert not second_coordinator.unloaded

    assert "entry_1" not in hass.data[DOMAIN][integration.MODULE_MANAGERS_KEY]
    assert "entry_2" in hass.data[DOMAIN][integration.MODULE_MANAGERS_KEY]

    await integration_environment["unload_entry"](second_entry)


async def test_unloading_last_entry_removes_runtime_and_modules(
    hass,
    integration_environment,
) -> None:
    """Release all resources after the last config entry is unloaded."""

    entry = integration_environment["create_entry"]("entry_1")

    await integration.async_setup_entry(hass, entry)

    runtime = hass.data[DOMAIN][integration.RUNTIME_KEY]
    data_manager = runtime.data_manager

    battery_module = integration_environment["battery_modules"]["entry_1"]
    coordinator = integration_environment["coordinators"]["entry_1"]

    unload_success = await integration_environment["unload_entry"](
        entry
    )

    assert unload_success is True
    assert integration.RUNTIME_KEY not in hass.data[DOMAIN]
    assert integration.MODULE_MANAGERS_KEY not in hass.data[DOMAIN]
    assert entry.entry_id not in hass.data[DOMAIN]

    assert runtime.active_entry_ids == frozenset()
    assert runtime.data_manager is None

    assert battery_module.unload_calls == 1
    assert coordinator.unloaded

    with pytest.raises(
        RuntimeError,
        match="has not been set up",
    ):
        data_manager.inventory


async def test_failed_platform_unload_keeps_all_resources(
    hass,
    integration_environment,
) -> None:
    """Keep all resources when platform unloading fails."""

    entry = integration_environment["create_entry"]("entry_1")

    await integration.async_setup_entry(hass, entry)

    runtime = hass.data[DOMAIN][integration.RUNTIME_KEY]
    module_manager = hass.data[DOMAIN][integration.MODULE_MANAGERS_KEY]["entry_1"]

    battery_module = integration_environment["battery_modules"]["entry_1"]
    coordinator = integration_environment["coordinators"]["entry_1"]

    integration_environment["platform_unload"].return_value = False

    unload_success = await integration.async_unload_entry(
        hass,
        entry,
    )

    assert unload_success is False
    assert hass.data[DOMAIN][integration.RUNTIME_KEY] is runtime
    assert runtime.active_entry_ids == frozenset({"entry_1"})
    assert runtime.data_manager is not None

    assert module_manager.is_active("battery")
    assert battery_module.unload_calls == 0
    assert not coordinator.unloaded

    assert entry._unload_callbacks

    # A subsequent successful unload must release the resources.
    integration_environment["platform_unload"].return_value = True

    unload_success = await integration_environment["unload_entry"](
        entry
    )

    assert unload_success is True
    assert integration.RUNTIME_KEY not in hass.data[DOMAIN]
    assert integration.MODULE_MANAGERS_KEY not in hass.data[DOMAIN]

    assert battery_module.unload_calls == 1
    assert coordinator.unloaded


async def test_setup_failure_cleans_up_all_initialized_resources(
    hass,
    integration_environment,
) -> None:
    """Release runtime, module and coordinator if platform setup fails."""

    entry = integration_environment["create_entry"]("entry_1")

    hass.config_entries.async_forward_entry_setups.side_effect = (
        RuntimeError("Simulated platform setup failure")
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated platform setup failure",
    ):
        await integration.async_setup_entry(hass, entry)

    runtime = hass.data[DOMAIN][integration.RUNTIME_KEY]
    module_manager = hass.data[DOMAIN][integration.MODULE_MANAGERS_KEY]["entry_1"]

    battery_module = integration_environment["battery_modules"]["entry_1"]
    coordinator = integration_environment["coordinators"]["entry_1"]

    assert runtime.data_manager is not None
    assert module_manager.is_active("battery")
    assert not coordinator.unloaded

    # Home Assistant executes registered cleanup callbacks on setup failure.
    await entry.async_process_on_unload()

    assert integration.RUNTIME_KEY not in hass.data[DOMAIN]
    assert integration.MODULE_MANAGERS_KEY not in hass.data[DOMAIN]
    assert entry.entry_id not in hass.data[DOMAIN]

    assert battery_module.unload_calls == 1
    assert coordinator.unloaded


async def test_cleanup_order_is_coordinator_module_then_runtime(
    hass,
    integration_environment,
    monkeypatch,
) -> None:
    """Unload the coordinator before its module and the shared runtime last."""

    unload_order = []
    runtime_holder = {}

    original_module_unload = ModuleManager.async_unload
    original_coordinator_unload = FakeCoordinator.async_unload
    original_runtime_remove = AreaGuardRuntime.async_remove_entry

    async def tracked_module_unload(module_manager):
        """Record module unload."""
        runtime = runtime_holder["runtime"]

        assert runtime.data_manager is not None
        unload_order.append("module_manager")

        return await original_module_unload(module_manager)

    async def tracked_coordinator_unload(coordinator):
        """Record coordinator unload."""
        runtime = runtime_holder["runtime"]

        assert runtime.data_manager is not None
        unload_order.append("coordinator")

        await original_coordinator_unload(coordinator)

    async def tracked_runtime_remove(runtime, entry_id):
        """Record final shared runtime release."""
        assert runtime.data_manager is not None
        unload_order.append("runtime")

        await original_runtime_remove(runtime, entry_id)

    monkeypatch.setattr(
        ModuleManager,
        "async_unload",
        tracked_module_unload,
    )
    monkeypatch.setattr(
        FakeCoordinator,
        "async_unload",
        tracked_coordinator_unload,
    )
    monkeypatch.setattr(
        AreaGuardRuntime,
        "async_remove_entry",
        tracked_runtime_remove,
    )

    entry = integration_environment["create_entry"]("entry_1")

    await integration.async_setup_entry(hass, entry)

    runtime_holder["runtime"] = hass.data[DOMAIN][integration.RUNTIME_KEY]

    await integration_environment["unload_entry"](entry)

    assert unload_order == [
        "coordinator",
        "module_manager",
        "runtime",
    ]

    assert runtime_holder["runtime"].data_manager is None
    assert integration.RUNTIME_KEY not in hass.data[DOMAIN]
