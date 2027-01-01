"""Runtime context for individual AreaGuard monitoring subentries."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry

from ..const import CONF_LEGACY_INSTANCE_ID, CONF_NAME
from .configuration import get_area_settings


@dataclass(frozen=True, slots=True)
class AreaGuardAreaContext:
    """Provide the effective configuration for one monitored area.

    The context deliberately exposes the same data/options interface used
    by the existing AreaGuard configuration helpers.

    This allows monitoring modules and notification handling to keep using
    get_entry_settings() without depending directly on ConfigSubentry.
    """

    entry_id: str
    subentry_id: str
    title: str
    data: Mapping[str, Any]
    options: Mapping[str, Any]


def create_area_context(
    entry: ConfigEntry,
    subentry: ConfigSubentry,
) -> AreaGuardAreaContext:
    """Create an effective runtime context for one area subentry."""

    settings = get_area_settings(entry, subentry)

    # Read the legacy ID directly from the original subentry data.
    # It is metadata and is intentionally not part of the effective
    # monitoring configuration returned by get_area_settings().
    subentry_data = subentry.data

    if not isinstance(subentry_data, Mapping):
        subentry_data = {}

    legacy_instance_id = subentry_data.get(
        CONF_LEGACY_INSTANCE_ID
    )

    instance_id = (
        legacy_instance_id
        if isinstance(legacy_instance_id, str)
        and legacy_instance_id
        else subentry.subentry_id
    )

    settings[CONF_NAME] = subentry.title

    if instance_id != subentry.subentry_id:
        settings[CONF_LEGACY_INSTANCE_ID] = instance_id

    return AreaGuardAreaContext(
        entry_id=instance_id,
        subentry_id=subentry.subentry_id,
        title=subentry.title,
        data=MappingProxyType(settings),
        options=MappingProxyType({}),
    )