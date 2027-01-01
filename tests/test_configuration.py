"""Tests for global and area-specific AreaGuard configuration."""

from types import SimpleNamespace

import pytest

from custom_components.area_guard.const import (
    CONF_AREA_ID,
    CONF_AREA_NOTIFICATIONS,
    CONF_AREA_OVERRIDES,
    CONF_BATTERY_CRITICAL,
    CONF_BATTERY_WARNING,
    CONF_ENABLED_MODULES,
    CONF_HEALTH_SCORE_ENABLED,
    CONF_IS_CENTRAL,
    CONF_MODULE_OVERRIDES,
    CONF_NOTIFICATION_MODE,
    CONF_NOTIFICATION_SERVICE,
    CONF_NOTIFICATIONS_ENABLED,
    DEFAULT_BATTERY_CRITICAL,
    DEFAULT_BATTERY_WARNING,
    DEFAULT_ENABLED_MODULES,
    DEFAULT_HEALTH_SCORE_ENABLED,
    NOTIFICATION_MODE_GLOBAL,
    NOTIFICATION_MODE_PER_AREA,
)

from custom_components.area_guard.data.configuration import (
    get_area_settings,
    get_global_settings,
)


def make_entry(options=None):
    """Create a minimal main config entry."""

    return SimpleNamespace(
        data={},
        options=options or {},
    )


def make_subentry(data=None):
    """Create a minimal monitoring subentry."""

    return SimpleNamespace(
        data=data or {},
    )


def test_global_settings_use_defaults() -> None:
    """Use the default values when no global options exist."""

    settings = get_global_settings(make_entry())

    assert settings[CONF_BATTERY_WARNING] == DEFAULT_BATTERY_WARNING
    assert settings[CONF_BATTERY_CRITICAL] == DEFAULT_BATTERY_CRITICAL
    assert settings[CONF_ENABLED_MODULES] == DEFAULT_ENABLED_MODULES
    assert (
        settings[CONF_HEALTH_SCORE_ENABLED]
        == DEFAULT_HEALTH_SCORE_ENABLED
    )
    assert (
        settings[CONF_NOTIFICATION_MODE]
        == NOTIFICATION_MODE_GLOBAL
    )


def test_area_uses_global_settings_by_default() -> None:
    """Areas inherit global settings without local overrides."""

    entry = make_entry({
        CONF_BATTERY_WARNING: 30,
        CONF_BATTERY_CRITICAL: 15,
    })

    settings = get_area_settings(
        entry,
        make_subentry({
            CONF_AREA_ID: "living_room",
            CONF_IS_CENTRAL: False,
        }),
    )

    assert settings[CONF_BATTERY_WARNING] == 30
    assert settings[CONF_BATTERY_CRITICAL] == 15
    assert settings[CONF_AREA_ID] == "living_room"
    assert settings[CONF_IS_CENTRAL] is False


def test_area_overrides_do_not_change_global_settings() -> None:
    """A local threshold affects only the selected area."""

    entry = make_entry({
        CONF_BATTERY_WARNING: 25,
        CONF_BATTERY_CRITICAL: 10,
    })

    living_room = make_subentry({
        CONF_AREA_OVERRIDES: {
            CONF_BATTERY_WARNING: 35,
            CONF_BATTERY_CRITICAL: 20,
        },
    })

    bedroom = make_subentry()

    living_settings = get_area_settings(entry, living_room)
    bedroom_settings = get_area_settings(entry, bedroom)
    global_settings = get_global_settings(entry)

    assert living_settings[CONF_BATTERY_WARNING] == 35
    assert living_settings[CONF_BATTERY_CRITICAL] == 20

    assert bedroom_settings[CONF_BATTERY_WARNING] == 25
    assert bedroom_settings[CONF_BATTERY_CRITICAL] == 10

    assert global_settings[CONF_BATTERY_WARNING] == 25
    assert global_settings[CONF_BATTERY_CRITICAL] == 10


def test_area_can_disable_globally_enabled_module() -> None:
    """An area can disable a module that is enabled globally."""

    entry = make_entry({
        CONF_ENABLED_MODULES: ["battery", "connectivity"],
    })

    settings = get_area_settings(
        entry,
        make_subentry({
            CONF_MODULE_OVERRIDES: {
                "battery": False,
            },
        }),
    )

    assert settings[CONF_ENABLED_MODULES] == frozenset({
        "connectivity",
    })


