
"""Tests for the AreaGuard integration runtime lifecycle."""

import inspect
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from homeassistant.config_entries import ConfigEntryState

import custom_components.area_guard as integration
import custom_components.area_guard.data.data_manager as data_manager_module
from custom_components.area_guard.const import (
    CONF_AREA_ID,
    CONF_IS_CENTRAL,
    CONF_LEGACY_INSTANCE_ID,
    DOMAIN,
    SUBENTRY_TYPE_AREA,
)
from custom_components.area_guard.data.runtime import AreaGuardRuntime
from custom_components.area_guard.modules.manager import ModuleManager


class FakeSubentry:
    """Minimal area subentry for integration lifecycle tests."""

    def __init__(
        self,
        subentry_id: str,
        *,
        is_central: bool = True,
    ) -> None:
        """Initialize the fake subentry."""

        self.subentry_id = subentry_id
        self.subentry_type = SUBENTRY_TYPE_AREA
        self.title = f"AreaGuard {subentry_id}"

        self.data = {
            CONF_IS_CENTRAL: is_central,
            CONF_LEGACY_INSTANCE_ID: f"legacy_{subentry_id}",
        }

        if not is_central:
            self.data[CONF_AREA_ID] = f"area_{subentry_id}"


class FakeConfigEntry:
    """Minimal main config entry for integration lifecycle tests."""

    def __init__(
        self,
        entry_id: str,
        subentries: tuple[FakeSubentry, ...] | None = None,
    ) -> None:
        """Initialize the fake config entry."""

        self.entry_id = entry_id
        self.unique_id = integration.MAIN_CONFIG_UNIQUE_ID
        self.title = f"AreaGuard {entry_id}"
        self.data = {}
        self.options = {}
        self.state = ConfigEntryState.LOADED
        self.runtime_data = None

        if subentries is None:
            subentries = (
                FakeSubentry("area_1"),
            )

        self.subentries = {
            subentry.subentry_id: subentry
            for subentry in subentries
        }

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
        context=None,
    ) -> None:
        """Initialize the fake battery module."""

        self.hass = hass
        self.entry = entry
        self.data_manager = data_manager
        self.context = context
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

    def __init__(
        self,
        battery_module,
        coordinator_id: str,
    ) -> None:
        """Initialize the fake coordinator."""

        self.battery_module = battery_module
        self.coordinator_id = coordinator_id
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
    notification_contexts = []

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

    def create_battery_module(
        hass,
        entry,
        data_manager,
        context=None,
    ):
        """Create and record a fake battery monitoring module."""

        module = FakeBatteryModule(
            hass,
            entry,
            data_manager,
            context=context,
        )

        battery_modules[context.subentry_id] = module

        return module

    async def setup_coordinator_adapter(
        hass,
        entry,
        battery_module,
        coordinator_id=None,
    ):
        """Create a fake coordinator adapter for an active module."""

        coordinator = FakeCoordinator(
            battery_module,
            coordinator_id or entry.entry_id,
        )

        coordinators[coordinator.coordinator_id] = coordinator

        return coordinator

    async def setup_notifications(
        hass,
        entry,
        coordinator,
        context=None,
    ):
        """Record the notification context and return an unsubscribe callback."""

        notification_contexts.append(context)

        return lambda: None

    async def async_noop(*args, **kwargs):
        """Replace unrelated integration setup operations."""

        return None

    # Mock the panel registration. Runtime lifecycle tests must not
    # register an actual Home Assistant frontend panel.
    panel_cleanup = Mock()
    panel_setup = AsyncMock(
        return_value=panel_cleanup,
    )

    monkeypatch.setattr(
        integration,
        "async_setup_panel",
        panel_setup,
    )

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

    def create_entry(
        entry_id: str,
        area_count: int = 1,
    ) -> FakeConfigEntry:
        """Create and register a main config entry."""

        subentries = tuple(
            FakeSubentry(
                f"area_{index}",
                is_central=(index == 1),
            )
            for index in range(1, area_count + 1)
        )

        entry = FakeConfigEntry(
            entry_id,
            subentries=subentries,
        )

        entries.append(entry)

        return entry

    async def unload_entry(entry: FakeConfigEntry) -> bool:
        """Unload a main entry and process callbacks on success."""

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
        "notification_contexts": notification_contexts,
        "platform_unload": platform_unload,
        "panel_setup": panel_setup,
        "panel_cleanup": panel_cleanup,
        "unload_entry": unload_entry,
    }


