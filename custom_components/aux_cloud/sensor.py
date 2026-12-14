"""Support for AUX Cloud sensors."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
import time
from typing import Any

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfEnergy,
    UnitOfFrequency,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfVolumeFlowRate,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .api.models import AuxDevice, EnergyStatistics
from .coordinator import AuxCloudConfigEntry
from .devices import (
    AC_TEMPERATURE_AMBIENT,
    AC_TEMPERATURE_TARGET,
    AUX_ERROR_FLAG,
    HP_AVG_COP,
    HP_AVG_HEATING_CAPACITY,
    HP_AVG_POWER_CONSUMPTION,
    HP_COMPRESSOR_CURRENT,
    HP_COMPRESSOR_FREQUENCY,
    HP_COP,
    HP_CURVE9_COLD_OUTDOOR,
    HP_CURVE9_COLD_WATER,
    HP_CURVE9_WARM_OUTDOOR,
    HP_CURVE9_WARM_WATER,
    HP_ENERGY_BACKUP_HEATER,
    HP_ENERGY_COOLING,
    HP_ENERGY_HEATING,
    HP_ENERGY_HOT_WATER,
    HP_ENERGY_TANK_HEATER,
    HP_ENERGY_TOTAL,
    HP_ENERGY_WATER_PUMP,
    HP_ERROR_CODE,
    HP_HEATER_TEMPERATURE_TARGET,
    HP_HEATING_CAPACITY,
    HP_HOT_WATER_TANK_TEMPERATURE,
    HP_HOT_WATER_TEMPERATURE_TARGET,
    HP_KEY_STATES_6,
    HP_OPERATING_MODE,
    HP_OPERATION,
    HP_OPERATION_DEFROST,
    HP_OPERATION_HEATING,
    HP_OPERATIONS,
    HP_OUTDOOR_TEMPERATURE,
    HP_OPERATION_HOT_WATER,
    HP_POWER_CONSUMPTION,
    HP_POWER_HEATER,
    HP_POWER_HEATING,
    HP_POWER_HOT_WATER,
    HP_PRIORITY,
    HP_RETURN_TEMPERATURE,
    HP_SUPPLY_TEMPERATURE,
    HP_WATER_FLOW,
    HP_ZONE1_ROOM_TEMPERATURE,
    HP_SETPOINT_LOCK_SENTINEL,
    HP_ZONE1_WATER_SETPOINT,
    HeatPumpHeaterTracker,
    decode_v3_hp_circuit,
    decode_v3_hp_compressor_current,
    decode_v3_hp_compressor_frequency,
    decode_v3_hp_curve9,
    decode_v3_hp_error_code,
    decode_v3_hp_operation,
    decode_v3_hp_return_temperature,
    decode_v3_hp_supply_temperature,
    decode_v3_hp_water_flow,
    decode_v3_hp_zone1_room_temperature,
    decode_v3_hp_outdoor_temperature,
    decode_v3_hp_zone1_water_setpoint,
    has_v3_hp_key_states,
    is_v3_heat_pump,
    is_v3_hp_switching,
)
from .entity import BaseEntity, setup_dynamic_entities, supported_entity_descriptions

PARALLEL_UPDATES = 0


def _scaled_param(device: AuxDevice, key: str, divisor: int = 10) -> float | int | None:
    """Return a scaled parameter or None when the cloud omitted it."""
    value = device.get("params", {}).get(key)
    return value / divisor if value is not None else None


@dataclass(frozen=True, kw_only=True)
class AuxSensorEntityDescription(SensorEntityDescription):
    """Describe an AUX sensor and how to derive its native value."""

    value_fn: Callable[[AuxDevice], Any]


@dataclass(frozen=True, kw_only=True)
class AuxEnergySensorEntityDescription(SensorEntityDescription):
    """Describe an AUX energy sensor and how to derive it from cloud history."""

    value_fn: Callable[[EnergyStatistics], float]


SENSORS = {
    AC_TEMPERATURE_AMBIENT: AuxSensorEntityDescription(
        key=AC_TEMPERATURE_AMBIENT,
        translation_key="ambient_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda d: _scaled_param(d, AC_TEMPERATURE_AMBIENT),
    ),
    HP_HOT_WATER_TANK_TEMPERATURE: AuxSensorEntityDescription(
        key=HP_HOT_WATER_TANK_TEMPERATURE,
        translation_key="water_tank_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda d: _scaled_param(
            d,
            HP_HOT_WATER_TANK_TEMPERATURE,
            10 if is_v3_heat_pump(d) else 1,
        ),
    ),
    HP_HOT_WATER_TEMPERATURE_TARGET: AuxSensorEntityDescription(
        key=HP_HOT_WATER_TEMPERATURE_TARGET,
        translation_key="hot_water_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda d: _scaled_param(d, HP_HOT_WATER_TEMPERATURE_TARGET),
    ),
    AC_TEMPERATURE_TARGET: AuxSensorEntityDescription(
        key=AC_TEMPERATURE_TARGET,
        translation_key="ac_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda d: _scaled_param(d, AC_TEMPERATURE_TARGET),
    ),
    HP_HEATER_TEMPERATURE_TARGET: AuxSensorEntityDescription(
        key=HP_HEATER_TEMPERATURE_TARGET,
        translation_key="hp_manual_heating_setpoint",
        entity_category=EntityCategory.DIAGNOSTIC,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda d: _scaled_param(d, HP_HEATER_TEMPERATURE_TARGET),
    ),
    AUX_ERROR_FLAG: AuxSensorEntityDescription(
        key=AUX_ERROR_FLAG,
        translation_key="err_flag",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: d.get("params", {}).get(AUX_ERROR_FLAG),
    ),
}


def _hp_power(key: str, translation_key: str) -> AuxSensorEntityDescription:
    """Describe a v3 heat-pump power reading reported in 0.01 kW."""
    return AuxSensorEntityDescription(
        key=key,
        translation_key=translation_key,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.KILO_WATT,
        suggested_display_precision=2,
        value_fn=lambda d: _scaled_param(d, key, 100),
    )


def _hp_cop(key: str, translation_key: str) -> AuxSensorEntityDescription:
    """Describe a v3 heat-pump coefficient of performance reported in 0.01."""
    return AuxSensorEntityDescription(
        key=key,
        translation_key=translation_key,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda d: _scaled_param(d, key, 100),
    )


def _hp_energy(key: str, translation_key: str) -> AuxSensorEntityDescription:
    """Describe a v3 heat-pump energy counter reported in whole kWh."""
    return AuxSensorEntityDescription(
        key=key,
        translation_key=translation_key,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_fn=lambda d: _numeric_param(d, key),
    )


def _hp_raw(key: str, translation_key: str) -> AuxSensorEntityDescription:
    """Describe an undocumented v3 heat-pump value exposed for diagnostics."""
    return AuxSensorEntityDescription(
        key=key,
        translation_key=translation_key,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: d.get("params", {}).get(key),
    )


def _hp_temperature(
    key: str, translation_key: str, decode: Callable[[dict[str, Any]], Any]
) -> AuxSensorEntityDescription:
    """Describe a temperature decoded from a v3 heat-pump status blob."""
    return AuxSensorEntityDescription(
        key=key,
        translation_key=translation_key,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda d: decode(d.get("params", {})),
    )


def _hp_curve9(key: str) -> AuxSensorEntityDescription:
    """Describe one point of the user-defined heating curve (a setting, no statistics)."""
    return AuxSensorEntityDescription(
        key=key,
        translation_key=key,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda d: decode_v3_hp_curve9(d.get("params", {}), key),
    )


def _hp_circuit_power(
    key: str, translation_key: str, circuit: str
) -> AuxSensorEntityDescription:
    """Describe the power drawn while the unit serves one circuit, else 0."""

    def value(device: AuxDevice) -> float | None:
        power = _scaled_param(device, HP_POWER_CONSUMPTION, 100)
        serving = decode_v3_hp_circuit(device.get("params", {}))
        if power is None or serving is None:
            return None
        return power if serving == circuit else 0.0

    return AuxSensorEntityDescription(
        key=key,
        translation_key=translation_key,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.KILO_WATT,
        suggested_display_precision=2,
        value_fn=value,
    )


def _numeric_param(device: AuxDevice, key: str) -> float | int | None:
    """Return a numeric parameter or None when missing or malformed."""
    value = device.get("params", {}).get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value


HP_V3_SENSORS = (
    _hp_power(HP_HEATING_CAPACITY, "hp_heating_capacity"),
    _hp_power(HP_POWER_CONSUMPTION, "hp_power_consumption"),
    _hp_cop(HP_COP, "hp_cop"),
    _hp_circuit_power(HP_POWER_HEATING, "hp_power_heating", HP_OPERATION_HEATING),
    _hp_circuit_power(
        HP_POWER_HOT_WATER, "hp_power_hot_water", HP_OPERATION_HOT_WATER
    ),
    AuxSensorEntityDescription(
        key=HP_POWER_HEATER,
        translation_key="hp_power_heater",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.KILO_WATT,
        suggested_display_precision=2,
        value_fn=lambda d: None,
    ),
    _hp_power(HP_AVG_HEATING_CAPACITY, "hp_avg_heating_capacity"),
    _hp_power(HP_AVG_POWER_CONSUMPTION, "hp_avg_power_consumption"),
    _hp_cop(HP_AVG_COP, "hp_avg_cop"),
    _hp_energy(HP_ENERGY_TOTAL, "hp_energy_total"),
    _hp_energy(HP_ENERGY_HEATING, "hp_energy_heating"),
    _hp_energy(HP_ENERGY_COOLING, "hp_energy_cooling"),
    _hp_energy(HP_ENERGY_HOT_WATER, "hp_energy_hot_water"),
    _hp_energy(HP_ENERGY_BACKUP_HEATER, "hp_energy_backup_heater"),
    _hp_energy(HP_ENERGY_TANK_HEATER, "hp_energy_tank_heater"),
    _hp_energy(HP_ENERGY_WATER_PUMP, "hp_energy_water_pump"),
    AuxSensorEntityDescription(
        key=HP_OUTDOOR_TEMPERATURE,
        translation_key="hp_outdoor_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda d: decode_v3_hp_outdoor_temperature(d.get("params", {})),
    ),
    AuxSensorEntityDescription(
        key=HP_OPERATION,
        translation_key="hp_operation",
        device_class=SensorDeviceClass.ENUM,
        options=list(HP_OPERATIONS),
        value_fn=lambda d: decode_v3_hp_operation(d.get("params", {})),
    ),
    AuxSensorEntityDescription(
        key=HP_ZONE1_WATER_SETPOINT,
        translation_key="hp_zone1_water_setpoint",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda d: decode_v3_hp_zone1_water_setpoint(d.get("params", {})),
    ),
    _hp_curve9(HP_CURVE9_COLD_OUTDOOR),
    _hp_curve9(HP_CURVE9_COLD_WATER),
    _hp_curve9(HP_CURVE9_WARM_OUTDOOR),
    _hp_curve9(HP_CURVE9_WARM_WATER),
    _hp_temperature(
        HP_SUPPLY_TEMPERATURE, "hp_supply_temperature", decode_v3_hp_supply_temperature
    ),
    _hp_temperature(
        HP_RETURN_TEMPERATURE, "hp_return_temperature", decode_v3_hp_return_temperature
    ),
    _hp_temperature(
        HP_ZONE1_ROOM_TEMPERATURE,
        "hp_zone1_room_temperature",
        decode_v3_hp_zone1_room_temperature,
    ),
    AuxSensorEntityDescription(
        key=HP_WATER_FLOW,
        translation_key="hp_water_flow",
        device_class=SensorDeviceClass.VOLUME_FLOW_RATE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfVolumeFlowRate.CUBIC_METERS_PER_HOUR,
        suggested_display_precision=2,
        value_fn=lambda d: decode_v3_hp_water_flow(d.get("params", {})),
    ),
    AuxSensorEntityDescription(
        key=HP_COMPRESSOR_FREQUENCY,
        translation_key="hp_compressor_frequency",
        device_class=SensorDeviceClass.FREQUENCY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        value_fn=lambda d: decode_v3_hp_compressor_frequency(d.get("params", {})),
    ),
    AuxSensorEntityDescription(
        key=HP_COMPRESSOR_CURRENT,
        translation_key="hp_compressor_current",
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        suggested_display_precision=1,
        value_fn=lambda d: decode_v3_hp_compressor_current(d.get("params", {})),
    ),
    AuxSensorEntityDescription(
        key=HP_ERROR_CODE,
        translation_key="hp_error_code",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: decode_v3_hp_error_code(d.get("params", {})),
    ),
    _hp_raw(HP_OPERATING_MODE, "hp_operating_mode"),
    _hp_raw(HP_PRIORITY, "hp_priority"),
    _hp_raw(HP_KEY_STATES_6, "hp_key_states_6"),
)


ENERGY_SENSORS = (
    AuxEnergySensorEntityDescription(
        key="energy_total",
        translation_key="energy_total",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=2,
        value_fn=lambda statistics: statistics.total_kwh,
    ),
    AuxEnergySensorEntityDescription(
        key="energy_today",
        translation_key="energy_today",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=2,
        value_fn=lambda statistics: statistics.energy_for_day(dt_util.now().date()),
    ),
)


async def async_setup_entry(
    _hass: HomeAssistant,
    entry: AuxCloudConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up AUX Cloud sensors."""
    coordinator = entry.runtime_data

    def entities_for_device(device: AuxDevice) -> list[AuxCloudSensor]:
        return [
            AuxCloudSensor(
                coordinator,
                device["endpointId"],
                entity,
            )
            for entity in supported_entity_descriptions(device, SENSORS.values())
        ]

    def energy_entities_for_device(device: AuxDevice) -> list[AuxEnergySensor]:
        return [
            AuxEnergySensor(coordinator, device["endpointId"], entity)
            for entity in ENERGY_SENSORS
        ]

    def hp_v3_entities_for_device(device: AuxDevice) -> list[AuxCloudSensor]:
        return [
            HP_V3_SENSOR_CLASSES.get(entity.key, AuxCloudSensor)(
                coordinator, device["endpointId"], entity
            )
            for entity in HP_V3_SENSORS
        ]

    def has_energy_history(device: AuxDevice) -> bool:
        return coordinator.get_energy_statistics(device["endpointId"]) is not None

    setup_dynamic_entities(entry, coordinator, async_add_entities, entities_for_device)
    setup_dynamic_entities(
        entry,
        coordinator,
        async_add_entities,
        energy_entities_for_device,
        device_ready=has_energy_history,
    )
    # The protocol version is only known once the device answered, so v3
    # telemetry entities are added on the first publication that confirms it.
    setup_dynamic_entities(
        entry,
        coordinator,
        async_add_entities,
        hp_v3_entities_for_device,
        device_ready=is_v3_heat_pump,
    )