def test_area_cannot_enable_globally_disabled_module() -> None:
    """A local setting cannot override a global module deactivation."""

    entry = make_entry({
        CONF_ENABLED_MODULES: [],
    })

    settings = get_area_settings(
        entry,
        make_subentry({
            CONF_MODULE_OVERRIDES: {
                "battery": True,
                "connectivity": True,
            },
        }),
    )

    assert settings[CONF_ENABLED_MODULES] == frozenset()


def test_health_score_can_be_disabled_for_one_area() -> None:
    """An area can disable an otherwise globally enabled Health Score."""

    entry = make_entry({
        CONF_HEALTH_SCORE_ENABLED: True,
    })

    settings = get_area_settings(
        entry,
        make_subentry({
            CONF_AREA_OVERRIDES: {
                CONF_HEALTH_SCORE_ENABLED: False,
            },
        }),
    )

    assert settings[CONF_HEALTH_SCORE_ENABLED] is False


def test_area_cannot_enable_globally_disabled_health_score() -> None:
    """A local setting cannot override a global Health Score deactivation."""

    entry = make_entry({
        CONF_HEALTH_SCORE_ENABLED: False,
    })

    settings = get_area_settings(
        entry,
        make_subentry({
            CONF_AREA_OVERRIDES: {
                CONF_HEALTH_SCORE_ENABLED: True,
            },
        }),
    )

    assert settings[CONF_HEALTH_SCORE_ENABLED] is False


def test_global_notification_settings_are_shared() -> None:
    """Use global notifications even when an area has a local profile."""

    entry = make_entry({
        CONF_NOTIFICATION_MODE: NOTIFICATION_MODE_GLOBAL,
        CONF_NOTIFICATIONS_ENABLED: True,
        CONF_NOTIFICATION_SERVICE: "notify.mobile_app",
    })

    settings = get_area_settings(
        entry,
        make_subentry({
            CONF_AREA_NOTIFICATIONS: {
                CONF_NOTIFICATIONS_ENABLED: False,
                CONF_NOTIFICATION_SERVICE: "notify.other",
            },
        }),
    )

    assert settings[CONF_NOTIFICATIONS_ENABLED] is True
    assert settings[CONF_NOTIFICATION_SERVICE] == "notify.mobile_app"


def test_area_uses_its_own_notification_settings() -> None:
    """Use the area's profile when individual notification mode is active."""

    entry = make_entry({
        CONF_NOTIFICATION_MODE: NOTIFICATION_MODE_PER_AREA,
        CONF_NOTIFICATIONS_ENABLED: True,
        CONF_NOTIFICATION_SERVICE: "notify.global",
    })

    settings = get_area_settings(
        entry,
        make_subentry({
            CONF_AREA_NOTIFICATIONS: {
                CONF_NOTIFICATIONS_ENABLED: True,
                CONF_NOTIFICATION_SERVICE: "notify.living_room",
            },
        }),
    )

    assert settings[CONF_NOTIFICATIONS_ENABLED] is True
    assert (
        settings[CONF_NOTIFICATION_SERVICE]
        == "notify.living_room"
    )


def test_area_notifications_default_to_disabled_without_profile() -> None:
    """Do not silently apply the global notification profile in individual mode."""

    entry = make_entry({
        CONF_NOTIFICATION_MODE: NOTIFICATION_MODE_PER_AREA,
        CONF_NOTIFICATIONS_ENABLED: True,
        CONF_NOTIFICATION_SERVICE: "notify.global",
    })

    settings = get_area_settings(
        entry,
        make_subentry(),
    )

    assert settings[CONF_NOTIFICATIONS_ENABLED] is False
    assert settings[CONF_NOTIFICATION_SERVICE] is None


def test_invalid_notification_mode_is_rejected() -> None:
    """Reject unsupported notification modes."""

    entry = make_entry({
        CONF_NOTIFICATION_MODE: "unknown",
    })

    with pytest.raises(
        ValueError,
        match="Unsupported notification mode",
    ):
        get_global_settings(entry)


def test_invalid_area_module_override_is_rejected() -> None:
    """Reject non-boolean module override values."""

    entry = make_entry()

    with pytest.raises(
        ValueError,
        match="must contain boolean values",
    ):
        get_area_settings(
            entry,
            make_subentry({
                CONF_MODULE_OVERRIDES: {
                    "battery": "false",
                },
            }),
        )