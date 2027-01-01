
"""Shared immutable data models for AreaGuard."""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class EntityRecord:
    """Immutable snapshot of a Home Assistant entity registry entry."""

    registry_id: str
    entity_id: str
    unique_id: str
    domain: str
    platform: str

    config_entry_id: str | None = None
    config_subentry_id: str | None = None

    device_id: str | None = None
    area_id: str | None = None
    effective_area_id: str | None = None

    device_class: str | None = None
    original_device_class: str | None = None
    entity_category: str | None = None

    unit_of_measurement: str | None = None
    original_unit_of_measurement: str | None = None

    name: str | None = None
    original_name: str | None = None

    disabled_by: str | None = None
    hidden_by: str | None = None

    has_entity_name: bool = False
    supported_features: int = 0

    labels: frozenset[str] = field(default_factory=frozenset)


@dataclass(frozen=True, slots=True)
class DeviceRecord:
    """Immutable snapshot of a Home Assistant device registry entry."""

    device_id: str

    config_entry_id: str | None = None
    config_subentry_id: str | None = None

    name: str | None = None
    name_by_user: str | None = None

    manufacturer: str | None = None
    model: str | None = None
    model_id: str | None = None

    sw_version: str | None = None
    hw_version: str | None = None

    area_id: str | None = None
    effective_area_id: str | None = None

    disabled_by: str | None = None

    via_device_id: str | None = None
    parent_device_id: str | None = None

    entry_type: str | None = None

    labels: frozenset[str] = field(default_factory=frozenset)


@dataclass(frozen=True, slots=True)
class AreaRecord:
    """Immutable snapshot of a Home Assistant area registry entry."""

    area_id: str
    name: str

    floor_id: str | None = None

    aliases: frozenset[str] = field(default_factory=frozenset)
    labels: frozenset[str] = field(default_factory=frozenset)

    icon: str | None = None
    picture: str | None = None

    temperature_entity_id: str | None = None
    humidity_entity_id: str | None = None
    occupancy_entity_id: str | None = None
