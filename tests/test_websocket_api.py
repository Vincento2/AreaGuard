"""Tests for the AreaGuard panel WebSocket configuration API."""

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
    CONF_MONITOR_AVAILABILITY,
    CONF_NOTIFICATION_MODE,
    CONF_NOTIFICATION_SERVICE,
    CONF_NOTIFICATIONS_ENABLED,
    CONF_NOTIFY_BATTERY_CRITICAL,
    CONF_NOTIFY_BATTERY_WARNING,
    CONF_NOTIFY_OFFLINE,
    CONF_NOTIFY_RECOVERY,
    MODULE_BATTERY,
    NOTIFICATION_MODE_GLOBAL,
    NOTIFICATION_MODE_PER_AREA,
    SUBENTRY_TYPE_AREA,
)
from custom_components.area_guard.websocket_api import (
    _build_area_data,
    _build_global_options,
    _get_notification_services,
    _serialize_configuration,
    _validate_notification_service,
)


def _fake_subentry(data):
    """Create a minimal area subentry."""

    return SimpleNamespace(
        subentry_id="test_subentry",
        subentry_type=SUBENTRY_TYPE_AREA,
        title="Test area",
        data=data,
    )


def _fake_entry(options):
    """Create a minimal main config entry."""

    return SimpleNamespace(
        entry_id="test_entry",
        options=options,
        subentries={},
    )


def _register_notification_service(hass, service_name="test"):
    """Register a notification service for tests."""

    async def async_notify(call):
        """Accept a notification."""

    hass.services.async_register(
        "notify",
        service_name,
        async_notify,
    )


def test_serialize_configuration_returns_global_and_area_settings(
    hass,
    area_guard_entry,
) -> None:
    """Return the global options and all area subentries."""

    result = _serialize_configuration(
        hass,
        area_guard_entry,
    )

    assert result["entry_id"] == area_guard_entry.entry_id

    assert result["global_settings"][CONF_BATTERY_WARNING] == (
        area_guard_entry.options[CONF_BATTERY_WARNING]
    )

    assert result["global_settings"][CONF_BATTERY_CRITICAL] == (
        area_guard_entry.options[CONF_BATTERY_CRITICAL]
    )

    assert result["global_settings"][CONF_ENABLED_MODULES] == [
        MODULE_BATTERY
    ]

    assert result["global_settings"][CONF_NOTIFICATION_MODE] == (
        NOTIFICATION_MODE_GLOBAL
    )

    assert len(result["instances"]) == 1

    instance = result["instances"][0]

    assert instance["subentry_id"] == next(
        iter(area_guard_entry.subentries.values())
    ).subentry_id

    assert instance["is_central"] is True

    assert instance["effective"][CONF_ENABLED_MODULES] == [
        MODULE_BATTERY
    ]

    assert MODULE_BATTERY in {
        module["id"]
        for module in result["available_modules"]
    }

    # Health Score is not exposed as a feature before implementation.
    assert CONF_HEALTH_SCORE_ENABLED not in result["global_settings"]
    assert CONF_HEALTH_SCORE_ENABLED not in instance["effective"]


def test_notification_service_options_are_formatted_correctly(
    hass,
) -> None:
    """Format available and previously configured notification services."""

    _register_notification_service(hass, "test")

    services = _get_notification_services(
        hass,
        {
            "notify.old_service",
        },
    )

    service_values = {
        item["value"]
        for item in services
    }

    assert "notify.test" in service_values
    assert "notify.old_service" in service_values

    assert all(
        item["label"].startswith("notify.")
        for item in services
    )


def test_validate_notification_service_rejects_unknown_service(
    hass,
) -> None:
    """Reject notification services that do not exist."""

    with pytest.raises(ValueError, match="not available"):
        _validate_notification_service(
            hass,
            "notify.missing",
        )


def test_validate_notification_service_accepts_available_service(
    hass,
) -> None:
    """Accept an existing notification service."""

    _register_notification_service(hass)

    assert _validate_notification_service(
        hass,
        "notify.test",
    ) == "notify.test"


def test_global_update_preserves_existing_options(
    hass,
    area_guard_entry,
) -> None:
    """Preserve unrelated options when updating global settings."""

    current_options = dict(area_guard_entry.options)

    current_options["unrelated_existing_option"] = "preserved"

    updated = _build_global_options(
        hass,
        current_options,
        {
            CONF_BATTERY_WARNING: 30,
        },
    )

    assert updated[CONF_BATTERY_WARNING] == 30
    assert updated[CONF_BATTERY_CRITICAL] == 10

    assert updated["unrelated_existing_option"] == "preserved"

    assert (
        updated[CONF_HEALTH_SCORE_ENABLED]
        == current_options[CONF_HEALTH_SCORE_ENABLED]
    )


def test_global_update_rejects_invalid_thresholds(
    hass,
    area_guard_entry,
) -> None:
    """Require the critical threshold to be lower than the warning threshold."""

    with pytest.raises(
        ValueError,
        match="critical battery threshold",
    ):
        _build_global_options(
            hass,
            area_guard_entry.options,
            {
                CONF_BATTERY_WARNING: 20,
                CONF_BATTERY_CRITICAL: 20,
            },
        )


