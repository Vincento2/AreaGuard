from homeassistant import config_entries, data_entry_flow
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers import area_registry as ar

import voluptuous as vol

from .const import (
    DOMAIN,
    CONF_AREA_ID,
    CONF_IS_CENTRAL,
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
from .helpers import get_entry_settings
from .translation_helper import async_get_translation


class AreaGuardConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle the initial setup of AreaGuard."""

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Create the options flow."""
        return AreaGuardOptionsFlow()

    async def async_step_user(self, user_input=None):
        """Select monitoring mode and area."""

        if user_input is not None:
            self._is_central = user_input[CONF_IS_CENTRAL]

            if self._is_central:
                self._area_id = None
            else:
                self._area_id = user_input[CONF_AREA_ID]

            return await self.async_step_name()

        data_schema = vol.Schema({
            vol.Required(
                CONF_IS_CENTRAL,
                default=False,
            ): selector.BooleanSelector(),

            data_entry_flow.Required(
                CONF_AREA_ID,
                visible={
                    "field": CONF_IS_CENTRAL,
                    "value": False,
                },
            ): selector.AreaSelector(),
        })

        return self.async_show_form(
            step_id="user",
            data_schema=data_schema,
        )

    async def async_step_name(self, user_input=None):
        """Set the AreaGuard name."""

        if self._is_central:
            suggested_name = await async_get_translation(
                self.hass,
                "central_instance_name",
            )
        else:
            area_registry = ar.async_get(self.hass)
            area = area_registry.async_get_area(self._area_id)
            suggested_name = (
                await async_get_translation(
                    self.hass,
                    "area_instance_name",
                    placeholders={"area": area.name},
                )
                if area
                else "AreaGuard"
            )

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

        errors = {}

        if user_input is not None:
            if user_input[CONF_BATTERY_CRITICAL] >= user_input[CONF_BATTERY_WARNING]:
                errors["base"] = "invalid_thresholds"
            else:
                self._battery_settings = user_input
                return await self.async_step_notifications()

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
            errors=errors,
        )

    async def async_step_notifications(self, user_input=None):
        """Configure notifications during initial setup."""

        if user_input is not None:
            data = {
                CONF_NAME: self._name,
                CONF_IS_CENTRAL: self._is_central,
                **self._battery_settings,
                **user_input,
            }

            if not self._is_central:
                data[CONF_AREA_ID] = self._area_id

            return self.async_create_entry(
                title=self._name,
                data=data,
            )

        notification_services = [
            {
                "label": f"notify.{service}",
                "value": f"notify.{service}",
            }
            for service in self.hass.services.async_services_for_domain(
                "notify"
            )
        ]

        data_schema = vol.Schema({
            vol.Required(
                CONF_NOTIFICATIONS_ENABLED,
                default=DEFAULT_NOTIFICATIONS_ENABLED,
            ): selector.BooleanSelector(),

            data_entry_flow.Required(
                CONF_NOTIFICATION_SERVICE,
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
                default=DEFAULT_NOTIFY_BATTERY_WARNING,
            ): selector.BooleanSelector(),

            vol.Required(
                CONF_NOTIFY_BATTERY_CRITICAL,
                default=DEFAULT_NOTIFY_BATTERY_CRITICAL,
            ): selector.BooleanSelector(),

            vol.Required(
                CONF_NOTIFY_OFFLINE,
                default=DEFAULT_NOTIFY_OFFLINE,
            ): selector.BooleanSelector(),

            vol.Required(
                CONF_NOTIFY_RECOVERY,
                default=DEFAULT_NOTIFY_RECOVERY,
            ): selector.BooleanSelector(),
        })

        return self.async_show_form(
            step_id="notifications",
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

        current_settings = {
            **self.config_entry.data,
            **self.config_entry.options,
        }

        is_central = current_settings.get(CONF_IS_CENTRAL, False)

        errors = {}

        if user_input is not None:
            if user_input[CONF_BATTERY_CRITICAL] >= user_input[CONF_BATTERY_WARNING]:
                errors["base"] = "invalid_thresholds"
            else:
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

        schema = {
            vol.Required(
                CONF_NAME,
                default=current_settings.get(CONF_NAME, "AreaGuard"),
            ): str,
        }

        if not is_central:
            schema[vol.Required(
                CONF_AREA_ID,
                default=current_settings.get(CONF_AREA_ID),
            )] = selector.AreaSelector()

        schema.update({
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
            data_schema=vol.Schema(schema),
            errors=errors,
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

        notification_services = [
            {
                "label": f"notify.{service}",
                "value": f"notify.{service}",
            }
            for service in self.hass.services.async_services_for_domain(
                "notify"
            )
        ]

        data_schema = vol.Schema({
            vol.Required(
                CONF_NOTIFICATIONS_ENABLED,
                default=current_settings.get(
                    CONF_NOTIFICATIONS_ENABLED,
                    DEFAULT_NOTIFICATIONS_ENABLED,
                ),
            ): selector.BooleanSelector(),

            data_entry_flow.Required(
                CONF_NOTIFICATION_SERVICE,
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

        current_settings = get_entry_settings(self.config_entry)

        notification_service = current_settings.get(
            CONF_NOTIFICATION_SERVICE
        )

        notifications_enabled = current_settings.get(
            CONF_NOTIFICATIONS_ENABLED,
            DEFAULT_NOTIFICATIONS_ENABLED,
        )

        if user_input is not None:

            if not notifications_enabled:
                return self.async_abort(
                    reason="notifications_disabled"
                )

            if not notification_service:
                return self.async_abort(
                    reason="no_notification_service"
                )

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
                "service": notification_service or "—"
            },
        )
