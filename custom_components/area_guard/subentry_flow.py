"""Manage AreaGuard area monitoring subentries."""

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant import data_entry_flow
from homeassistant.config_entries import (
    ConfigSubentry,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import selector

from .const import (
    CONF_AREA_ID,
    CONF_AREA_NOTIFICATIONS,
    CONF_IS_CENTRAL,
    CONF_NOTIFICATION_MODE,
    CONF_NOTIFICATION_SERVICE,
    CONF_NOTIFICATIONS_ENABLED,
    CONF_NOTIFY_BATTERY_CRITICAL,
    CONF_NOTIFY_BATTERY_WARNING,
    CONF_NOTIFY_OFFLINE,
    CONF_NOTIFY_RECOVERY,
    DEFAULT_NOTIFICATIONS_ENABLED,
    DEFAULT_NOTIFY_BATTERY_CRITICAL,
    DEFAULT_NOTIFY_BATTERY_WARNING,
    DEFAULT_NOTIFY_OFFLINE,
    DEFAULT_NOTIFY_RECOVERY,
    NOTIFICATION_MODE_PER_AREA,
)
from .data.configuration import get_global_settings
from .translation_helper import async_get_translation


def _get_notification_service_options(
    hass,
    current_service: str | None = None,
) -> list[dict[str, str]]:
    """Return available notification services."""

    services = [
        {
            "label": f"notify.{service}",
            "value": f"notify.{service}",
        }
        for service in hass.services.async_services_for_domain("notify")
    ]

    if (
        current_service
        and current_service not in {
            item["value"] for item in services
        }
    ):
        services.append({
            "label": current_service,
            "value": current_service,
        })

    return services


class AreaGuardAreaSubentryFlow(ConfigSubentryFlow):
    """Create and reconfigure individual AreaGuard monitoring areas."""

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> SubentryFlowResult:
        """Create a new area monitoring."""

        return await self._async_step_configure(
            step_id="user",
            user_input=user_input,
        )

    async def async_step_reconfigure(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> SubentryFlowResult:
        """Reconfigure an existing area monitoring."""

        subentry = self._get_reconfigure_subentry()

        return await self._async_step_configure(
            step_id="reconfigure",
            user_input=user_input,
            subentry=subentry,
        )

    def _build_schema(
        self,
        current_data: Mapping[str, Any],
        current_notifications: Mapping[str, Any],
        global_settings: Mapping[str, Any],
    ) -> vol.Schema:
        """Build the area configuration schema."""

        schema = {
            vol.Required(
                CONF_IS_CENTRAL,
                default=current_data.get(
                    CONF_IS_CENTRAL,
                    False,
                ),
            ): selector.BooleanSelector(),

            data_entry_flow.Required(
                CONF_AREA_ID,
                default=current_data.get(CONF_AREA_ID),
                visible={
                    "field": CONF_IS_CENTRAL,
                    "value": False,
                },
            ): selector.AreaSelector(),
        }

        if (
            global_settings[CONF_NOTIFICATION_MODE]
            == NOTIFICATION_MODE_PER_AREA
        ):
            notification_services = _get_notification_service_options(
                self.hass,
                current_notifications.get(
                    CONF_NOTIFICATION_SERVICE
                ),
            )

            schema.update({
                vol.Required(
                    CONF_NOTIFICATIONS_ENABLED,
                    default=current_notifications.get(
                        CONF_NOTIFICATIONS_ENABLED,
                        DEFAULT_NOTIFICATIONS_ENABLED,
                    ),
                ): selector.BooleanSelector(),

                data_entry_flow.Required(
                    CONF_NOTIFICATION_SERVICE,
                    default=current_notifications.get(
                        CONF_NOTIFICATION_SERVICE
                    ),
                    visible={
                        "field": CONF_NOTIFICATIONS_ENABLED,
                        "value": True,
                    },
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=notification_services,
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),

                vol.Required(
                    CONF_NOTIFY_BATTERY_WARNING,
                    default=current_notifications.get(
                        CONF_NOTIFY_BATTERY_WARNING,
                        DEFAULT_NOTIFY_BATTERY_WARNING,
                    ),
                ): selector.BooleanSelector(),

                vol.Required(
                    CONF_NOTIFY_BATTERY_CRITICAL,
                    default=current_notifications.get(
                        CONF_NOTIFY_BATTERY_CRITICAL,
                        DEFAULT_NOTIFY_BATTERY_CRITICAL,
                    ),
                ): selector.BooleanSelector(),

                vol.Required(
                    CONF_NOTIFY_OFFLINE,
                    default=current_notifications.get(
                        CONF_NOTIFY_OFFLINE,
                        DEFAULT_NOTIFY_OFFLINE,
                    ),
                ): selector.BooleanSelector(),

                vol.Required(
                    CONF_NOTIFY_RECOVERY,
                    default=current_notifications.get(
                        CONF_NOTIFY_RECOVERY,
                        DEFAULT_NOTIFY_RECOVERY,
                    ),
                ): selector.BooleanSelector(),
            })

        return vol.Schema(schema)

    async def _async_step_configure(
        self,
        *,
        step_id: str,
        user_input: dict[str, Any] | None,
        subentry: ConfigSubentry | None = None,
    ) -> SubentryFlowResult:
        """Display and process the area configuration form."""

        entry = self._get_entry()

        current_data = (
            dict(subentry.data)
            if subentry is not None
            else {}
        )

        current_notifications = current_data.get(
            CONF_AREA_NOTIFICATIONS,
            {},
        )

        if not isinstance(current_notifications, Mapping):
            current_notifications = {}

        global_settings = get_global_settings(entry)

        if user_input is not None:
            return await self._async_save_area(
                step_id=step_id,
                user_input=user_input,
                subentry=subentry,
            )

        return self.async_show_form(
            step_id=step_id,
            data_schema=self._build_schema(
                current_data,
                current_notifications,
                global_settings,
            ),
        )

    async def _async_save_area(
        self,
        *,
        step_id: str,
        user_input: dict[str, Any],
        subentry: ConfigSubentry | None,
    ) -> SubentryFlowResult:
        """Validate and save an area monitoring."""

        entry = self._get_entry()

        current_data = (
            dict(subentry.data)
            if subentry is not None
            else {}
        )

        global_settings = get_global_settings(entry)

        is_central = user_input.get(
            CONF_IS_CENTRAL,
            False,
        )

        area_id = (
            None
            if is_central
            else user_input.get(CONF_AREA_ID)
        )

        area = None

        if not is_central:
            area_registry = ar.async_get(self.hass)
            area = (
                area_registry.async_get_area(area_id)
                if area_id
                else None
            )

            if area is None:
                return await self._async_show_error(
                    step_id=step_id,
                    current_data=current_data,
                    error="area_not_found",
                )

        # A monitoring area may only be configured once.
        for existing in entry.subentries.values():
            if (
                subentry is not None
                and existing.subentry_id == subentry.subentry_id
            ):
                continue

            existing_data = existing.data

            existing_is_central = existing_data.get(
                CONF_IS_CENTRAL,
                False,
            )

            if is_central and existing_is_central:
                return await self._async_show_error(
                    step_id=step_id,
                    current_data=current_data,
                    error="area_already_monitored",
                )

            if (
                not is_central
                and not existing_is_central
                and existing_data.get(CONF_AREA_ID) == area_id
            ):
                return await self._async_show_error(
                    step_id=step_id,
                    current_data=current_data,
                    error="area_already_monitored",
                )

        new_data = dict(current_data)

        new_data[CONF_IS_CENTRAL] = is_central

        if is_central:
            new_data.pop(CONF_AREA_ID, None)

            title = await async_get_translation(
                self.hass,
                "central_instance_name",
            )

            unique_id = "central"

        else:
            new_data[CONF_AREA_ID] = area_id

            title = await async_get_translation(
                self.hass,
                "area_instance_name",
                placeholders={
                    "area": area.name,
                },
            )

            unique_id = f"area:{area_id}"

        # Store a notification profile only in per-area mode.
        if (
            global_settings[CONF_NOTIFICATION_MODE]
            == NOTIFICATION_MODE_PER_AREA
        ):
            notifications_enabled = user_input.get(
                CONF_NOTIFICATIONS_ENABLED,
                DEFAULT_NOTIFICATIONS_ENABLED,
            )

            notification_service = user_input.get(
                CONF_NOTIFICATION_SERVICE
            )

            if (
                notifications_enabled
                and (
                    not isinstance(notification_service, str)
                    or "." not in notification_service
                )
            ):
                return await self._async_show_error(
                    step_id=step_id,
                    current_data=current_data,
                    error="no_notification_service",
                )

            notification_profile = {
                CONF_NOTIFICATIONS_ENABLED: notifications_enabled,
                CONF_NOTIFICATION_SERVICE: (
                    notification_service
                    if notifications_enabled
                    else None
                ),
                CONF_NOTIFY_BATTERY_WARNING: user_input.get(
                    CONF_NOTIFY_BATTERY_WARNING,
                    DEFAULT_NOTIFY_BATTERY_WARNING,
                ),
                CONF_NOTIFY_BATTERY_CRITICAL: user_input.get(
                    CONF_NOTIFY_BATTERY_CRITICAL,
                    DEFAULT_NOTIFY_BATTERY_CRITICAL,
                ),
                CONF_NOTIFY_OFFLINE: user_input.get(
                    CONF_NOTIFY_OFFLINE,
                    DEFAULT_NOTIFY_OFFLINE,
                ),
                CONF_NOTIFY_RECOVERY: user_input.get(
                    CONF_NOTIFY_RECOVERY,
                    DEFAULT_NOTIFY_RECOVERY,
                ),
            }

            new_data[CONF_AREA_NOTIFICATIONS] = notification_profile

        if subentry is not None:
            return self.async_update_and_abort(
                entry,
                subentry,
                title=title,
                unique_id=unique_id,
                data=new_data,
            )

        return self.async_create_entry(
            title=title,
            unique_id=unique_id,
            data=new_data,
        )

    async def _async_show_error(
        self,
        *,
        step_id: str,
        current_data: Mapping[str, Any],
        error: str,
    ) -> SubentryFlowResult:
        """Redisplay the configuration form with an error."""

        current_notifications = current_data.get(
            CONF_AREA_NOTIFICATIONS,
            {},
        )

        if not isinstance(current_notifications, Mapping):
            current_notifications = {}

        global_settings = get_global_settings(
            self._get_entry()
        )

        return self.async_show_form(
            step_id=step_id,
            data_schema=self._build_schema(
                current_data,
                current_notifications,
                global_settings,
            ),
            errors={
                "base": error,
            },
        )