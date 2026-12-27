
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers import area_registry as ar

import voluptuous as vol

from .const import (
    DOMAIN,
    CONF_AREA_ID,
    CONF_NAME,
    CONF_BATTERY_WARNING,
    CONF_BATTERY_CRITICAL,
    CONF_MONITOR_AVAILABILITY,
    CONF_NOTIFICATIONS_ENABLED,
    CONF_NOTIFICATION_SERVICE,
    CONF_NOTIFY_BATTERY_WARNING,
    CONF_NOTIFY_BATTERY_CRITICAL,
    CONF_NOTIFY_OFFLINE,
    CONF_NOTIFY_RECOVERY,
    DEFAULT_BATTERY_WARNING,
    DEFAULT_BATTERY_CRITICAL,
    DEFAULT_NOTIFICATIONS_ENABLED,
    DEFAULT_NOTIFY_BATTERY_WARNING,
    DEFAULT_NOTIFY_BATTERY_CRITICAL,
    DEFAULT_NOTIFY_OFFLINE,
    DEFAULT_NOTIFY_RECOVERY,
)


class AreaGuardConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle the initial setup of AreaGuard."""

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Create the options flow."""
        return AreaGuardOptionsFlow()

    async def async_step_user(self, user_input=None):
        """Select the Home Assistant area."""

        if user_input is not None:
            self._area_id = user_input[CONF_AREA_ID]
            return await self.async_step_name()

        data_schema = vol.Schema({
            vol.Required(CONF_AREA_ID): selector.AreaSelector(),
        })

        return self.async_show_form(
            step_id="user",
            data_schema=data_schema,
        )

    async def async_step_name(self, user_input=None):
        """Set the AreaGuard name."""

        area_registry = ar.async_get(self.hass)
        area = area_registry.async_get_area(self._area_id)

        suggested_name = f"AreaGuard - {area.name}"

        if user_input is not None:
            self._name = user_input[CONF_NAME]
            return await self.async_step_battery()

        data_schema = vol.Schema({
            vol.Required(
                CONF_NAME,
                default=suggested_name,
            ): str,
        })

        return self.async_show_form(
            step_id="name",
            data_schema=data_schema,
        )

    async def async_step_battery(self, user_input=None):
        """Configure battery thresholds and availability monitoring."""

        if user_input is not None:
            return self.async_create_entry(
                title=self._name,
                data={
                    CONF_NAME: self._name,
                    CONF_AREA_ID: self._area_id,
                    CONF_BATTERY_WARNING: user_input[CONF_BATTERY_WARNING],
                    CONF_BATTERY_CRITICAL: user_input[CONF_BATTERY_CRITICAL],
                    CONF_MONITOR_AVAILABILITY: user_input[
                        CONF_MONITOR_AVAILABILITY
                    ],
                },
            )

        data_schema = vol.Schema({
            vol.Required(
                CONF_BATTERY_WARNING,
                default=DEFAULT_BATTERY_WARNING,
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
                default=DEFAULT_BATTERY_CRITICAL,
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
                default=True,
            ): selector.BooleanSelector(),
        })

        return self.async_show_form(
            step_id="battery",
            data_schema=data_schema,
        )


