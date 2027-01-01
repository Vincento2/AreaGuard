"""WebSocket API for AreaGuard panel configuration."""

from collections.abc import Mapping
from types import SimpleNamespace
from typing import Any

import probatio

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar

from .config_flow import MAIN_CONFIG_UNIQUE_ID
from .const import (
    DOMAIN,
    CONF_AREA_ID,
    CONF_AREA_NOTIFICATIONS,
    CONF_AREA_OVERRIDES,
    CONF_BATTERY_CRITICAL,
    CONF_BATTERY_WARNING,
    CONF_ENABLED_MODULES,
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
from .data.configuration import (
    NOTIFICATION_SETTING_KEYS,
    get_area_settings,
    get_global_settings,
)
from .translation_helper import async_get_translation


NOTIFICATION_BOOLEAN_KEYS = (
    CONF_NOTIFICATIONS_ENABLED,
    CONF_NOTIFY_BATTERY_WARNING,
    CONF_NOTIFY_BATTERY_CRITICAL,
    CONF_NOTIFY_OFFLINE,
    CONF_NOTIFY_RECOVERY,
)

GLOBAL_UPDATE_KEYS = {
    CONF_BATTERY_WARNING,
    CONF_BATTERY_CRITICAL,
    CONF_MONITOR_AVAILABILITY,
    CONF_ENABLED_MODULES,
    CONF_NOTIFICATION_MODE,
    *NOTIFICATION_SETTING_KEYS,
}

AREA_OVERRIDE_KEYS = {
    CONF_BATTERY_WARNING,
    CONF_BATTERY_CRITICAL,
    CONF_MONITOR_AVAILABILITY,
}

SUPPORTED_MODULE_IDS = {
    MODULE_BATTERY,
}


def _get_main_entry(hass: HomeAssistant):
    """Return the main AreaGuard config entry."""

    return hass.config_entries.async_entry_for_domain_unique_id(
        DOMAIN,
        MAIN_CONFIG_UNIQUE_ID,
    )


def _get_area_subentry(entry, subentry_id: str):
    """Return a known AreaGuard area subentry."""

    subentry = entry.subentries.get(subentry_id)

    if (
        subentry is None
        or subentry.subentry_type != SUBENTRY_TYPE_AREA
    ):
        return None

    return subentry


def _serialize_notifications(
    settings: Mapping[str, Any],
) -> dict[str, Any]:
    """Return JSON-serializable notification settings."""

    return {
        key: settings.get(key)
        for key in NOTIFICATION_SETTING_KEYS
    }


def _get_notification_services(
    hass: HomeAssistant,
    current_services: set[str] | None = None,
) -> list[dict[str, str]]:
    """Return available notification services."""

    service_names = set(
        hass.services.async_services_for_domain("notify")
    )

    if current_services:
        service_names.update(
            service.removeprefix("notify.")
            for service in current_services
            if service.startswith("notify.")
        )

    return [
        {
            "label": f"notify.{service}",
            "value": f"notify.{service}",
        }
        for service in sorted(service_names)
    ]


def _serialize_configuration(
    hass: HomeAssistant,
    entry,
) -> dict[str, Any]:
    """Build the configuration response for the AreaGuard panel."""

    global_settings = get_global_settings(entry)

    notification_services: set[str] = set()

    global_service = global_settings.get(
        CONF_NOTIFICATION_SERVICE
    )

    if isinstance(global_service, str):
        notification_services.add(global_service)

    global_data = {
        CONF_BATTERY_WARNING: global_settings[CONF_BATTERY_WARNING],
        CONF_BATTERY_CRITICAL: global_settings[CONF_BATTERY_CRITICAL],
        CONF_MONITOR_AVAILABILITY: global_settings[
            CONF_MONITOR_AVAILABILITY
        ],
        CONF_ENABLED_MODULES: sorted(
            global_settings[CONF_ENABLED_MODULES]
        ),
        CONF_NOTIFICATION_MODE: global_settings[
            CONF_NOTIFICATION_MODE
        ],
        "notifications": _serialize_notifications(global_settings),
    }

    area_registry = ar.async_get(hass)

    available_areas = [
        {
            "area_id": area.id,
            "name": area.name,
        }
        for area in sorted(
            area_registry.areas.values(),
            key=lambda item: item.name.casefold(),
        )
    ]

    instances = []

    for subentry in entry.subentries.values():
        if subentry.subentry_type != SUBENTRY_TYPE_AREA:
            continue

        subentry_data = subentry.data

        effective_settings = get_area_settings(
            entry,
            subentry,
        )

        area_id = subentry_data.get(CONF_AREA_ID)
        area = (
            area_registry.async_get_area(area_id)
            if area_id
            else None
        )

        area_notifications = dict(
            subentry_data.get(CONF_AREA_NOTIFICATIONS, {})
        )

        area_service = area_notifications.get(
            CONF_NOTIFICATION_SERVICE
        )

        if isinstance(area_service, str):
            notification_services.add(area_service)

        area_overrides = dict(
            subentry_data.get(CONF_AREA_OVERRIDES, {})
        )

        module_overrides = dict(
            subentry_data.get(CONF_MODULE_OVERRIDES, {})
        )

        instances.append({
            "subentry_id": subentry.subentry_id,
            "title": subentry.title,
            "is_central": subentry_data.get(
                CONF_IS_CENTRAL,
                False,
            ),
            "area_id": area_id,
            "area_name": area.name if area else None,
            "effective": {
                CONF_BATTERY_WARNING: effective_settings[
                    CONF_BATTERY_WARNING
                ],
                CONF_BATTERY_CRITICAL: effective_settings[
                    CONF_BATTERY_CRITICAL
                ],
                CONF_MONITOR_AVAILABILITY: effective_settings[
                    CONF_MONITOR_AVAILABILITY
                ],
                CONF_ENABLED_MODULES: sorted(
                    effective_settings[CONF_ENABLED_MODULES]
                ),
                "notifications": _serialize_notifications(
                    effective_settings
                ),
            },
            "overrides": {
                "settings": area_overrides,
                "modules": module_overrides,
                "notifications": area_notifications,
            },
        })

    return {
        "entry_id": entry.entry_id,
        "global_settings": global_data,
        "instances": instances,
        "available_areas": available_areas,
        "notification_services": _get_notification_services(
            hass,
            notification_services,
        ),
        "available_modules": [
            {
                "id": MODULE_BATTERY,
                "enabled": (
                    MODULE_BATTERY
                    in global_settings[CONF_ENABLED_MODULES]
                ),
            }
        ],
    }


def _validate_percentage(
    value: Any,
    setting_name: str,
) -> int:
    """Validate a battery percentage."""

    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or not 0 <= value <= 100
    ):
        raise ValueError(
            f"'{setting_name}' must be an integer between 0 and 100"
        )

    return value


