"""Helpers for loading AreaGuard translations."""

from collections.abc import Mapping
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.translation import async_get_translations

from .const import DOMAIN


async def async_get_translation(
    hass: HomeAssistant,
    key: str,
    *,
    placeholders: Mapping[str, Any] | None = None,
) -> str:
    """Return a translated AreaGuard common string.

    Home Assistant loads the requested language and automatically seeds missing
    translation keys from the integration's English translation file.
    """

    language = (
        hass.config.language.replace("_", "-").split("-", maxsplit=1)[0].lower()
    )

    translations = await async_get_translations(
        hass,
        language,
        "common",
        {DOMAIN},
    )

    translation_key = f"component.{DOMAIN}.common.{key}"
    message = translations.get(translation_key, key)

    if placeholders:
        try:
            message = message.format(**placeholders)
        except (KeyError, ValueError):
            pass

    return message
