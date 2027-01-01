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
    CONF_ENABLED_MODULES,
    CONF_HEALTH_SCORE_ENABLED,
    CONF_IS_CENTRAL,
    CONF_MONITOR_AVAILABILITY,
    CONF_NAME,
    CONF_NOTIFICATIONS_ENABLED,
    DEFAULT_BATTERY_CRITICAL,
    DEFAULT_BATTERY_WARNING,
    DEFAULT_ENABLED_MODULES,
    DEFAULT_HEALTH_SCORE_ENABLED,
    DOMAIN,
    SUBENTRY_TYPE_AREA,
)

from .helpers import (
    add_sensor_entity,
    get_area_guard_sensor_states,
)


def get_sensor_subentry_id(entry: MockConfigEntry) -> str:
    """Return the ID of the entry's only monitoring subentry."""

    assert len(entry.subentries) == 1

    return next(iter(entry.subentries.values())).subentry_id


def create_area_guard_options(
    *,
    monitor_availability: bool = False,
) -> dict:
    """Return global options used by sensor regression tests."""

    return {
        CONF_BATTERY_WARNING: DEFAULT_BATTERY_WARNING,
        CONF_BATTERY_CRITICAL: DEFAULT_BATTERY_CRITICAL,
        CONF_MONITOR_AVAILABILITY: monitor_availability,
        CONF_ENABLED_MODULES: DEFAULT_ENABLED_MODULES,
        CONF_HEALTH_SCORE_ENABLED: DEFAULT_HEALTH_SCORE_ENABLED,
        CONF_NOTIFICATIONS_ENABLED: False,
    }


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

    subentry_id = get_sensor_subentry_id(area_guard_entry)

    assert await hass.config_entries.async_setup(area_guard_entry.entry_id)
    await hass.async_block_till_done()

    states = get_area_guard_sensor_states(
        hass,
        area_guard_entry.entry_id,
        config_subentry_id=subentry_id,
    )

    battery_count = states[f"{subentry_id}_battery_count"]
    warning_count = states[f"{subentry_id}_battery_warnings"]
    critical_count = states[f"{subentry_id}_battery_critical"]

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

    subentry_id = get_sensor_subentry_id(area_guard_entry)

    assert await hass.config_entries.async_setup(area_guard_entry.entry_id)
    await hass.async_block_till_done()

    states = get_area_guard_sensor_states(
        hass,
        area_guard_entry.entry_id,
        config_subentry_id=subentry_id,
    )

    battery_count = states[f"{subentry_id}_battery_count"]
    critical_count = states[f"{subentry_id}_battery_critical"]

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
        title="AreaGuard",
        data={
            CONF_NAME: "AreaGuard",
        },
        options=create_area_guard_options(
            monitor_availability=False,
        ),
        subentries_data=[
            {
                "subentry_type": SUBENTRY_TYPE_AREA,
                "title": "AreaGuard Living Room",
                "unique_id": "area_guard_living_room",
                "data": {
                    CONF_NAME: "AreaGuard Living Room",
                    CONF_IS_CENTRAL: False,
                    CONF_AREA_ID: living_room.id,
                },
            },
        ],
    )

    entry.add_to_hass(hass)

    subentry_id = get_sensor_subentry_id(entry)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    states = get_area_guard_sensor_states(
        hass,
        entry.entry_id,
        config_subentry_id=subentry_id,
    )

    battery_count = states[f"{subentry_id}_battery_count"]
    warning_count = states[f"{subentry_id}_battery_warnings"]
    critical_count = states[f"{subentry_id}_battery_critical"]

    assert battery_count is not None
    assert warning_count is not None
    assert critical_count is not None

    assert battery_count.state == "1"
    assert warning_count.state == "1"
    assert critical_count.state == "0"

    # Every sensor must belong to the configured Home Assistant subentry.
    entity_registry = er.async_get(hass)

    area_guard_entities = er.async_entries_for_config_entry(
        entity_registry,
        entry.entry_id,
    )

    assert area_guard_entities
    assert all(
        entity.config_subentry_id == subentry_id
        for entity in area_guard_entities
    )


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

    subentry_id = get_sensor_subentry_id(area_guard_entry)

    assert await hass.config_entries.async_setup(area_guard_entry.entry_id)
    await hass.async_block_till_done()

    entity_registry = er.async_get(hass)

    area_guard_entities = er.async_entries_for_config_entry(
        entity_registry,
        area_guard_entry.entry_id,
    )

    assert area_guard_entities

    assert all(
        entity.config_subentry_id == subentry_id
        for entity in area_guard_entities
    )

    assert any(
        hass.states.get(entity.entity_id) is not None
        for entity in area_guard_entities
    )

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