def _validate_boolean(
    value: Any,
    setting_name: str,
) -> bool:
    """Validate a boolean setting."""

    if not isinstance(value, bool):
        raise ValueError(
            f"'{setting_name}' must be a boolean"
        )

    return value


def _validate_notification_service(
    hass: HomeAssistant,
    service: Any,
) -> str:
    """Validate that a notification service exists."""

    if (
        not isinstance(service, str)
        or not service.startswith("notify.")
        or not service.removeprefix("notify.")
    ):
        raise ValueError(
            "A valid notify service must be selected"
        )

    service_name = service.removeprefix("notify.")

    available_services = hass.services.async_services_for_domain(
        "notify"
    )

    if service_name not in available_services:
        raise ValueError(
            f"Notification service '{service}' is not available"
        )

    return service


def _build_global_options(
    hass: HomeAssistant,
    current_options: Mapping[str, Any],
    updates: Mapping[str, Any],
) -> dict[str, Any]:
    """Validate and build updated global options."""

    if not isinstance(updates, Mapping):
        raise ValueError("Global updates must be a mapping")

    unknown_keys = set(updates) - GLOBAL_UPDATE_KEYS

    if unknown_keys:
        raise ValueError(
            f"Unsupported global settings: {sorted(unknown_keys)}"
        )

    candidate = dict(current_options)

    for key in (
        CONF_BATTERY_WARNING,
        CONF_BATTERY_CRITICAL,
    ):
        if key in updates:
            candidate[key] = _validate_percentage(
                updates[key],
                key,
            )

    if CONF_MONITOR_AVAILABILITY in updates:
        candidate[CONF_MONITOR_AVAILABILITY] = _validate_boolean(
            updates[CONF_MONITOR_AVAILABILITY],
            CONF_MONITOR_AVAILABILITY,
        )

    if CONF_ENABLED_MODULES in updates:
        module_ids = updates[CONF_ENABLED_MODULES]

        if (
            not isinstance(module_ids, list)
            or not all(
                isinstance(module_id, str)
                for module_id in module_ids
            )
        ):
            raise ValueError(
                f"'{CONF_ENABLED_MODULES}' must be a list of module IDs"
            )

        if len(module_ids) != len(set(module_ids)):
            raise ValueError(
                f"'{CONF_ENABLED_MODULES}' contains duplicate module IDs"
            )

        unknown_modules = set(module_ids) - SUPPORTED_MODULE_IDS

        if unknown_modules:
            raise ValueError(
                f"Unsupported monitoring modules: {sorted(unknown_modules)}"
            )

        candidate[CONF_ENABLED_MODULES] = sorted(module_ids)

    if CONF_NOTIFICATION_MODE in updates:
        mode = updates[CONF_NOTIFICATION_MODE]

        if mode not in (
            NOTIFICATION_MODE_GLOBAL,
            NOTIFICATION_MODE_PER_AREA,
        ):
            raise ValueError(
                f"Unsupported notification mode: {mode}"
            )

        candidate[CONF_NOTIFICATION_MODE] = mode

    for key in NOTIFICATION_BOOLEAN_KEYS:
        if key in updates:
            candidate[key] = _validate_boolean(
                updates[key],
                key,
            )

    if CONF_NOTIFICATION_SERVICE in updates:
        service = updates[CONF_NOTIFICATION_SERVICE]

        if service is not None and not isinstance(service, str):
            raise ValueError(
                f"'{CONF_NOTIFICATION_SERVICE}' must be a string or null"
            )

        candidate[CONF_NOTIFICATION_SERVICE] = service

    if (
        CONF_NOTIFICATIONS_ENABLED in updates
        and not candidate[CONF_NOTIFICATIONS_ENABLED]
    ):
        candidate[CONF_NOTIFICATION_SERVICE] = None

    effective_settings = get_global_settings(
        SimpleNamespace(options=candidate)
    )

    warning = effective_settings[CONF_BATTERY_WARNING]
    critical = effective_settings[CONF_BATTERY_CRITICAL]

    _validate_percentage(
        warning,
        CONF_BATTERY_WARNING,
    )
    _validate_percentage(
        critical,
        CONF_BATTERY_CRITICAL,
    )

    if critical >= warning:
        raise ValueError(
            "The critical battery threshold must be lower than "
            "the warning threshold"
        )

    notification_related_update = bool(
        set(updates) & set(NOTIFICATION_SETTING_KEYS)
        or CONF_NOTIFICATION_MODE in updates
    )

    if (
        notification_related_update
        and effective_settings[CONF_NOTIFICATION_MODE]
        == NOTIFICATION_MODE_GLOBAL
        and effective_settings[CONF_NOTIFICATIONS_ENABLED]
    ):
        _validate_notification_service(
            hass,
            effective_settings[CONF_NOTIFICATION_SERVICE],
        )

    return candidate