class AuxCloudSensor(BaseEntity, SensorEntity):
    """Representation of an AUX Cloud temperature sensor."""

    entity_description: AuxSensorEntityDescription

    @property
    def native_value(self) -> Any:
        """Return the state of the sensor."""
        return self.entity_description.value_fn(self._device)


class AuxEnergySensor(BaseEntity, SensorEntity):
    """Energy consumption reported by the AUX Cloud statistics service."""

    entity_description: AuxEnergySensorEntityDescription

    @property
    def available(self) -> bool:
        """Return whether the cloud still holds energy history for the device."""
        return (
            super().available
            and self.coordinator.get_energy_statistics(self._device_id) is not None
        )

    @property
    def native_value(self) -> float | None:
        """Return the consumption derived from the cloud history."""
        statistics = self.coordinator.get_energy_statistics(self._device_id)
        if statistics is None:
            return None
        return self.entity_description.value_fn(statistics)


# Readings computed by the unit from water flow x (supply - return). Right
# after a valve changeover or a defrost the two sensors see water from
# different circuits and the result is meaningless (spikes above 40 kW).
HP_TRANSITION_HOLD = timedelta(seconds=120)
# Never hide readings longer than this, in case the flags mean something else.
HP_MAX_HOLD = timedelta(minutes=10)
# An instantaneous COP above this is a changeover artefact, not real output.
HP_MAX_PLAUSIBLE_COP = 8.0


