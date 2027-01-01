"""Tests for area-specific battery monitoring configuration."""

from types import MappingProxyType, SimpleNamespace

from custom_components.area_guard.const import (
    CONF_AREA_ID,
    CONF_BATTERY_WARNING,
)
from custom_components.area_guard.data.context import AreaGuardAreaContext
from custom_components.area_guard.modules.battery import BatteryMonitoringModule


def test_battery_module_uses_area_context_settings():
    """Area settings must take precedence over main entry settings."""

    entry = SimpleNamespace(
        entry_id="main_config_entry",
        options={
            CONF_BATTERY_WARNING: 25,
        },
        data={},
    )

    area_data = MappingProxyType({
        CONF_AREA_ID: "living_room",
        CONF_BATTERY_WARNING: 15,
    })

    context = AreaGuardAreaContext(
        entry_id="legacy_area_instance",
        subentry_id="area_subentry_1",
        title="Wohnzimmer",
        data=area_data,
        options=MappingProxyType({}),
    )

    module = BatteryMonitoringModule(
        hass=SimpleNamespace(),
        entry=entry,
        data_manager=object(),
        context=context,
    )

    assert module.settings is area_data
    assert module.settings[CONF_BATTERY_WARNING] == 15
    assert module.scope_id == "area_subentry_1"


def test_battery_module_keeps_legacy_scope_identifier():
    """The old setup remains compatible during the transition."""

    entry = SimpleNamespace(
        entry_id="legacy_entry_123",
    )

    module = BatteryMonitoringModule(
        hass=SimpleNamespace(),
        entry=entry,
        data_manager=object(),
    )

    assert module.context is None
    assert module.scope_id == "legacy_entry_123"