def _build_area_data(
    hass: HomeAssistant,
    entry,
    subentry,
    updates: Mapping[str, Any],
) -> dict[str, Any]:
    """Validate and build updated data for one monitoring area."""

    if not isinstance(updates, Mapping):
        raise ValueError("Area updates must be a mapping")

    allowed_keys = {
        CONF_AREA_OVERRIDES,
        CONF_MODULE_OVERRIDES,
        CONF_AREA_NOTIFICATIONS,
    }

    unknown_keys = set(updates) - allowed_keys

    if unknown_keys:
        raise ValueError(
            f"Unsupported area update sections: {sorted(unknown_keys)}"
        )

    global_settings = get_global_settings(entry)
    updated_data = dict(subentry.data)

    # General setting overrides.
    if CONF_AREA_OVERRIDES in updates:
        requested_overrides = updates[CONF_AREA_OVERRIDES]

        if not isinstance(requested_overrides, Mapping):
            raise ValueError(
                f"'{CONF_AREA_OVERRIDES}' must be a mapping"
            )

        unknown_settings = (
            set(requested_overrides) - AREA_OVERRIDE_KEYS
        )

        if unknown_settings:
            raise ValueError(
                f"Unsupported area settings: {sorted(unknown_settings)}"
            )

        area_overrides = dict(
            updated_data.get(CONF_AREA_OVERRIDES, {})
        )

        for key, value in requested_overrides.items():
            if value is None:
                area_overrides.pop(key, None)
                continue

            if key in (
                CONF_BATTERY_WARNING,
                CONF_BATTERY_CRITICAL,
            ):
                value = _validate_percentage(value, key)

            elif key == CONF_MONITOR_AVAILABILITY:
                value = _validate_boolean(value, key)

            area_overrides[key] = value

        if area_overrides:
            updated_data[CONF_AREA_OVERRIDES] = area_overrides
        else:
            updated_data.pop(CONF_AREA_OVERRIDES, None)

    area_overrides = dict(
        updated_data.get(CONF_AREA_OVERRIDES, {})
    )

    effective_warning = area_overrides.get(
        CONF_BATTERY_WARNING,
        global_settings[CONF_BATTERY_WARNING],
    )

    effective_critical = area_overrides.get(
        CONF_BATTERY_CRITICAL,
        global_settings[CONF_BATTERY_CRITICAL],
    )

    if effective_critical >= effective_warning:
        raise ValueError(
            "The critical battery threshold must be lower than "
            "the warning threshold"
        )

    # Monitoring module overrides.
    if CONF_MODULE_OVERRIDES in updates:
        requested_modules = updates[CONF_MODULE_OVERRIDES]

        if not isinstance(requested_modules, Mapping):
            raise ValueError(
                f"'{CONF_MODULE_OVERRIDES}' must be a mapping"
            )

        unknown_modules = (
            set(requested_modules) - SUPPORTED_MODULE_IDS
        )

        if unknown_modules:
            raise ValueError(
                f"Unsupported monitoring modules: {sorted(unknown_modules)}"
            )

        module_overrides = dict(
            updated_data.get(CONF_MODULE_OVERRIDES, {})
        )

        globally_enabled_modules = global_settings[
            CONF_ENABLED_MODULES
        ]

        for module_id, enabled in requested_modules.items():
            if enabled is None:
                module_overrides.pop(module_id, None)
                continue

            enabled = _validate_boolean(
                enabled,
                f"{CONF_MODULE_OVERRIDES}.{module_id}",
            )

            if (
                enabled
                and module_id not in globally_enabled_modules
            ):
                raise ValueError(
                    f"Module '{module_id}' is disabled globally "
                    "and cannot be enabled for an individual area"
                )

            module_overrides[module_id] = enabled

        if module_overrides:
            updated_data[CONF_MODULE_OVERRIDES] = module_overrides
        else:
            updated_data.pop(CONF_MODULE_OVERRIDES, None)

    # Area-specific notifications.
    if CONF_AREA_NOTIFICATIONS in updates:
        if (
            global_settings[CONF_NOTIFICATION_MODE]
            != NOTIFICATION_MODE_PER_AREA
        ):
            raise ValueError(
                "Area-specific notifications require per-area notification mode"
            )

        requested_notifications = updates[CONF_AREA_NOTIFICATIONS]

        if requested_notifications is None:
            updated_data.pop(CONF_AREA_NOTIFICATIONS, None)

        else:
            if not isinstance(requested_notifications, Mapping):
                raise ValueError(
                    f"'{CONF_AREA_NOTIFICATIONS}' must be a mapping or null"
                )

            unknown_notification_keys = (
                set(requested_notifications)
                - set(NOTIFICATION_SETTING_KEYS)
            )

            if unknown_notification_keys:
                raise ValueError(
                    "Unsupported notification settings: "
                    f"{sorted(unknown_notification_keys)}"
                )

            area_notifications = dict(
                updated_data.get(CONF_AREA_NOTIFICATIONS, {})
            )

            for key, value in requested_notifications.items():
                if key in NOTIFICATION_BOOLEAN_KEYS:
                    value = _validate_boolean(value, key)

                elif key == CONF_NOTIFICATION_SERVICE:
                    if value is not None and not isinstance(value, str):
                        raise ValueError(
                            f"'{CONF_NOTIFICATION_SERVICE}' must be "
                            "a string or null"
                        )

                area_notifications[key] = value

            if not area_notifications.get(
                CONF_NOTIFICATIONS_ENABLED,
                False,
            ):
                area_notifications[CONF_NOTIFICATION_SERVICE] = None

            else:
                _validate_notification_service(
                    hass,
                    area_notifications.get(
                        CONF_NOTIFICATION_SERVICE
                    ),
                )

            updated_data[CONF_AREA_NOTIFICATIONS] = area_notifications

    # Validate the resulting effective settings before saving.
    get_area_settings(
        SimpleNamespace(options=entry.options),
        SimpleNamespace(data=updated_data),
    )

    return updated_data