async def test_setup_creates_runtime_and_battery_module_for_subentry(
    hass,
    integration_environment,
) -> None:
    """Set up the shared runtime and resources for one area subentry."""

    entry = integration_environment["create_entry"]("main_entry")

    await integration.async_setup_entry(hass, entry)

    # The panel is registered during integration setup, not entry setup.
    integration_environment["panel_setup"].assert_not_awaited()

    runtime = entry.runtime_data
    battery_module = integration_environment["battery_modules"]["area_1"]
    coordinator = integration_environment["coordinators"]["area_1"]

    assert isinstance(runtime, AreaGuardRuntime)
    assert runtime.active_entry_ids == frozenset({"area_1"})
    assert runtime.data_manager is not None

    assert isinstance(runtime.module_managers["area_1"], ModuleManager)

    module_manager = runtime.module_managers["area_1"]

    assert module_manager.is_active("battery")
    assert module_manager.get_active_module("battery") is battery_module

    assert battery_module.setup_calls == 1
    assert battery_module.data_manager is runtime.data_manager
    assert battery_module.context.subentry_id == "area_1"

    assert runtime.coordinators["area_1"] is coordinator
    assert coordinator.battery_module is battery_module
    assert coordinator.coordinator_id == "area_1"

    assert len(integration_environment["notification_contexts"]) == 1

    assert (
        integration_environment["notification_contexts"][0].entry_id
        == "legacy_area_1"
    )

    await integration_environment["unload_entry"](entry)

    assert entry.runtime_data is None
    assert runtime.active_entry_ids == frozenset()
    assert runtime.data_manager is None

    assert runtime.module_managers == {}
    assert runtime.coordinators == {}
    assert battery_module.unload_calls == 1
    assert coordinator.unloaded

    # Normal entry unload must not remove the integration-level panel.
    integration_environment["panel_cleanup"].assert_not_called()


async def test_multiple_subentries_share_runtime_but_not_modules(
    hass,
    integration_environment,
) -> None:
    """Share one DataManager while keeping modules and coordinators separate."""

    entry = integration_environment["create_entry"](
        "main_entry",
        area_count=2,
    )

    await integration.async_setup_entry(hass, entry)

    runtime = entry.runtime_data

    first_module = integration_environment["battery_modules"]["area_1"]
    second_module = integration_environment["battery_modules"]["area_2"]

    first_coordinator = integration_environment["coordinators"]["area_1"]
    second_coordinator = integration_environment["coordinators"]["area_2"]

    assert runtime.active_entry_ids == frozenset({
        "area_1",
        "area_2",
    })

    assert runtime.data_manager is not None

    assert runtime.module_managers["area_1"] is not runtime.module_managers["area_2"]
    assert first_module is not second_module

    assert first_module.data_manager is runtime.data_manager
    assert second_module.data_manager is runtime.data_manager

    assert first_module.context.subentry_id == "area_1"
    assert second_module.context.subentry_id == "area_2"

    assert first_coordinator is not second_coordinator
    assert first_coordinator.battery_module is first_module
    assert second_coordinator.battery_module is second_module

    assert set(runtime.coordinators) == {
        "area_1",
        "area_2",
    }

    assert len(integration_environment["notification_contexts"]) == 2

    await integration_environment["unload_entry"](entry)

    assert entry.runtime_data is None
    assert runtime.data_manager is None

    assert first_module.unload_calls == 1
    assert second_module.unload_calls == 1

    assert first_coordinator.unloaded
    assert second_coordinator.unloaded


