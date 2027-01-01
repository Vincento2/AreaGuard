"""End-to-end tests for the AreaGuard battery monitoring pipeline."""

from typing import Any

from homeassistant.helpers import entity_registry as er

import custom_components.area_guard.modules.base as base_module
from custom_components.area_guard.const import (
    CONF_BATTERY_CRITICAL,
    CONF_BATTERY_WARNING,
    CONF_IS_CENTRAL,
)
from custom_components.area_guard.coordinator_adapter import (
    AreaGuardCoordinatorAdapter,
)
from custom_components.area_guard.data.data_manager import (
    AreaGuardDataManager,
)
from custom_components.area_guard.modules.battery import (
    BatteryMonitoringModule,
)


TEST_SETTINGS: dict[str, Any] = {
    CONF_IS_CENTRAL: True,
    CONF_BATTERY_WARNING: 25,
    CONF_BATTERY_CRITICAL: 10,
}


async def test_battery_pipeline_forwards_real_home_assistant_state_changes(
    hass,
    area_guard_entry,
    monkeypatch,
) -> None:
    """Forward real state changes through all battery pipeline components."""

    # Create a real Home Assistant battery entity before initializing
    # the DataManager so it is included in the initial inventory.
    entity_registry = er.async_get(hass)

    entity_registry.async_get_or_create(
        "sensor",
        "battery_pipeline_test",
        "battery",
        config_entry=area_guard_entry,
        original_device_class="battery",
    )

    hass.states.async_set(
        "sensor.battery_pipeline_test_battery",
        "80",
        attributes={
            "device_class": "battery",
            "unit_of_measurement": "%",
        },
    )

    # Use central scope so the test does not depend on room assignment.
    # get_entry_settings is now resolved by the MonitoringModule base class.
    monkeypatch.setattr(
        base_module,
        "get_entry_settings",
        lambda _entry: TEST_SETTINGS,
    )

    data_manager = AreaGuardDataManager(hass)
    await data_manager.async_setup()

    monitoring_module = BatteryMonitoringModule(
        hass,
        area_guard_entry,
        data_manager,
    )

    await monitoring_module.async_setup()

    coordinator = AreaGuardCoordinatorAdapter(
        hass,
        area_guard_entry,
        monitoring_module,
    )

    await coordinator.async_setup()

    try:
        # Verify the initial state provided by the real module.
        assert coordinator.data["battery_count"] == 1
        assert coordinator.data["warning_count"] == 0
        assert coordinator.data["critical_count"] == 0

        received_updates = []

        unsubscribe = coordinator.async_add_listener(
            lambda: received_updates.append(coordinator.data)
        )

        # A low battery value must travel through the shared DataManager,
        # the BatteryMonitoringModule and the coordinator adapter.
        hass.states.async_set(
            "sensor.battery_pipeline_test_battery",
            "20",
        )

        await hass.async_block_till_done()

        assert coordinator.data["warning_count"] == 1
        assert coordinator.data["critical_count"] == 0

        assert coordinator.data["warning_entities"] == {
            "sensor.battery_pipeline_test_battery",
        }

        assert len(received_updates) == 1

        # A critical value must replace the warning state.
        hass.states.async_set(
            "sensor.battery_pipeline_test_battery",
            "8",
        )

        await hass.async_block_till_done()

        assert coordinator.data["warning_count"] == 0
        assert coordinator.data["critical_count"] == 1

        assert coordinator.data["critical_entities"] == {
            "sensor.battery_pipeline_test_battery",
        }

        assert len(received_updates) == 2

        # Recovery to a normal value must also be forwarded.
        hass.states.async_set(
            "sensor.battery_pipeline_test_battery",
            "80",
        )

        await hass.async_block_till_done()

        assert coordinator.data["warning_count"] == 0
        assert coordinator.data["critical_count"] == 0

        assert coordinator.data["battery_details"][0]["status"] == "ok"

        assert len(received_updates) == 3

        unsubscribe()

    finally:
        # Release resources in dependency order.
        await coordinator.async_unload()
        await monitoring_module.async_unload()
        await data_manager.async_unload()