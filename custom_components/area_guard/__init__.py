
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .notifications import async_setup_notifications


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> bool:
    """Set up AreaGuard from a config entry."""

    await hass.config_entries.async_forward_entry_setups(
        entry,
        ["sensor"],
    )

    unsubscribe_notifications = await async_setup_notifications(
        hass,
        entry,
    )

    entry.async_on_unload(unsubscribe_notifications)

    entry.async_on_unload(
        entry.add_update_listener(async_reload_entry)
    )

    return True


async def async_reload_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> None:
    """Reload AreaGuard when options change."""

    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> bool:
    """Unload AreaGuard."""

    return await hass.config_entries.async_unload_platforms(
        entry,
        ["sensor"],
    )