class _HeatPumpPhaseTracker:
    """Remember when the v3 heat pump last changed what it is doing."""

    def __init__(self) -> None:
        self._operation: str | None = None
        self._seen = False
        self._changed_at: datetime | None = None

    def is_settled(self, params: dict[str, Any], now: datetime) -> bool:
        """Return whether flow-based readings can be trusted right now."""
        operation = decode_v3_hp_operation(params)
        if operation != self._operation:
            if self._seen:
                self._changed_at = now
            self._operation = operation
        self._seen = True
        if operation is None or operation == HP_OPERATION_DEFROST:
            return False
        if is_v3_hp_switching(params):
            return False
        return self._changed_at is None or now - self._changed_at >= HP_TRANSITION_HOLD


class AuxHeatPumpSteadySensor(AuxCloudSensor):
    """Flow-based heat-pump reading held at its last trusted value in transients."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialize the sensor and evaluate the current snapshot."""
        super().__init__(*args, **kwargs)
        self._tracker = _HeatPumpPhaseTracker()
        self._hold_since: datetime | None = None
        self._attr_native_value = None
        self._update_value()

    @property
    def native_value(self) -> Any:
        """Return the last trusted reading."""
        return self._attr_native_value

    def _is_trusted(self, params: dict[str, Any], now: datetime) -> bool:
        if not has_v3_hp_key_states(params):
            return True
        settled = self._tracker.is_settled(params, now)
        cop = _scaled_param(self._device, HP_COP, 100)
        return settled and (cop is None or cop <= HP_MAX_PLAUSIBLE_COP)

    def _update_value(self) -> None:
        params = self._get_device_params()
        now = dt_util.utcnow()
        raw = self.entity_description.value_fn(self._device)
        if self._is_trusted(params, now):
            self._hold_since = None
            self._attr_native_value = raw
            return
        if self._hold_since is None:
            self._hold_since = now
        if self._attr_native_value is None or now - self._hold_since > HP_MAX_HOLD:
            self._attr_native_value = raw

    @callback
    def _handle_coordinator_update(self) -> None:
        """Re-evaluate the reading on every coordinator publication."""
        self._device = self.coordinator.get_device_by_endpoint_id(self._device_id) or {}
        self._update_value()
        self.async_write_ha_state()