def test_global_update_rejects_invalid_percentages(
    hass,
    area_guard_entry,
) -> None:
    """Reject percentages outside the valid range."""

    with pytest.raises(
        ValueError,
        match="between 0 and 100",
    ):
        _build_global_options(
            hass,
            area_guard_entry.options,
            {
                CONF_BATTERY_WARNING: 101,
            },
        )


def test_global_update_rejects_unknown_modules(
    hass,
    area_guard_entry,
) -> None:
    """Only currently implemented monitoring modules may be enabled."""

    with pytest.raises(
        ValueError,
        match="Unsupported monitoring modules",
    ):
        _build_global_options(
            hass,
            area_guard_entry.options,
            {
                CONF_ENABLED_MODULES: [
                    MODULE_BATTERY,
                    "health_score",
                ],
            },
        )


def test_global_update_does_not_accept_unimplemented_health_score(
    hass,
    area_guard_entry,
) -> None:
    """Do not expose an unimplemented Health Score setting."""

    with pytest.raises(
        ValueError,
        match="Unsupported global settings",
    ):
        _build_global_options(
            hass,
            area_guard_entry.options,
            {
                CONF_HEALTH_SCORE_ENABLED: False,
            },
        )


def test_global_update_rejects_unknown_notification_service(
    hass,
    area_guard_entry,
) -> None:
    """Require an available service when global notifications are enabled."""

    with pytest.raises(
        ValueError,
        match="not available",
    ):
        _build_global_options(
            hass,
            area_guard_entry.options,
            {
                CONF_NOTIFICATIONS_ENABLED: True,
                CONF_NOTIFICATION_SERVICE: "notify.missing",
            },
        )


def test_global_update_accepts_available_notification_service(
    hass,
    area_guard_entry,
) -> None:
    """Accept an available service for global notifications."""

    _register_notification_service(hass)

    updated = _build_global_options(
        hass,
        area_guard_entry.options,
        {
            CONF_NOTIFICATIONS_ENABLED: True,
            CONF_NOTIFICATION_SERVICE: "notify.test",
        },
    )

    assert updated[CONF_NOTIFICATIONS_ENABLED] is True
    assert updated[CONF_NOTIFICATION_SERVICE] == "notify.test"


def test_area_update_creates_general_overrides(
    hass,
    area_guard_entry,
) -> None:
    """Create individual battery settings without changing global options."""

    subentry = next(
        iter(area_guard_entry.subentries.values())
    )

    updated = _build_area_data(
        hass,
        area_guard_entry,
        subentry,
        {
            CONF_AREA_OVERRIDES: {
                CONF_BATTERY_WARNING: 30,
                CONF_MONITOR_AVAILABILITY: False,
            },
        },
    )

    assert updated[CONF_AREA_OVERRIDES] == {
        CONF_BATTERY_WARNING: 30,
        CONF_MONITOR_AVAILABILITY: False,
    }

    assert (
        area_guard_entry.options[CONF_BATTERY_WARNING]
        != updated[CONF_AREA_OVERRIDES][CONF_BATTERY_WARNING]
    )


def test_area_update_can_remove_individual_override(
    hass,
    area_guard_entry,
) -> None:
    """Remove an override to restore the global setting."""

    subentry = _fake_subentry({
        CONF_IS_CENTRAL: True,
        CONF_AREA_OVERRIDES: {
            CONF_BATTERY_WARNING: 30,
            CONF_MONITOR_AVAILABILITY: False,
        },
    })

    updated = _build_area_data(
        hass,
        area_guard_entry,
        subentry,
        {
            CONF_AREA_OVERRIDES: {
                CONF_BATTERY_WARNING: None,
            },
        },
    )

    assert updated[CONF_AREA_OVERRIDES] == {
        CONF_MONITOR_AVAILABILITY: False,
    }


def test_area_update_removes_empty_override_section(
    hass,
    area_guard_entry,
) -> None:
    """Remove the override section when all individual values are reset."""

    subentry = _fake_subentry({
        CONF_IS_CENTRAL: True,
        CONF_AREA_OVERRIDES: {
            CONF_BATTERY_WARNING: 30,
        },
    })

    updated = _build_area_data(
        hass,
        area_guard_entry,
        subentry,
        {
            CONF_AREA_OVERRIDES: {
                CONF_BATTERY_WARNING: None,
            },
        },
    )

    assert CONF_AREA_OVERRIDES not in updated


def test_area_update_rejects_invalid_effective_thresholds(
    hass,
    area_guard_entry,
) -> None:
    """Validate the combined global and individual thresholds."""

    subentry = _fake_subentry({
        CONF_IS_CENTRAL: True,
    })

    with pytest.raises(
        ValueError,
        match="critical battery threshold",
    ):
        _build_area_data(
            hass,
            area_guard_entry,
            subentry,
            {
                CONF_AREA_OVERRIDES: {
                    CONF_BATTERY_WARNING: 5,
                },
            },
        )


