
"""Tests for AreaGuard configuration helpers."""

from types import SimpleNamespace

import pytest

from custom_components.area_guard.const import (
    CONF_ENABLED_MODULES,
    MODULE_BATTERY,
)
from custom_components.area_guard.helpers import (
    get_enabled_modules,
    get_entry_settings,
)


def create_entry(
    data: dict | None = None,
    options: dict | None = None,
):
    """Create a minimal config entry for helper tests."""

    return SimpleNamespace(
        data=data or {},
        options=options or {},
    )


def test_legacy_entry_enables_battery_by_default() -> None:
    """Keep Battery Monitoring enabled for existing installations."""

    entry = create_entry(
        data={
            "battery_warning": 25,
            "battery_critical": 10,
        }
    )

    assert get_enabled_modules(entry) == frozenset({
        MODULE_BATTERY,
    })


def test_explicit_empty_module_selection_disables_all_modules() -> None:
    """Respect an explicitly empty module selection."""

    entry = create_entry(
        data={
            CONF_ENABLED_MODULES: [MODULE_BATTERY],
        },
        options={
            CONF_ENABLED_MODULES: [],
        },
    )

    assert get_enabled_modules(entry) == frozenset()


def test_options_override_module_selection_from_data() -> None:
    """Prefer module settings stored in config entry options."""

    entry = create_entry(
        data={
            CONF_ENABLED_MODULES: [],
        },
        options={
            CONF_ENABLED_MODULES: [MODULE_BATTERY],
        },
    )

    assert get_enabled_modules(entry) == frozenset({
        MODULE_BATTERY,
    })


def test_invalid_module_selection_is_rejected() -> None:
    """Reject malformed module configuration."""

    entry = create_entry(
        data={
            CONF_ENABLED_MODULES: "battery",
        }
    )

    with pytest.raises(
        ValueError,
        match="collection of module IDs",
    ):
        get_enabled_modules(entry)


def test_entry_settings_merge_data_and_options() -> None:
    """Merge config entry data and options with options taking priority."""

    entry = create_entry(
        data={
            "battery_warning": 25,
            "notifications_enabled": False,
        },
        options={
            "battery_warning": 20,
        },
    )

    settings = get_entry_settings(entry)

    assert settings == {
        "battery_warning": 20,
        "notifications_enabled": False,
    }
