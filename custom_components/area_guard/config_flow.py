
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
    DEFAULT_BATTERY_WARNING,
    DEFAULT_BATTERY_CRITICAL,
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
        """Manage AreaGuard options."""

        if user_input is not None:
            self.hass.config_entries.async_update_entry(
                self.config_entry,
                title=user_input[CONF_NAME],
            )

            return self.async_create_entry(
                title="",
                data=user_input,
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
            step_id="init",
            data_schema=data_schema,
        )
