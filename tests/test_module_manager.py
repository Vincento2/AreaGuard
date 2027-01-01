
"""Tests for the AreaGuard module manager."""

from types import SimpleNamespace

import pytest

from custom_components.area_guard.modules.manager import ModuleManager


class FakeModule:
    """Monitoring module used for module manager tests."""

    def __init__(
        self,
        module_id: str,
        *,
        setup_error: bool = False,
        unload_results: list[bool] | None = None,
        setup_order: list[str] | None = None,
    ) -> None:
        """Initialize the fake module."""

        self.module_id = module_id
        self.setup_error = setup_error

        self.unload_results = list(unload_results or [])
        self.setup_order = setup_order

        self.setup_calls = 0
        self.unload_calls = 0

    async def async_setup(self) -> None:
        """Simulate module setup."""

        self.setup_calls += 1

        if self.setup_order is not None:
            self.setup_order.append(self.module_id)

        if self.setup_error:
            raise RuntimeError(
                f"Setup failed for {self.module_id}"
            )

    async def async_unload(self) -> bool:
        """Simulate module unloading."""

        self.unload_calls += 1

        if self.unload_results:
            return self.unload_results.pop(0)

        return True


@pytest.fixture
def module_manager() -> ModuleManager:
    """Create a module manager for tests."""

    return ModuleManager(
        hass=SimpleNamespace(),
        entry=SimpleNamespace(entry_id="test_entry"),
    )


def test_register_rejects_duplicate_module_ids(
    module_manager: ModuleManager,
) -> None:
    """Reject duplicate module registrations."""

    module_manager.register(FakeModule("battery"))

    with pytest.raises(
        ValueError,
        match="already registered",
    ):
        module_manager.register(FakeModule("battery"))


async def test_setup_starts_only_enabled_modules_in_sorted_order(
    module_manager: ModuleManager,
) -> None:
    """Start only enabled modules in deterministic order."""

    setup_order = []

    battery = FakeModule(
        "battery",
        setup_order=setup_order,
    )

    device = FakeModule(
        "device",
        setup_order=setup_order,
    )

    connectivity = FakeModule(
        "connectivity",
        setup_order=setup_order,
    )

    module_manager.register(battery)
    module_manager.register(device)
    module_manager.register(connectivity)

    await module_manager.async_setup({
        "device",
        "battery",
    })

    assert setup_order == ["battery", "device"]

    assert battery.setup_calls == 1
    assert device.setup_calls == 1
    assert connectivity.setup_calls == 0

    assert module_manager.active_module_ids == frozenset({
        "battery",
        "device",
    })

    assert module_manager.get_active_module("battery") is battery
    assert module_manager.get_active_module("device") is device


async def test_unknown_module_ids_are_rejected(
    module_manager: ModuleManager,
) -> None:
    """Reject unknown module IDs before starting any module."""

    battery = FakeModule("battery")
    module_manager.register(battery)

    with pytest.raises(
        ValueError,
        match="Unknown monitoring modules",
    ):
        await module_manager.async_setup({
            "battery",
            "unknown",
        })

    assert battery.setup_calls == 0
    assert module_manager.active_module_ids == frozenset()


async def test_setup_error_does_not_prevent_other_modules(
    module_manager: ModuleManager,
) -> None:
    """Allow other modules to start when one module fails."""

    broken = FakeModule(
        "broken",
        setup_error=True,
    )

    battery = FakeModule("battery")

    module_manager.register(broken)
    module_manager.register(battery)

    await module_manager.async_setup({
        "broken",
        "battery",
    })

    assert broken.setup_calls == 1
    assert broken.unload_calls == 1

    assert battery.setup_calls == 1

    assert module_manager.active_module_ids == frozenset({
        "battery",
    })

    assert module_manager.is_active("battery")
    assert not module_manager.is_active("broken")

    assert module_manager.get_active_module("battery") is battery

    with pytest.raises(
        RuntimeError,
        match="is not active",
    ):
        module_manager.get_active_module("broken")


async def test_failed_unloads_are_retained_for_retry(
    module_manager: ModuleManager,
) -> None:
    """Retain modules whose cleanup failed."""

    battery = FakeModule(
        "battery",
        unload_results=[False, True],
    )

    module_manager.register(battery)

    await module_manager.async_setup({"battery"})

    assert module_manager.is_active("battery")

    first_unload = await module_manager.async_unload()

    assert first_unload is False
    assert battery.unload_calls == 1
    assert module_manager.is_active("battery")

    second_unload = await module_manager.async_unload()

    assert second_unload is True
    assert battery.unload_calls == 2

    assert module_manager.active_module_ids == frozenset()
    assert not module_manager.is_active("battery")


async def test_setup_does_not_start_active_modules_twice(
    module_manager: ModuleManager,
) -> None:
    """Do not initialize an active module a second time."""

    battery = FakeModule("battery")
    module_manager.register(battery)

    await module_manager.async_setup({"battery"})
    await module_manager.async_setup({"battery"})

    assert battery.setup_calls == 1
    assert battery.unload_calls == 0
    assert module_manager.is_active("battery")


async def test_setup_cleanup_failure_is_retried_during_unload(
    module_manager: ModuleManager,
) -> None:
    """Retry cleanup when a module setup fails partially."""

    broken = FakeModule(
        "broken",
        setup_error=True,
        unload_results=[False, True],
    )

    module_manager.register(broken)

    await module_manager.async_setup({"broken"})

    assert broken.setup_calls == 1
    assert broken.unload_calls == 1

    assert module_manager.active_module_ids == frozenset()
    assert not module_manager.is_active("broken")

    # The module must not be set up again while cleanup is pending.
    await module_manager.async_setup({"broken"})

    assert broken.setup_calls == 1

    # A subsequent unload retries the failed cleanup.
    unload_success = await module_manager.async_unload()

    assert unload_success is True
    assert broken.unload_calls == 2


def test_get_module_returns_registered_module(
    module_manager: ModuleManager,
) -> None:
    """Return a registered module independently of its active state."""

    battery = FakeModule("battery")
    module_manager.register(battery)

    assert module_manager.get_module("battery") is battery
    assert not module_manager.is_active("battery")


def test_get_module_rejects_unknown_module(
    module_manager: ModuleManager,
) -> None:
    """Reject attempts to retrieve an unregistered module."""

    with pytest.raises(
        KeyError,
        match="is not registered",
    ):
        module_manager.get_module("unknown")
