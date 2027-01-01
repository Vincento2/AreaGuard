
"""Read-only inventory of Home Assistant registry data."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)

from .models import AreaRecord, DeviceRecord, EntityRecord


def _as_string(value: object | None) -> str | None:
    """Convert enum values and strings to a consistent string format."""

    if value is None:
        return None

    return str(getattr(value, "value", value))


def _freeze_index(
    index: dict[str, set[str]],
) -> Mapping[str, frozenset[str]]:
    """Create an immutable index."""

    return MappingProxyType({
        key: frozenset(values)
        for key, values in index.items()
    })


@dataclass(frozen=True, slots=True)
class Inventory:
    """Immutable snapshot of Home Assistant registry data."""

    _entities_by_id: Mapping[str, EntityRecord]
    _entities_by_device_id: Mapping[str, frozenset[str]]
    _entities_by_area_id: Mapping[str, frozenset[str]]

    _devices_by_id: Mapping[str, DeviceRecord]
    _devices_by_area_id: Mapping[str, frozenset[str]]

    _areas_by_id: Mapping[str, AreaRecord]

    def __post_init__(self) -> None:
        """Protect all mappings from external modification."""

        object.__setattr__(
            self,
            "_entities_by_id",
            MappingProxyType(dict(self._entities_by_id)),
        )
        object.__setattr__(
            self,
            "_entities_by_device_id",
            _freeze_index(dict(self._entities_by_device_id)),
        )
        object.__setattr__(
            self,
            "_entities_by_area_id",
            _freeze_index(dict(self._entities_by_area_id)),
        )
        object.__setattr__(
            self,
            "_devices_by_id",
            MappingProxyType(dict(self._devices_by_id)),
        )
        object.__setattr__(
            self,
            "_devices_by_area_id",
            _freeze_index(dict(self._devices_by_area_id)),
        )
        object.__setattr__(
            self,
            "_areas_by_id",
            MappingProxyType(dict(self._areas_by_id)),
        )

    @classmethod
    def from_home_assistant(cls, hass: HomeAssistant) -> "Inventory":
        """Build an inventory from the Home Assistant registries."""

        entity_registry = er.async_get(hass)
        device_registry = dr.async_get(hass)
        area_registry = ar.async_get(hass)

        entities_by_id: dict[str, EntityRecord] = {}
        entities_by_device_id: dict[str, set[str]] = {}
        entities_by_area_id: dict[str, set[str]] = {}

        devices_by_id: dict[str, DeviceRecord] = {}
        devices_by_area_id: dict[str, set[str]] = {}

        areas_by_id: dict[str, AreaRecord] = {}

        # Build entity records and their indexes.
        for entry in entity_registry.entities.values():
            record = EntityRecord(
                registry_id=entry.id,
                entity_id=entry.entity_id,
                unique_id=entry.unique_id,
                domain=entry.domain,
                platform=entry.platform,
                config_entry_id=entry.config_entry_id,
                config_subentry_id=entry.config_subentry_id,
                device_id=entry.device_id,
                area_id=entry.area_id,
                effective_area_id=er.async_get_effective_area_id(
                    hass,
                    entry,
                ),
                device_class=_as_string(entry.device_class),
                original_device_class=_as_string(
                    entry.original_device_class
                ),
                entity_category=_as_string(entry.entity_category),
                unit_of_measurement=entry.unit_of_measurement,
                original_unit_of_measurement=getattr(
                    entry,
                    "original_unit_of_measurement",
                    None,
                ),
                name=entry.name,
                original_name=entry.original_name,
                disabled_by=_as_string(entry.disabled_by),
                hidden_by=_as_string(entry.hidden_by),
                has_entity_name=entry.has_entity_name,
                supported_features=entry.supported_features,
                labels=frozenset(entry.labels),
            )

            entities_by_id[record.entity_id] = record

            if record.device_id is not None:
                entities_by_device_id.setdefault(
                    record.device_id,
                    set(),
                ).add(record.entity_id)

            if record.effective_area_id is not None:
                entities_by_area_id.setdefault(
                    record.effective_area_id,
                    set(),
                ).add(record.entity_id)

        # Build device records, including child devices.
        device_entries = (
            *device_registry.devices,
            *device_registry.child_devices,
        )

        for device_entry in device_entries:
            is_child = isinstance(
                device_entry,
                dr.ChildDeviceEntry,
            )

            if is_child:
                # Child devices do not own manufacturer/model metadata.
                # Avoid accessing compatibility-only attributes.
                manufacturer = None
                model = None
                model_id = None
                sw_version = None
                hw_version = None
                via_device_id = None
                entry_type = None
                parent_device_id = device_entry.parent_device_id

            else:
                manufacturer = device_entry.manufacturer
                model = device_entry.model
                model_id = device_entry.model_id
                sw_version = device_entry.sw_version
                hw_version = device_entry.hw_version
                via_device_id = device_entry.via_device_id
                entry_type = _as_string(device_entry.entry_type)
                parent_device_id = None

            record = DeviceRecord(
                device_id=device_entry.id,
                config_entry_id=device_entry.config_entry_id,
                config_subentry_id=device_entry.config_subentry_id,
                name=device_entry.name,
                name_by_user=device_entry.name_by_user,
                manufacturer=manufacturer,
                model=model,
                model_id=model_id,
                sw_version=sw_version,
                hw_version=hw_version,
                area_id=device_entry.area_id,
                effective_area_id=dr.async_get_effective_area_id(
                    hass,
                    device_entry,
                ),
                disabled_by=_as_string(device_entry.disabled_by),
                via_device_id=via_device_id,
                parent_device_id=parent_device_id,
                entry_type=entry_type,
                labels=frozenset(device_entry.labels),
            )

            devices_by_id[record.device_id] = record

            if record.effective_area_id is not None:
                devices_by_area_id.setdefault(
                    record.effective_area_id,
                    set(),
                ).add(record.device_id)

        # Build area records.
        for area_entry in area_registry.areas.values():
            record = AreaRecord(
                area_id=area_entry.id,
                name=area_entry.name,
                floor_id=area_entry.floor_id,
                aliases=frozenset(area_entry.aliases),
                labels=frozenset(area_entry.labels),
                icon=area_entry.icon,
                picture=area_entry.picture,
                temperature_entity_id=area_entry.temperature_entity_id,
                humidity_entity_id=area_entry.humidity_entity_id,
                # Optional for compatibility with Home Assistant versions
                # where this registry property is not yet available.
                occupancy_entity_id=getattr(
                    area_entry,
                    "occupancy_entity_id",
                    None,
                ),
            )

            areas_by_id[record.area_id] = record

        return cls(
            _entities_by_id=entities_by_id,
            _entities_by_device_id=entities_by_device_id,
            _entities_by_area_id=entities_by_area_id,
            _devices_by_id=devices_by_id,
            _devices_by_area_id=devices_by_area_id,
            _areas_by_id=areas_by_id,
        )

    def get_entity(self, entity_id: str) -> EntityRecord | None:
        """Return an entity by its entity ID."""

        return self._entities_by_id.get(entity_id)

    def get_device(self, device_id: str) -> DeviceRecord | None:
        """Return a device by its device ID."""

        return self._devices_by_id.get(device_id)

    def get_area(self, area_id: str) -> AreaRecord | None:
        """Return an area by its area ID."""

        return self._areas_by_id.get(area_id)

    def get_entities_for_device(
        self,
        device_id: str,
    ) -> tuple[EntityRecord, ...]:
        """Return all entities directly associated with a device."""

        entity_ids = self._entities_by_device_id.get(device_id, frozenset())

        return tuple(
            self._entities_by_id[entity_id]
            for entity_id in sorted(entity_ids)
        )

    def get_entities_for_area(
        self,
        area_id: str,
    ) -> tuple[EntityRecord, ...]:
        """Return all entities effectively assigned to an area."""

        entity_ids = self._entities_by_area_id.get(area_id, frozenset())

        return tuple(
            self._entities_by_id[entity_id]
            for entity_id in sorted(entity_ids)
        )

    def get_devices_for_area(
        self,
        area_id: str,
    ) -> tuple[DeviceRecord, ...]:
        """Return all devices effectively assigned to an area."""

        device_ids = self._devices_by_area_id.get(area_id, frozenset())

        return tuple(
            self._devices_by_id[device_id]
            for device_id in sorted(device_ids)
        )

    @property
    def entities(self) -> tuple[EntityRecord, ...]:
        """Return all entity records in deterministic order."""

        return tuple(
            self._entities_by_id[key]
            for key in sorted(self._entities_by_id)
        )

    @property
    def devices(self) -> tuple[DeviceRecord, ...]:
        """Return all device records in deterministic order."""

        return tuple(
            self._devices_by_id[key]
            for key in sorted(self._devices_by_id)
        )

    @property
    def areas(self) -> tuple[AreaRecord, ...]:
        """Return all area records in deterministic order."""

        return tuple(
            self._areas_by_id[key]
            for key in sorted(self._areas_by_id)
        )
