
"""Shared configuration helpers for AreaGuard."""

from collections.abc import Set
from typing import Any

from .const import (
    CONF_ENABLED_MODULES,
    DEFAULT_ENABLED_MODULES,
)


def get_entry_settings(entry) -> dict[str, Any]:
    """Return the effective AreaGuard settings."""

    return {
        **entry.data,
        **entry.options,
    }


def get_enabled_modules(entry) -> frozenset[str]:
    """Return the enabled monitoring modules for a config entry.

    Existing entries without an explicit module selection retain
    the default Battery Monitoring module.
    """

    settings = get_entry_settings(entry)

    configured_modules = settings.get(CONF_ENABLED_MODULES)

    if configured_modules is None:
        return DEFAULT_ENABLED_MODULES

    if isinstance(configured_modules, str):
        raise ValueError(
            f"'{CONF_ENABLED_MODULES}' must be a collection of module IDs"
        )

    if not isinstance(configured_modules, Set | list | tuple):
        raise ValueError(
            f"'{CONF_ENABLED_MODULES}' must be a collection of module IDs"
        )

    if not all(
        isinstance(module_id, str) and module_id
        for module_id in configured_modules
    ):
        raise ValueError(
            f"'{CONF_ENABLED_MODULES}' contains an invalid module ID"
        )

    return frozenset(configured_modules)