def test_area_update_can_disable_battery_module(
    hass,
    area_guard_entry,
) -> None:
    """Allow an individual monitoring area to disable battery monitoring."""

    subentry = _fake_subentry({
        CONF_IS_CENTRAL: True,
    })

    updated = _build_area_data(
        hass,
        area_guard_entry,
        subentry,
        {
            CONF_MODULE_OVERRIDES: {
                MODULE_BATTERY: False,
            },
        },
    )

    assert updated[CONF_MODULE_OVERRIDES] == {
        MODULE_BATTERY: False,
    }


def test_area_update_cannot_reenable_globally_disabled_module(
    hass,
) -> None:
    """Prevent re-enabling a module that is disabled globally."""

    entry = _fake_entry({
        CONF_ENABLED_MODULES: [],
    })

    subentry = _fake_subentry({
        CONF_IS_CENTRAL: True,
    })

    with pytest.raises(
        ValueError,
        match="disabled globally",
    ):
        _build_area_data(
            hass,
            entry,
            subentry,
            {
                CONF_MODULE_OVERRIDES: {
                    MODULE_BATTERY: True,
                },
            },
        )


def test_area_notifications_require_per_area_mode(
    hass,
    area_guard_entry,
) -> None:
    """Reject individual notification profiles in global notification mode."""

    subentry = next(
        iter(area_guard_entry.subentries.values())
    )

    with pytest.raises(
        ValueError,
        match="per-area notification mode",
    ):
        _build_area_data(
            hass,
            area_guard_entry,
            subentry,
            {
                CONF_AREA_NOTIFICATIONS: {
                    CONF_NOTIFICATIONS_ENABLED: False,
                },
            },
        )


def test_area_notifications_can_be_saved(
    hass,
) -> None:
    """Save an individual notification profile in per-area mode."""

    _register_notification_service(hass)

    entry = _fake_entry({
        CONF_NOTIFICATION_MODE: NOTIFICATION_MODE_PER_AREA,
    })

    subentry = _fake_subentry({
        CONF_IS_CENTRAL: True,
    })

    updated = _build_area_data(
        hass,
        entry,
        subentry,
        {
            CONF_AREA_NOTIFICATIONS: {
                CONF_NOTIFICATIONS_ENABLED: True,
                CONF_NOTIFICATION_SERVICE: "notify.test",
                CONF_NOTIFY_BATTERY_WARNING: True,
                CONF_NOTIFY_BATTERY_CRITICAL: False,
                CONF_NOTIFY_OFFLINE: True,
                CONF_NOTIFY_RECOVERY: False,
            },
        },
    )

    assert updated[CONF_AREA_NOTIFICATIONS] == {
        CONF_NOTIFICATIONS_ENABLED: True,
        CONF_NOTIFICATION_SERVICE: "notify.test",
        CONF_NOTIFY_BATTERY_WARNING: True,
        CONF_NOTIFY_BATTERY_CRITICAL: False,
        CONF_NOTIFY_OFFLINE: True,
        CONF_NOTIFY_RECOVERY: False,
    }


def test_disabled_area_notifications_clear_service(
    hass,
) -> None:
    """Clear the notification service when individual notifications are disabled."""

    entry = _fake_entry({
        CONF_NOTIFICATION_MODE: NOTIFICATION_MODE_PER_AREA,
    })

    subentry = _fake_subentry({
        CONF_IS_CENTRAL: True,
        CONF_AREA_NOTIFICATIONS: {
            CONF_NOTIFICATIONS_ENABLED: True,
            CONF_NOTIFICATION_SERVICE: "notify.old",
        },
    })

    updated = _build_area_data(
        hass,
        entry,
        subentry,
        {
            CONF_AREA_NOTIFICATIONS: {
                CONF_NOTIFICATIONS_ENABLED: False,
            },
        },
    )

    assert updated[CONF_AREA_NOTIFICATIONS][
        CONF_NOTIFICATIONS_ENABLED
    ] is False

    assert updated[CONF_AREA_NOTIFICATIONS][
        CONF_NOTIFICATION_SERVICE
    ] is None


def test_area_notifications_can_be_reset_to_defaults(
    hass,
) -> None:
    """Remove the individual profile to restore notification defaults."""

    entry = _fake_entry({
        CONF_NOTIFICATION_MODE: NOTIFICATION_MODE_PER_AREA,
    })

    subentry = _fake_subentry({
        CONF_IS_CENTRAL: True,
        CONF_AREA_NOTIFICATIONS: {
            CONF_NOTIFICATIONS_ENABLED: True,
            CONF_NOTIFICATION_SERVICE: "notify.test",
        },
    })

    updated = _build_area_data(
        hass,
        entry,
        subentry,
        {
            CONF_AREA_NOTIFICATIONS: None,
        },
    )

    assert CONF_AREA_NOTIFICATIONS not in updated