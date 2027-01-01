"""Resolve global and area-specific AreaGuard configuration."""

from collections.abc import Mapping, Set
from typing import Any

from ..const import (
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
    DEFAULT_BATTERY_CRITICAL,
    DEFAULT_BATTERY_WARNING,
    DEFAULT_ENABLED_MODULES,
    DEFAULT_HEALTH_SCORE_ENABLED,
    DEFAULT_MONITOR_AVAILABILITY,
    DEFAULT_NOTIFICATION_MODE,
    DEFAULT_NOTIFICATIONS_ENABLED,
    DEFAULT_NOTIFY_BATTERY_CRITICAL,
    DEFAULT_NOTIFY_BATTERY_WARNING,
    DEFAULT_NOTIFY_OFFLINE,
    DEFAULT_NOTIFY_RECOVERY,
    NOTIFICATION_MODE_GLOBAL,
    NOTIFICATION_MODE_PER_AREA,
)


NOTIFICATION_SETTING_KEYS = (
    CONF_NOTIFICATIONS_ENABLED,
    CONF_NOTIFICATION_SERVICE,
    CONF_NOTIFY_BATTERY_WARNING,
    CONF_NOTIFY_BATTERY_CRITICAL,
    CONF_NOTIFY_OFFLINE,
    CONF_NOTIFY_RECOVERY,
)

AREA_METADATA_KEYS = {
    CONF_AREA_ID,
    CONF_IS_CENTRAL,
}


def _require_mapping(value: Any, setting_name: str) -> Mapping[str, Any]:
    """Validate a configuration mapping."""

    if not isinstance(value, Mapping):
        raise ValueError(
            f"'{setting_name}' must be a mapping"
        )

    if not all(
        isinstance(key, str) and key
        for key in value
    ):
        raise ValueError(
            f"'{setting_name}' contains an invalid key"
        )

    return value


def _require_module_ids(value: Any) -> frozenset[str]:
    """Validate a collection of module IDs."""

    if isinstance(value, str) or not isinstance(
        value,
        Set | list | tuple,
    ):
        raise ValueError(
            f"'{CONF_ENABLED_MODULES}' must be a collection of module IDs"
        )

    if not all(
        isinstance(module_id, str) and module_id
        for module_id in value
    ):
        raise ValueError(
            f"'{CONF_ENABLED_MODULES}' contains an invalid module ID"
        )

    return frozenset(value)


def _get_default_notification_settings() -> dict[str, Any]:
    """Return default notification settings."""

    return {
        CONF_NOTIFICATIONS_ENABLED: DEFAULT_NOTIFICATIONS_ENABLED,
        CONF_NOTIFICATION_SERVICE: None,
        CONF_NOTIFY_BATTERY_WARNING: DEFAULT_NOTIFY_BATTERY_WARNING,
        CONF_NOTIFY_BATTERY_CRITICAL: DEFAULT_NOTIFY_BATTERY_CRITICAL,
        CONF_NOTIFY_OFFLINE: DEFAULT_NOTIFY_OFFLINE,
        CONF_NOTIFY_RECOVERY: DEFAULT_NOTIFY_RECOVERY,
    }


def _get_notification_settings(
    global_settings: Mapping[str, Any],
    area_data: Mapping[str, Any],
) -> dict[str, Any]:
    """Resolve the notification settings for one area."""

    notification_mode = global_settings.get(
        CONF_NOTIFICATION_MODE,
        DEFAULT_NOTIFICATION_MODE,
    )

    if notification_mode == NOTIFICATION_MODE_GLOBAL:
        return {
            key: global_settings[key]
            for key in NOTIFICATION_SETTING_KEYS
        }

    if notification_mode == NOTIFICATION_MODE_PER_AREA:
        area_notifications = _require_mapping(
            area_data.get(CONF_AREA_NOTIFICATIONS, {}),
            CONF_AREA_NOTIFICATIONS,
        )

        settings = _get_default_notification_settings()

        for key in NOTIFICATION_SETTING_KEYS:
            if key in area_notifications:
                settings[key] = area_notifications[key]

        return settings

    raise ValueError(
        f"Unsupported notification mode: {notification_mode}"
    )