async def test_unloading_main_entry_releases_all_area_resources(
    hass,
    integration_environment,
) -> None:
    """Unload all area resources when the main config entry is unloaded."""

    entry = integration_environment["create_entry"](
        "main_entry",
        area_count=2,
    )

    await integration.async_setup_entry(hass, entry)

    runtime = entry.runtime_data
    data_manager = runtime.data_manager

    modules = integration_environment["battery_modules"]
    coordinators = integration_environment["coordinators"]

    assert await integration_environment["unload_entry"](entry)

    assert entry.runtime_data is None
    assert runtime.active_entry_ids == frozenset()
    assert runtime.data_manager is None

    assert data_manager is not None

    for module in modules.values():
        assert module.unload_calls == 1

    for coordinator in coordinators.values():
        assert coordinator.unloaded

    assert runtime.module_managers == {}
    assert runtime.coordinators == {}


async def test_failed_platform_unload_keeps_all_resources(
    hass,
    integration_environment,
) -> None:
    """Keep all resources when platform unloading fails."""

    entry = integration_environment["create_entry"]("main_entry")

    await integration.async_setup_entry(hass, entry)

    runtime = entry.runtime_data
    module_manager = runtime.module_managers["area_1"]

    battery_module = integration_environment["battery_modules"]["area_1"]
    coordinator = integration_environment["coordinators"]["area_1"]

    integration_environment["platform_unload"].return_value = False

    unload_success = await integration.async_unload_entry(
        hass,
        entry,
    )

    assert unload_success is False
    assert entry.runtime_data is runtime
    assert runtime.active_entry_ids == frozenset({"area_1"})
    assert runtime.data_manager is not None

    assert runtime.module_managers["area_1"] is module_manager
    assert module_manager.is_active("battery")

    assert battery_module.unload_calls == 0
    assert not coordinator.unloaded

    assert entry._unload_callbacks

    # A subsequent successful unload must release the resources.
    integration_environment["platform_unload"].return_value = True

    unload_success = await integration_environment["unload_entry"](entry)

    assert unload_success is True
    assert entry.runtime_data is None
    assert runtime.data_manager is None

    assert battery_module.unload_calls == 1
    assert coordinator.unloaded


async def test_setup_failure_cleans_up_all_initialized_resources(
    hass,
    integration_environment,
) -> None:
    """Release all resources if sensor platform setup fails."""

    entry = integration_environment["create_entry"]("main_entry")

    hass.config_entries.async_forward_entry_setups.side_effect = (
        RuntimeError("Simulated platform setup failure")
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated platform setup failure",
    ):
        await integration.async_setup_entry(hass, entry)

    runtime = entry.runtime_data

    battery_module = integration_environment["battery_modules"]["area_1"]
    coordinator = integration_environment["coordinators"]["area_1"]

    assert runtime is not None
    assert runtime.data_manager is not None
    assert runtime.module_managers["area_1"].is_active("battery")
    assert not coordinator.unloaded

    # Home Assistant executes registered cleanup callbacks on setup failure.
    await entry.async_process_on_unload()

    assert entry.runtime_data is None
    assert runtime.active_entry_ids == frozenset()
    assert runtime.data_manager is None

    assert runtime.module_managers == {}
    assert runtime.coordinators == {}

    assert battery_module.unload_calls == 1
    assert coordinator.unloaded

    # Panel registration happens during integration setup, independently
    # of this ConfigEntry setup failure.
    integration_environment["panel_setup"].assert_not_awaited()

    integration_environment["panel_cleanup"].assert_not_called()


async def test_cleanup_order_is_coordinator_module_then_runtime(
    hass,
    integration_environment,
    monkeypatch,
) -> None:
    """Unload the coordinator before its module and shared runtime last."""

    unload_order = []
    runtime_holder = {}

    original_module_unload = ModuleManager.async_unload
    original_coordinator_unload = FakeCoordinator.async_unload
    original_runtime_remove = AreaGuardRuntime.async_remove_entry

    async def tracked_module_unload(module_manager):
        """Record module manager unload."""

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

    entry = integration_environment["create_entry"]("main_entry")

    await integration.async_setup_entry(hass, entry)

    runtime_holder["runtime"] = entry.runtime_data

    await integration_environment["unload_entry"](entry)

    assert unload_order == [
        "coordinator",
        "module_manager",
        "runtime",
    ]

    assert runtime_holder["runtime"].data_manager is None
    assert entry.runtime_data is None
