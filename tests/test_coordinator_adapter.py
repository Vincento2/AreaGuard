
"""Tests for the AreaGuard coordinator adapter."""

from typing import Any

from custom_components.area_guard.coordinator_adapter import (
    AreaGuardCoordinatorAdapter,
)


INITIAL_DATA: dict[str, Any] = {
    "battery_entities": {"sensor.test_battery"},
    "battery_count": 1,
    "warning_entities": set(),
    "warning_count": 0,
    "critical_entities": set(),
    "critical_count": 0,
    "offline_battery_entities": set(),
    "offline_battery_count": 0,
    "offline_devices": set(),
    "offline_device_count": 0,
    "battery_details": [],
    "monitored_device_ids": set(),
    "device_recovery_ready": {},
}

UPDATED_DATA: dict[str, Any] = {
    **INITIAL_DATA,
    "warning_entities": {"sensor.test_battery"},
    "warning_count": 1,
    "battery_details": [
        {
            "name": "Test Battery",
            "entity_name": "Test Battery",
            "entity_id": "sensor.test_battery",
            "device_id": None,
            "area_id": None,
            "area_name": None,
            "battery_level": 20,
            "unit": "%",
            "status": "warning",
        }
    ],
}


class FakeBatteryModule:
    """Minimal battery module for coordinator adapter tests."""

    def __init__(self) -> None:
        """Initialize the fake battery module."""
        self.data = INITIAL_DATA
        self._listeners = {}

    def add_listener(self, listener):
        """Register a data listener."""
        listener_id = object()
        self._listeners[listener_id] = listener

        def unsubscribe():
            """Remove the listener."""
            self._listeners.pop(listener_id, None)

        return unsubscribe

    def publish(self, data: dict[str, Any]) -> None:
        """Publish updated battery data."""
        self.data = data

        for listener in tuple(self._listeners.values()):
            listener(data)

    @property
    def listener_count(self) -> int:
        """Return the number of registered listeners."""
        return len(self._listeners)


async def test_coordinator_adapter_provides_initial_module_data(
    hass,
    area_guard_entry,
) -> None:
    """Expose the initial battery module data."""

    battery_module = FakeBatteryModule()

    coordinator = AreaGuardCoordinatorAdapter(
        hass,
        area_guard_entry,
        battery_module,
    )

    await coordinator.async_setup()

    assert coordinator.data == INITIAL_DATA
    assert coordinator.last_update_success
    assert battery_module.listener_count == 1

    await coordinator.async_unload()

    assert battery_module.listener_count == 0


async def test_coordinator_adapter_forwards_module_updates(
    hass,
    area_guard_entry,
) -> None:
    """Forward battery module changes to coordinator listeners."""

    battery_module = FakeBatteryModule()

    coordinator = AreaGuardCoordinatorAdapter(
        hass,
        area_guard_entry,
        battery_module,
    )

    await coordinator.async_setup()

    received_updates = []

    coordinator.async_add_listener(
        lambda: received_updates.append(coordinator.data)
    )

    battery_module.publish(UPDATED_DATA)

    assert coordinator.data == UPDATED_DATA
    assert received_updates == [UPDATED_DATA]

    await coordinator.async_unload()


async def test_coordinator_adapter_unload_stops_forwarding(
    hass,
    area_guard_entry,
) -> None:
    """Stop forwarding updates after the adapter is unloaded."""

    battery_module = FakeBatteryModule()

    coordinator = AreaGuardCoordinatorAdapter(
        hass,
        area_guard_entry,
        battery_module,
    )

    await coordinator.async_setup()

    received_updates = []

    coordinator.async_add_listener(
        lambda: received_updates.append(coordinator.data)
    )

    await coordinator.async_unload()

    battery_module.publish(UPDATED_DATA)

    assert battery_module.listener_count == 0
    assert received_updates == []
    assert coordinator.data == INITIAL_DATA


async def test_coordinator_adapter_unload_is_idempotent(
    hass,
    area_guard_entry,
) -> None:
    """Allow repeated adapter unload calls."""

    battery_module = FakeBatteryModule()

    coordinator = AreaGuardCoordinatorAdapter(
        hass,
        area_guard_entry,
        battery_module,
    )

    await coordinator.async_setup()

    await coordinator.async_unload()
    await coordinator.async_unload()

    assert battery_module.listener_count == 0