class AreaGuardOptionsFlow(config_entries.OptionsFlow):
    """Handle AreaGuard options."""

    async def async_step_init(self, user_input=None):
        """Show the main options menu."""

        return self.async_show_menu(
            step_id="init",
            menu_options=[
                "general",
                "notifications",
            ],
        )

    async def async_step_general(self, user_input=None):
        """Manage general AreaGuard settings."""

        if user_input is not None:
            self.hass.config_entries.async_update_entry(
                self.config_entry,
                title=user_input[CONF_NAME],
            )

            return self.async_create_entry(
                title="",
                data={
                    **self.config_entry.options,
                    **user_input,
                },
            )

        current_settings = {
            **self.config_entry.data,
            **self.config_entry.options,
        }

        data_schema = vol.Schema({
            vol.Required(
                CONF_NAME,
                default=current_settings.get(CONF_NAME, "AreaGuard"),
            ): str,

            vol.Required(
                CONF_AREA_ID,
                default=current_settings.get(CONF_AREA_ID),
            ): selector.AreaSelector(),

            vol.Required(
                CONF_BATTERY_WARNING,
                default=current_settings.get(
                    CONF_BATTERY_WARNING,
                    DEFAULT_BATTERY_WARNING,
                ),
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
                default=current_settings.get(
                    CONF_BATTERY_CRITICAL,
                    DEFAULT_BATTERY_CRITICAL,
                ),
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
                default=current_settings.get(
                    CONF_MONITOR_AVAILABILITY,
                    True,
                ),
            ): selector.BooleanSelector(),
        })

        return self.async_show_form(
            step_id="general",
            data_schema=data_schema,
        )

    async def async_step_notifications(self, user_input=None):
        """Show the notification submenu."""

        return self.async_show_menu(
            step_id="notifications",
            menu_options=[
                "notification_settings",
                "test_notification",
            ],
        )

    async def async_step_notification_settings(self, user_input=None):
        """Manage notification settings."""

        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={
                    **self.config_entry.options,
                    **user_input,
                },
            )

        current_settings = {
            **self.config_entry.data,
            **self.config_entry.options,
        }

        data_schema = vol.Schema({
            vol.Required(
                CONF_NOTIFICATIONS_ENABLED,
                default=current_settings.get(
                    CONF_NOTIFICATIONS_ENABLED,
                    DEFAULT_NOTIFICATIONS_ENABLED,
                ),
            ): selector.BooleanSelector(),

            vol.Optional(
                CONF_NOTIFICATION_SERVICE,
                default=current_settings.get(
                    CONF_NOTIFICATION_SERVICE,
                    "",
                ),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        {
                            "label": f"notify.{service}",
                            "value": f"notify.{service}",
                        }
                        for service in self.hass.services.async_services_for_domain(
                            "notify"
                        )
                    ],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),

            vol.Required(
                CONF_NOTIFY_BATTERY_WARNING,
                default=current_settings.get(
                    CONF_NOTIFY_BATTERY_WARNING,
                    DEFAULT_NOTIFY_BATTERY_WARNING,
                ),
            ): selector.BooleanSelector(),

            vol.Required(
                CONF_NOTIFY_BATTERY_CRITICAL,
                default=current_settings.get(
                    CONF_NOTIFY_BATTERY_CRITICAL,
                    DEFAULT_NOTIFY_BATTERY_CRITICAL,
                ),
            ): selector.BooleanSelector(),

            vol.Required(
                CONF_NOTIFY_OFFLINE,
                default=current_settings.get(
                    CONF_NOTIFY_OFFLINE,
                    DEFAULT_NOTIFY_OFFLINE,
                ),
            ): selector.BooleanSelector(),

            vol.Required(
                CONF_NOTIFY_RECOVERY,
                default=current_settings.get(
                    CONF_NOTIFY_RECOVERY,
                    DEFAULT_NOTIFY_RECOVERY,
                ),
            ): selector.BooleanSelector(),
        })

        return self.async_show_form(
            step_id="notification_settings",
            data_schema=data_schema,
        )

    async def async_step_test_notification(self, user_input=None):
        """Send a test notification."""

        current_settings = {
            **self.config_entry.data,
            **self.config_entry.options,
        }

        notification_service = current_settings.get(
            CONF_NOTIFICATION_SERVICE
        )

        notifications_enabled = current_settings.get(
            CONF_NOTIFICATIONS_ENABLED,
            DEFAULT_NOTIFICATIONS_ENABLED,
        )

        if user_input is not None:

            if not notification_service:
                return self.async_show_form(
                    step_id="test_notification",
                    data_schema=vol.Schema({}),
                    errors={
                        "base": "no_notification_service"
                    },
                )

            if not notifications_enabled:
                return self.async_show_form(
                    step_id="test_notification",
                    data_schema=vol.Schema({}),
                    errors={
                        "base": "notifications_disabled"
                    },
                )

            domain, service = notification_service.split(".", 1)

            language = self.hass.config.language.split("-")[0]

            test_messages = {
                "de": "Die Testbenachrichtigung wurde erfolgreich gesendet.",
                "en": "The test notification was sent successfully.",
            }

            message = test_messages.get(
                language,
                test_messages["en"],
            )

            await self.hass.services.async_call(
                domain,
                service,
                {
                    "title": "AreaGuard",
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
                "service": notification_service or "—"
            },
        )
