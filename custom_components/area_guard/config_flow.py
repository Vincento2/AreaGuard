"""Handle the AreaGuard main configuration and global options."""

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigSubentryFlow,
    FlowType,
    OptionsFlow,
    SOURCE_USER,
    SubentryFlowContext,
)
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    DOMAIN,
    CONF_BATTERY_CRITICAL,
    CONF_BATTERY_WARNING,
    CONF_ENABLED_MODULES,
    CONF_HEALTH_SCORE_ENABLED,
    CONF_MIGRATION_PENDING,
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
from .data.configuration import get_global_settings
from .data.migration import build_legacy_migration_plan
from .subentry_flow import AreaGuardAreaSubentryFlow
from .translation_helper import async_get_translation


_LOGGER = logging.getLogger(__name__)

MAIN_CONFIG_UNIQUE_ID = "area_guard_main"
FORM_BATTERY_MONITORING_ENABLED = "battery_monitoring_enabled"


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


class AreaGuardConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the AreaGuard main configuration."""

    VERSION = 1
    MINOR_VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the global options flow."""

        return AreaGuardOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls,
        config_entry: ConfigEntry,
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Return supported AreaGuard subentry types."""

        return {
            SUBENTRY_TYPE_AREA: AreaGuardAreaSubentryFlow,
        }

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ):
        """Create the main AreaGuard config entry immediately."""

        await self.async_set_unique_id(MAIN_CONFIG_UNIQUE_ID)
        self._abort_if_unique_id_configured()

        legacy_entries = [
            entry
            for entry in self.hass.config_entries.async_entries(DOMAIN)
            if entry.unique_id != MAIN_CONFIG_UNIQUE_ID
        ]

        if legacy_entries:
            try:
                migration_plan = build_legacy_migration_plan(
                    legacy_entries
                )
            except (TypeError, ValueError):
                _LOGGER.exception(
                    "Could not prepare the AreaGuard legacy migration"
                )

                return self.async_abort(
                    reason="migration_failed",
                )

            return self.async_create_entry(
                title="AreaGuard",
                data={
                    CONF_MIGRATION_PENDING: True,
                },
                options=migration_plan.global_options,
                subentries=migration_plan.subentries,
            )

        return self.async_create_entry(
            title="AreaGuard",
            data={},
            options={},
        )

    async def async_on_create_entry(self, result):
        """Start the first area flow after creating a fresh installation."""

        entry = result["result"]

        # Existing installations receive their subentries through the
        # migration plan. Their migration is performed during integration
        # setup, before monitoring starts.
        if (
            entry.data.get(CONF_MIGRATION_PENDING, False)
            or entry.subentries
        ):
            return result

        subentry_result = (
            await self.hass.config_entries.subentries.async_init(
                (
                    entry.entry_id,
                    SUBENTRY_TYPE_AREA,
                ),
                context=SubentryFlowContext(
                    source=SOURCE_USER,
                ),
            )
        )

        result["next_flow"] = (
            FlowType.CONFIG_SUBENTRIES_FLOW,
            subentry_result["flow_id"],
        )

        return result


class AreaGuardOptionsFlow(OptionsFlow):
    """Manage global AreaGuard settings."""

    async def async_step_init(self, user_input=None):
        """Show the global settings menu."""

        return self.async_show_menu(
            step_id="init",
            menu_options=[
                "monitoring",
                "notifications",
                "test_notification",
            ],
        )

    async def async_step_monitoring(self, user_input=None):
        """Manage global monitoring settings."""

        current_settings = get_global_settings(
            self.config_entry
        )

        errors = {}

        if user_input is not None:
            warning = user_input[CONF_BATTERY_WARNING]
            critical = user_input[CONF_BATTERY_CRITICAL]

            if critical >= warning:
                errors["base"] = "invalid_thresholds"

            else:
                enabled_modules = set(
                    current_settings[CONF_ENABLED_MODULES]
                )

                if user_input[FORM_BATTERY_MONITORING_ENABLED]:
                    enabled_modules.add(MODULE_BATTERY)
                else:
                    enabled_modules.discard(MODULE_BATTERY)

                options = dict(self.config_entry.options)

                options.update({
                    CONF_BATTERY_WARNING: warning,
                    CONF_BATTERY_CRITICAL: critical,
                    CONF_MONITOR_AVAILABILITY: user_input[
                        CONF_MONITOR_AVAILABILITY
                    ],
                    CONF_HEALTH_SCORE_ENABLED: user_input[
                        CONF_HEALTH_SCORE_ENABLED
                    ],
                    CONF_ENABLED_MODULES: sorted(enabled_modules),
                })

                return self.async_create_entry(
                    title="",
                    data=options,
                )

        data_schema = vol.Schema({
            vol.Required(
                FORM_BATTERY_MONITORING_ENABLED,
                default=(
                    MODULE_BATTERY
                    in current_settings[CONF_ENABLED_MODULES]
                ),
            ): selector.BooleanSelector(),

            vol.Required(
                CONF_BATTERY_WARNING,
                default=current_settings[CONF_BATTERY_WARNING],
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0,
                    max=100,
                    step=1,
                    mode=selector.NumberSelectorMode.SLIDER,
                    unit_of_measurement="%",
                )
            ),

            vol.Required(
                CONF_BATTERY_CRITICAL,
                default=current_settings[CONF_BATTERY_CRITICAL],
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0,
                    max=100,
                    step=1,
                    mode=selector.NumberSelectorMode.SLIDER,
                    unit_of_measurement="%",
                )
            ),

            vol.Required(
                CONF_MONITOR_AVAILABILITY,
                default=current_settings[CONF_MONITOR_AVAILABILITY],
            ): selector.BooleanSelector(),

            vol.Required(
                CONF_HEALTH_SCORE_ENABLED,
                default=current_settings[CONF_HEALTH_SCORE_ENABLED],
            ): selector.BooleanSelector(),
        })

        return self.async_show_form(
            step_id="monitoring",
            data_schema=data_schema,
            errors=errors,
        )

    async def async_step_notifications(self, user_input=None):
        """Select the global or per-area notification mode."""

        current_settings = get_global_settings(
            self.config_entry
        )

        if user_input is not None:
            mode = user_input[CONF_NOTIFICATION_MODE]

            options = dict(self.config_entry.options)
            options[CONF_NOTIFICATION_MODE] = mode

            if mode == NOTIFICATION_MODE_PER_AREA:
                return self.async_create_entry(
                    title="",
                    data=options,
                )

            self._notification_options = options

            return await self.async_step_global_notifications()

        global_label = await async_get_translation(
            self.hass,
            "notification_mode_global",
        )

        area_label = await async_get_translation(
            self.hass,
            "notification_mode_per_area",
        )

        data_schema = vol.Schema({
            vol.Required(
                CONF_NOTIFICATION_MODE,
                default=current_settings[CONF_NOTIFICATION_MODE],
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        {
                            "label": global_label,
                            "value": NOTIFICATION_MODE_GLOBAL,
                        },
                        {
                            "label": area_label,
                            "value": NOTIFICATION_MODE_PER_AREA,
                        },
                    ],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
        })

        return self.async_show_form(
            step_id="notifications",
            data_schema=data_schema,
        )

    async def async_step_global_notifications(self, user_input=None):
        """Manage the global notification profile."""

        current_settings = get_global_settings(
            self.config_entry
        )

        errors = {}

        if user_input is not None:
            notifications_enabled = user_input[
                CONF_NOTIFICATIONS_ENABLED
            ]

            notification_service = user_input.get(
                CONF_NOTIFICATION_SERVICE
            )

            if notifications_enabled and not notification_service:
                errors["base"] = "no_notification_service"

            else:
                options = getattr(
                    self,
                    "_notification_options",
                    dict(self.config_entry.options),
                )

                options = dict(options)

                options.update({
                    CONF_NOTIFICATION_MODE: NOTIFICATION_MODE_GLOBAL,
                    CONF_NOTIFICATIONS_ENABLED: notifications_enabled,
                    CONF_NOTIFICATION_SERVICE: (
                        notification_service
                        if notifications_enabled
                        else None
                    ),
                    CONF_NOTIFY_BATTERY_WARNING: user_input[
                        CONF_NOTIFY_BATTERY_WARNING
                    ],
                    CONF_NOTIFY_BATTERY_CRITICAL: user_input[
                        CONF_NOTIFY_BATTERY_CRITICAL
                    ],
                    CONF_NOTIFY_OFFLINE: user_input[
                        CONF_NOTIFY_OFFLINE
                    ],
                    CONF_NOTIFY_RECOVERY: user_input[
                        CONF_NOTIFY_RECOVERY
                    ],
                })

                return self.async_create_entry(
                    title="",
                    data=options,
                )

        notification_services = _get_notification_service_options(
            self.hass,
            current_settings[CONF_NOTIFICATION_SERVICE],
        )

        data_schema = vol.Schema({
            vol.Required(
                CONF_NOTIFICATIONS_ENABLED,
                default=current_settings[CONF_NOTIFICATIONS_ENABLED],
            ): selector.BooleanSelector(),

            vol.Optional(
                CONF_NOTIFICATION_SERVICE,
                default=current_settings[CONF_NOTIFICATION_SERVICE],
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=notification_services,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),

            vol.Required(
                CONF_NOTIFY_BATTERY_WARNING,
                default=current_settings[CONF_NOTIFY_BATTERY_WARNING],
            ): selector.BooleanSelector(),

            vol.Required(
                CONF_NOTIFY_BATTERY_CRITICAL,
                default=current_settings[CONF_NOTIFY_BATTERY_CRITICAL],
            ): selector.BooleanSelector(),

            vol.Required(
                CONF_NOTIFY_OFFLINE,
                default=current_settings[CONF_NOTIFY_OFFLINE],
            ): selector.BooleanSelector(),

            vol.Required(
                CONF_NOTIFY_RECOVERY,
                default=current_settings[CONF_NOTIFY_RECOVERY],
            ): selector.BooleanSelector(),
        })

        return self.async_show_form(
            step_id="global_notifications",
            data_schema=data_schema,
            errors=errors,
        )

    async def async_step_test_notification(self, user_input=None):
        """Send a test notification using the global profile."""

        settings = get_global_settings(
            self.config_entry
        )

        if (
            settings[CONF_NOTIFICATION_MODE]
            == NOTIFICATION_MODE_PER_AREA
        ):
            return self.async_abort(
                reason="notifications_are_per_area"
            )

        if not settings[CONF_NOTIFICATIONS_ENABLED]:
            return self.async_abort(
                reason="notifications_disabled"
            )

        notification_service = settings.get(
            CONF_NOTIFICATION_SERVICE
        )

        if (
            not isinstance(notification_service, str)
            or "." not in notification_service
        ):
            return self.async_abort(
                reason="no_notification_service"
            )

        if user_input is not None:
            domain, service = notification_service.split(".", 1)

            title = await async_get_translation(
                self.hass,
                "test_notification_title",
            )

            message = await async_get_translation(
                self.hass,
                "test_notification_message",
            )

            await self.hass.services.async_call(
                domain,
                service,
                {
                    "title": title,
                    "message": message,
                },
                blocking=True,
            )

            return self.async_abort(
                reason="test_notification_sent"
            )

        return self.async_show_form(
            step_id="test_notification",
            data_schema=vol.Schema({}),
            description_placeholders={
                "service": notification_service,
            },
        )