@websocket_api.require_admin
@websocket_api.websocket_command({
    probatio.Required("type"): "area_guard/config/get",
})
@websocket_api.async_response
async def ws_get_configuration(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return the current AreaGuard configuration."""

    entry = _get_main_entry(hass)

    if entry is None:
        connection.send_error(
            msg["id"],
            websocket_api.ERR_NOT_FOUND,
            "AreaGuard main configuration was not found",
        )
        return

    try:
        result = _serialize_configuration(hass, entry)
    except (TypeError, ValueError) as err:
        connection.send_error(
            msg["id"],
            websocket_api.ERR_UNKNOWN_ERROR,
            str(err),
        )
        return

    connection.send_result(msg["id"], result)


@websocket_api.require_admin
@websocket_api.websocket_command({
    probatio.Required("type"): "area_guard/config/update_global",
    probatio.Required("updates"): dict,
})
@websocket_api.async_response
async def ws_update_global(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Update global AreaGuard options."""

    entry = _get_main_entry(hass)

    if entry is None:
        connection.send_error(
            msg["id"],
            websocket_api.ERR_NOT_FOUND,
            "AreaGuard main configuration was not found",
        )
        return

    try:
        updated_options = _build_global_options(
            hass,
            entry.options,
            msg["updates"],
        )

    except (TypeError, ValueError) as err:
        connection.send_error(
            msg["id"],
            websocket_api.ERR_INVALID_FORMAT,
            str(err),
        )
        return

    changed = hass.config_entries.async_update_entry(
        entry,
        options=updated_options,
    )

    connection.send_result(
        msg["id"],
        {
            "success": True,
            "changed": changed,
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command({
    probatio.Required("type"): "area_guard/config/update_area",
    probatio.Required("subentry_id"): str,
    probatio.Required("updates"): dict,
})
@websocket_api.async_response
async def ws_update_area(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Update settings for one monitoring area."""

    entry = _get_main_entry(hass)

    if entry is None:
        connection.send_error(
            msg["id"],
            websocket_api.ERR_NOT_FOUND,
            "AreaGuard main configuration was not found",
        )
        return

    subentry = _get_area_subentry(
        entry,
        msg["subentry_id"],
    )

    if subentry is None:
        connection.send_error(
            msg["id"],
            websocket_api.ERR_NOT_FOUND,
            "AreaGuard monitoring instance was not found",
        )
        return

    try:
        updated_data = _build_area_data(
            hass,
            entry,
            subentry,
            msg["updates"],
        )

    except (TypeError, ValueError) as err:
        connection.send_error(
            msg["id"],
            websocket_api.ERR_INVALID_FORMAT,
            str(err),
        )
        return

    changed = hass.config_entries.async_update_subentry(
        entry,
        subentry,
        data=updated_data,
    )

    connection.send_result(
        msg["id"],
        {
            "success": True,
            "changed": changed,
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command({
    probatio.Required("type"): "area_guard/config/test_notification",
    probatio.Optional("subentry_id"): str,
})
@websocket_api.async_response
async def ws_test_notification(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Send a test notification using the configured notification profile."""

    entry = _get_main_entry(hass)

    if entry is None:
        connection.send_error(
            msg["id"],
            websocket_api.ERR_NOT_FOUND,
            "AreaGuard main configuration was not found",
        )
        return

    global_settings = get_global_settings(entry)

    if (
        global_settings[CONF_NOTIFICATION_MODE]
        == NOTIFICATION_MODE_GLOBAL
    ):
        settings = global_settings

    else:
        subentry_id = msg.get("subentry_id")

        if not subentry_id:
            connection.send_error(
                msg["id"],
                websocket_api.ERR_INVALID_FORMAT,
                "A monitoring instance is required for per-area notifications",
            )
            return

        subentry = _get_area_subentry(
            entry,
            subentry_id,
        )

        if subentry is None:
            connection.send_error(
                msg["id"],
                websocket_api.ERR_NOT_FOUND,
                "AreaGuard monitoring instance was not found",
            )
            return

        settings = get_area_settings(
            entry,
            subentry,
        )

    if not settings[CONF_NOTIFICATIONS_ENABLED]:
        connection.send_error(
            msg["id"],
            websocket_api.ERR_NOT_ALLOWED,
            "Notifications are disabled",
        )
        return

    try:
        notification_service = _validate_notification_service(
            hass,
            settings[CONF_NOTIFICATION_SERVICE],
        )

    except ValueError as err:
        connection.send_error(
            msg["id"],
            websocket_api.ERR_NOT_ALLOWED,
            str(err),
        )
        return

    title = await async_get_translation(
        hass,
        "test_notification_title",
    )

    message = await async_get_translation(
        hass,
        "test_notification_message",
    )

    domain, service = notification_service.split(".", 1)

    await hass.services.async_call(
        domain,
        service,
        {
            "title": title,
            "message": message,
        },
        blocking=True,
    )

    connection.send_result(
        msg["id"],
        {
            "success": True,
        },
    )


@callback
def async_setup(hass: HomeAssistant) -> None:
    """Register AreaGuard WebSocket commands."""

    websocket_api.async_register_command(
        hass,
        ws_get_configuration,
    )

    websocket_api.async_register_command(
        hass,
        ws_update_global,
    )

    websocket_api.async_register_command(
        hass,
        ws_update_area,
    )

    websocket_api.async_register_command(
        hass,
        ws_test_notification,
    )