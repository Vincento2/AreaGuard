"""Regression tests for AreaGuard's sensor platform."""

import pytest

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import entity_registry as er

from pytest_homeassistant.common import MockConfigEntry

from custom_components.area_guard.const import (
    CONF_AREA_ID,
    CONF_BATTERY_CRITICAL,
    CONF_BATTERY_WARNING,
    CONF_IS_CENTRAL,
    CONF_MONITOR_AVAILABILITY,
    CONF_NAME,
    CONF_NOTIFICATIONS_ENABLED,
    DEFAULT_BATTERY_CRITICAL,
    DEFAULT_BATTERY_WARNING,
    DOMAIN,
)

from .helpers import add_sensor_entity, get_area_guard_sensor_states


@pytest.mark.parametrize(
    ("battery_level", "expected_warnings", "expected_critical"),
    [
        pytest.param(50, "0", "0", id="normal"),
        pytest.param(20, "1", "0", id="warning"),
        pytest.param(10, "0", "1", id="critical-at-threshold"),
    ],
)
async def test_central_entry_reports_battery_thresholds(
    hass: HomeAssistant,
    area_guard_entry: MockConfigEntry,
    battery_level: int,
    expected_warnings: str,
    expected_critical: str,
) -> None:
    """Report battery counts according to the configured thresholds."""

    add_sensor_entity(
        hass,
        "test_battery",
        battery_level,
        device_class="battery",
        unit="%",
    )

    assert await hass.config_entries.async_setup(area_guard_entry.entry_id)
    await hass.async_block_till_done()

    states = get_area_guard_sensor_states(hass, area_guard_entry.entry_id)

    battery_count = states[f"{area_guard_entry.entry_id}_battery_count"]
    warning_count = states[f"{area_guard_entry.entry_id}_battery_warnings"]
    critical_count = states[f"{area_guard_entry.entry_id}_battery_critical"]

    assert battery_count is not None
    assert warning_count is not None
    assert critical_count is not None

    assert battery_count.state == "1"
    assert warning_count.state == expected_warnings
    assert critical_count.state == expected_critical


async def test_mobile_app_and_non_battery_sensors_are_excluded(
    hass: HomeAssistant,
    area_guard_entry: MockConfigEntry,
) -> None:
    """Exclude phone batteries and non-battery sensors from battery monitoring."""

    add_sensor_entity(
        hass,
        "regular_battery",
        50,
        device_class="battery",
        unit="%",
    )
    add_sensor_entity(
        hass,
        "phone_battery",
        5,
        platform="mobile_app",
        device_class="battery",
        unit="%",
    )
    add_sensor_entity(
        hass,
        "room_temperature",
        18,
        device_class="temperature",
        unit="°C",
    )

    assert await hass.config_entries.async_setup(area_guard_entry.entry_id)
    await hass.async_block_till_done()

    states = get_area_guard_sensor_states(hass, area_guard_entry.entry_id)

    battery_count = states[f"{area_guard_entry.entry_id}_battery_count"]
    critical_count = states[f"{area_guard_entry.entry_id}_battery_critical"]

    assert battery_count is not None
    assert critical_count is not None
    assert battery_count.state == "1"
    assert critical_count.state == "0"


async def test_area_entry_only_monitors_batteries_in_its_area(
    hass: HomeAssistant,
) -> None:
    """Only include battery entities assigned to the configured area."""

    area_registry = ar.async_get(hass)
    living_room = area_registry.async_create("Living Room")
    bedroom = area_registry.async_create("Bedroom")

    add_sensor_entity(
        hass,
        "living_room_battery",
        20,
        area_id=living_room.id,
        device_class="battery",
        unit="%",
    )
    add_sensor_entity(
        hass,
        "bedroom_battery",
        5,
        area_id=bedroom.id,
        device_class="battery",
        unit="%",
    )

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="AreaGuard Living Room",
        data={
            CONF_NAME: "AreaGuard Living Room",
            CONF_IS_CENTRAL: False,
            CONF_AREA_ID: living_room.id,
            CONF_BATTERY_WARNING: DEFAULT_BATTERY_WARNING,
            CONF_BATTERY_CRITICAL: DEFAULT_BATTERY_CRITICAL,
            CONF_MONITOR_AVAILABILITY: False,
            CONF_NOTIFICATIONS_ENABLED: False,
        },
    )
    entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    states = get_area_guard_sensor_states(hass, entry.entry_id)

    battery_count = states[f"{entry.entry_id}_battery_count"]
    warning_count = states[f"{entry.entry_id}_battery_warnings"]
    critical_count = states[f"{entry.entry_id}_battery_critical"]

    assert battery_count is not None
    assert warning_count is not None
    assert critical_count is not None

    assert battery_count.state == "1"
    assert warning_count.state == "1"
    assert critical_count.state == "0"


async def test_unload_marks_area_guard_sensor_states_unavailable(
    hass: HomeAssistant,
    area_guard_entry: MockConfigEntry,
) -> None:
    """Keep registered AreaGuard entities but mark them unavailable on unload."""

    add_sensor_entity(
        hass,
        "test_battery",
        50,
        device_class="battery",
        unit="%",
    )

    assert await hass.config_entries.async_setup(area_guard_entry.entry_id)
    await hass.async_block_till_done()

    entity_registry = er.async_get(hass)
    area_guard_entities = er.async_entries_for_config_entry(
        entity_registry,
        area_guard_entry.entry_id,
    )
    assert area_guard_entities
    assert any(hass.states.get(entity.entity_id) is not None for entity in area_guard_entities)

    assert await hass.config_entries.async_unload(area_guard_entry.entry_id)
    await hass.async_block_till_done()

    assert all(
        entity_registry.async_get(entity.entity_id) is not None
        for entity in area_guard_entities
    )
    assert all(
        (state := hass.states.get(entity.entity_id)) is not None
        and state.state == STATE_UNAVAILABLE
        for entity in area_guard_entities
    )