def get_global_settings(entry) -> dict[str, Any]:
    """Return the effective global AreaGuard settings."""

    settings = {
        CONF_BATTERY_WARNING: DEFAULT_BATTERY_WARNING,
        CONF_BATTERY_CRITICAL: DEFAULT_BATTERY_CRITICAL,
        CONF_MONITOR_AVAILABILITY: DEFAULT_MONITOR_AVAILABILITY,
        CONF_HEALTH_SCORE_ENABLED: DEFAULT_HEALTH_SCORE_ENABLED,
        CONF_ENABLED_MODULES: DEFAULT_ENABLED_MODULES,
        CONF_NOTIFICATION_MODE: DEFAULT_NOTIFICATION_MODE,
        **_get_default_notification_settings(),
    }

    options = _require_mapping(
        entry.options,
        "global options",
    )

    settings.update(options)

    settings[CONF_ENABLED_MODULES] = _require_module_ids(
        settings.get(
            CONF_ENABLED_MODULES,
            DEFAULT_ENABLED_MODULES,
        )
    )

    if not isinstance(
        settings[CONF_HEALTH_SCORE_ENABLED],
        bool,
    ):
        raise ValueError(
            f"'{CONF_HEALTH_SCORE_ENABLED}' must be a boolean"
        )

    if settings[CONF_NOTIFICATION_MODE] not in (
        NOTIFICATION_MODE_GLOBAL,
        NOTIFICATION_MODE_PER_AREA,
    ):
        raise ValueError(
            f"Unsupported notification mode: "
            f"{settings[CONF_NOTIFICATION_MODE]}"
        )

    return settings


def get_area_settings(
    entry,
    subentry,
) -> dict[str, Any]:
    """Return the effective settings for one monitoring area.

    Global settings are used as defaults.
    Area-specific overrides may change individual values.

    A globally disabled monitoring module or Health Score
    cannot be re-enabled by an individual area.
    """

    global_settings = get_global_settings(entry)

    area_data = _require_mapping(
        subentry.data,
        "area configuration",
    )

    area_overrides = _require_mapping(
        area_data.get(CONF_AREA_OVERRIDES, {}),
        CONF_AREA_OVERRIDES,
    )

    module_overrides = _require_mapping(
        area_data.get(CONF_MODULE_OVERRIDES, {}),
        CONF_MODULE_OVERRIDES,
    )

    if not all(
        isinstance(enabled, bool)
        for enabled in module_overrides.values()
    ):
        raise ValueError(
            f"'{CONF_MODULE_OVERRIDES}' must contain boolean values"
        )

    # General area-specific overrides.
    settings = dict(global_settings)

    protected_keys = {
        CONF_ENABLED_MODULES,
        CONF_NOTIFICATION_MODE,
        CONF_HEALTH_SCORE_ENABLED,
        *NOTIFICATION_SETTING_KEYS,
        *AREA_METADATA_KEYS,
    }

    settings.update({
        key: value
        for key, value in area_overrides.items()
        if key not in protected_keys
    })

    # A globally disabled module remains disabled for every area.
    globally_enabled_modules = global_settings[CONF_ENABLED_MODULES]

    settings[CONF_ENABLED_MODULES] = frozenset(
        module_id
        for module_id in globally_enabled_modules
        if module_overrides.get(module_id, True)
    )

    # A globally disabled Health Score cannot be re-enabled locally.
    global_health_score = global_settings[
        CONF_HEALTH_SCORE_ENABLED
    ]

    area_health_score = area_overrides.get(
        CONF_HEALTH_SCORE_ENABLED,
        True,
    )

    if not isinstance(area_health_score, bool):
        raise ValueError(
            f"'{CONF_HEALTH_SCORE_ENABLED}' must be a boolean"
        )

    settings[CONF_HEALTH_SCORE_ENABLED] = (
        global_health_score and area_health_score
    )

    # Resolve global or area-specific notification settings.
    settings.update(
        _get_notification_settings(
            global_settings,
            area_data,
        )
    )

    # Preserve the area's own identity and scope.
    for key in AREA_METADATA_KEYS:
        if key in area_data:
            settings[key] = area_data[key]

    return settings