class AuxHeatPumpHeatingSetpointSensor(AuxCloudSensor, RestoreSensor):
    """Effective space-heating water setpoint, updated only while heating.

    The same key_states field shows other values during hot-water cycles and
    the post-cycle compressor lock; those keep the last heating value.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialize the sensor and evaluate the current snapshot."""
        super().__init__(*args, **kwargs)
        self._attr_native_value = None
        self._update_value()

    @property
    def native_value(self) -> Any:
        """Return the last setpoint observed while space heating."""
        return self._attr_native_value

    async def async_added_to_hass(self) -> None:
        """Restore the last setpoint when the unit is not heating at startup."""
        await super().async_added_to_hass()
        if self._attr_native_value is None and (
            last := await self.async_get_last_sensor_data()
        ) is not None:
            self._attr_native_value = last.native_value

    def _update_value(self) -> None:
        params = self._get_device_params()
        value = self.entity_description.value_fn(self._device)
        if (
            value is not None
            and value != HP_SETPOINT_LOCK_SENTINEL
            and decode_v3_hp_operation(params) == HP_OPERATION_HEATING
            and not is_v3_hp_switching(params)
        ):
            self._attr_native_value = value

    @callback
    def _handle_coordinator_update(self) -> None:
        """Re-evaluate the setpoint on every coordinator publication."""
        self._device = self.coordinator.get_device_by_endpoint_id(self._device_id) or {}
        self._update_value()
        self.async_write_ha_state()


class AuxHeatPumpHeaterPowerSensor(AuxCloudSensor):
    """Backup-heater draw from the unit's heater flag and stage bits."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialize the tracker from the current snapshot."""
        super().__init__(*args, **kwargs)
        self._tracker = HeatPumpHeaterTracker()
        self._observe()

    @property
    def native_value(self) -> float | None:
        """Return the heater's electrical draw."""
        return self._tracker.power_kw

    def _observe(self) -> None:
        self._tracker.update(
            self._get_device_params(),
            _scaled_param(self._device, HP_POWER_CONSUMPTION, 100),
            time.monotonic(),
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        """Feed every published snapshot to the tracker."""
        self._device = self.coordinator.get_device_by_endpoint_id(self._device_id) or {}
        self._observe()
        self.async_write_ha_state()


HP_V3_SENSOR_CLASSES: dict[str, type[AuxCloudSensor]] = {
    HP_POWER_HEATER: AuxHeatPumpHeaterPowerSensor,
    HP_HEATING_CAPACITY: AuxHeatPumpSteadySensor,
    HP_COP: AuxHeatPumpSteadySensor,
    HP_ZONE1_WATER_SETPOINT: AuxHeatPumpHeatingSetpointSensor,
}
