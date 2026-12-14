"""Number platform for AUX Cloud."""

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import EntityCategory, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import AuxApiError
from .api.models import AuxDevice
from .coordinator import AuxCloudConfigEntry
from .devices import (
    AC_POWER_LIMIT,
    HP_CURVE9_BYTE_INDEX,
    HP_CURVE9_COLD_OUTDOOR,
    HP_CURVE9_COLD_WATER,
    HP_CURVE9_LIMITS,
    HP_CURVE9_WARM_OUTDOOR,
    HP_CURVE9_WARM_WATER,
    decode_v3_hp_curve9,
    is_v3_heat_pump,
)
from .entity import BaseEntity, setup_dynamic_entities, supported_entity_descriptions

PARALLEL_UPDATES = 0

POWER_LIMIT_DESCRIPTION = NumberEntityDescription(
    key=AC_POWER_LIMIT,
    native_max_value=90,
    native_min_value=0,
    native_step=1,
    native_unit_of_measurement="%",
    translation_key="aux_power_limit_percentage",
)


def _curve9_description(key: str) -> NumberEntityDescription:
    """Describe one editable point of the user-defined heating curve (TYPE-9)."""
    low, high = HP_CURVE9_LIMITS[key]
    return NumberEntityDescription(
        key=key,
        translation_key=key,
        device_class=NumberDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        native_min_value=low,
        native_max_value=high,
        native_step=1,
        mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG,
    )


CURVE9_DESCRIPTIONS = tuple(
    _curve9_description(key)
    for key in (
        HP_CURVE9_COLD_OUTDOOR,
        HP_CURVE9_COLD_WATER,
        HP_CURVE9_WARM_OUTDOOR,
        HP_CURVE9_WARM_WATER,
    )
)


async def async_setup_entry(
    _hass: HomeAssistant,
    entry: AuxCloudConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the AUX number platform."""
    coordinator = entry.runtime_data

    def entities_for_device(device: AuxDevice) -> list[NumberEntity]:
        entities: list[NumberEntity] = [
            AuxNumberEntity(
                coordinator,
                device["endpointId"],
                entity,
            )
            for entity in supported_entity_descriptions(
                device, (POWER_LIMIT_DESCRIPTION,)
            )
        ]
        if is_v3_heat_pump(device):
            entities.extend(
                AuxCurve9NumberEntity(coordinator, device["endpointId"], description)
                for description in CURVE9_DESCRIPTIONS
            )
        return entities

    setup_dynamic_entities(entry, coordinator, async_add_entities, entities_for_device)


class AuxNumberEntity(BaseEntity, NumberEntity):
    """AUX Cloud number entity."""

    @property
    def native_value(self) -> float | int | None:
        """Return the current native value of the number."""
        value = self._get_device_params().get(self.entity_description.key)
        return value if isinstance(value, (int, float)) else None

    async def async_set_native_value(self, value: float) -> None:
        """Set the native value of the number."""
        await self._set_device_params({self.entity_description.key: int(value)})


class AuxCurve9NumberEntity(BaseEntity, NumberEntity):
    """One point of the user-defined heating curve, stored in params_operate."""

    @property
    def native_value(self) -> int | None:
        """Return the point decoded from the settings block."""
        return decode_v3_hp_curve9(self._get_device_params(), self.entity_description.key)

    @property
    def available(self) -> bool:
        """Report unavailable until the settings block has been read."""
        return super().available and self.native_value is not None

    async def async_set_native_value(self, value: float) -> None:
        """Write the point after checking it keeps the curve well-formed."""
        key = self.entity_description.key
        new = int(round(value))
        params = self._get_device_params()
        points = {
            point: decode_v3_hp_curve9(params, point) for point in HP_CURVE9_BYTE_INDEX
        }
        if any(point is None for point in points.values()):
            raise HomeAssistantError("Curve points are not known yet; try again later")
        points[key] = new
        if points[HP_CURVE9_COLD_OUTDOOR] >= points[HP_CURVE9_WARM_OUTDOOR]:
            raise ServiceValidationError(
                "The cold point outdoor temperature must be lower than the warm one"
            )
        if points[HP_CURVE9_COLD_WATER] < points[HP_CURVE9_WARM_WATER]:
            raise ServiceValidationError(
                "The cold point water temperature must not be lower than the warm one"
            )
        try:
            await self.coordinator.async_set_params_operate_byte(
                self._device_id, HP_CURVE9_BYTE_INDEX[key], new
            )
        except AuxApiError as err:
            raise HomeAssistantError(str(err)) from err
