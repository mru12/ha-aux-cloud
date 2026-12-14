"""Public AUX device definitions, capabilities, and parameter rules."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from .api.models import AuxDevice
from .device_metadata import get_protocol_version

# Common constants
AUX_MODE = "ac_mode"

AUX_ECOMODE = "ecomode"
AUX_ECOMODE_OFF = {AUX_ECOMODE: 0}
AUX_ECOMODE_ON = {AUX_ECOMODE: 1}
AUX_ERROR_FLAG = "err_flag"

# AC constants
AC_POWER = "pwr"
AC_POWER_OFF = {AC_POWER: 0}
AC_POWER_ON = {AC_POWER: 1}

AC_TEMPERATURE_TARGET = "temp"
AC_TEMPERATURE_AMBIENT = "envtemp"
AC_TEMPERATURE_UNIT = "tempunit"
AC_TEMPERATURE_DECIMAL = "ac_tempdec"
AC_TEMPERATURE_CONVERSION = "ac_tempconvert"

AC_MODE_COOLING = 0
AC_MODE_HEATING = 1
AC_MODE_DRY = 2
AC_MODE_FAN = 3
AC_MODE_AUTO = 4

AC_SWING_VERTICAL = "ac_vdir"
AC_SWING_VERTICAL_ON = {AC_SWING_VERTICAL: 1}
AC_SWING_VERTICAL_OFF = {AC_SWING_VERTICAL: 0}

AC_SWING_HORIZONTAL = "ac_hdir"
AC_SWING_HORIZONTAL_ON = {AC_SWING_HORIZONTAL: 1}
AC_SWING_HORIZONTAL_OFF = {AC_SWING_HORIZONTAL: 0}

AC_AUXILIARY_HEAT = "ac_astheat"

AC_CLEAN = "ac_clean"

AC_HEALTH = "ac_health"

AC_CHILD_LOCK = "childlock"

AC_COMFORTABLE_WIND = "comfwind"

AC_MILDEW_PROOF = "mldprf"

AC_SLEEP = "ac_slp"

AC_SCREEN_DISPLAY = "scrdisp"

AC_POWER_LIMIT = "pwrlimit"
AC_POWER_LIMIT_SWITCH = "pwrlimitswitch"

# This is a special parameter that allows for fetching envtemp from the AC.
AC_MODE_SPECIAL = "mode"

AC_FAN_SPEED = "ac_mark"
AC_FAN_AUTO = 0
AC_FAN_LOW = 1
AC_FAN_MEDIUM = 2
AC_FAN_HIGH = 3
AC_FAN_TURBO = 4
AC_FAN_MUTE = 5
AC_FAN_MEDIUM_LOW = 6
AC_FAN_MEDIUM_HIGH = 7


# Heat Pump constants
HP_MODE_COOLING = 1
HP_MODE_HEATING = 4

HP_HEATER_POWER = "ac_pwr"
HP_HEATER_POWER_OFF = {HP_HEATER_POWER: 0}
HP_HEATER_POWER_ON = {HP_HEATER_POWER: 1}

HP_HEATER_TEMPERATURE_TARGET = "ac_temp"

HP_HEATER_AUTO_WATER_TEMP = "hp_auto_wtemp"
"""
Auto water temperature control for heat pump.
    0 - Off
    1...8 - Predefined controls
    9 - User defined control - set manually on heat pump
"""

HP_WATER_POWER = "hp_pwr"
HP_WATER_POWER_OFF = {HP_WATER_POWER: 0}
HP_WATER_POWER_ON = {HP_WATER_POWER: 1}

HP_QUIET_MODE = "qtmode"

HP_HOT_WATER_TANK_TEMPERATURE = "hp_water_tank_temp"
HP_HOT_WATER_TEMPERATURE_TARGET = "hp_hotwater_temp"

HP_WATER_FAST_HOTWATER = "hp_fast_hotwater"
HP_WATER_FAST_HOTWATER_ON = {HP_WATER_FAST_HOTWATER: 1}
HP_WATER_FAST_HOTWATER_OFF = {HP_WATER_FAST_HOTWATER: 0}

# Heat pump (protocol v3+) telemetry. The relay pushes these values; powers are
# in 0.01 kW, COP values in 0.01 and energy counters in whole kWh.
HP_HEATING_CAPACITY = "machine_ability"
HP_POWER_CONSUMPTION = "consume_effi"
HP_COP = "energy_effi_ratio"
HP_AVG_HEATING_CAPACITY = "av_ability_one_hour"
HP_AVG_POWER_CONSUMPTION = "av_effi_one_hour"
HP_AVG_COP = "av_ratio_one_hour"
HP_ENERGY_TOTAL = "current_total_elec_num"
HP_ENERGY_HEATING = "hot_total_elec_num"
HP_ENERGY_COOLING = "cold_total_elec_num"
HP_ENERGY_HOT_WATER = "hotwater_total_elec_num"
HP_ENERGY_BACKUP_HEATER = "watermodule_heat_total_elec_num"
HP_ENERGY_TANK_HEATER = "watertank_heat_total_elec_num"
HP_ENERGY_WATER_PUMP = "water_pump_use_elec_num"
HP_ZONE2_POWER = "ac_pwr2"
HP_ZONE2_TEMPERATURE_TARGET = "ac_temp2"
HP_OPERATING_MODE = "hp_mode"
HP_PRIORITY = "prio"
HP_KEY_STATES = "key_states"
HP_KEY_STATES_6 = "key_states_6"
HP_ERROR_CODE = "ac_errcode2"
HP_SOFTWARE_VERSION = "softversion"
HP_HARDWARE_VERSION = "hardversion"
# Values decoded from the packed key_states snapshot (not cloud parameter names).
HP_OUTDOOR_TEMPERATURE = "hp_outdoor_temp"
HP_ZONE1_WATER_SETPOINT = "hp_zone1_water_setpoint"
HP_OPERATION = "hp_operation"
HP_COMMON_STATES = "common_states"
HP_SUPPLY_TEMPERATURE = "hp_supply_temp"
HP_RETURN_TEMPERATURE = "hp_return_temp"
HP_WATER_FLOW = "hp_water_flow"
HP_COMPRESSOR_FREQUENCY = "hp_compressor_frequency"
HP_COMPRESSOR_CURRENT = "hp_compressor_current"
HP_ZONE1_ROOM_TEMPERATURE = "hp_zone1_room_temp"
# Installer/curve settings block; only the user-defined curve (TYPE-9) bytes are decoded.
HP_PARAMS_OPERATE = "params_operate"
HP_CURVE9_COLD_OUTDOOR = "hp_curve9_cold_outdoor"
HP_CURVE9_COLD_WATER = "hp_curve9_cold_water"
HP_CURVE9_WARM_OUTDOOR = "hp_curve9_warm_outdoor"
HP_CURVE9_WARM_WATER = "hp_curve9_warm_water"
# params_operate byte offsets, matched against the AUX app on 2026-12-14:
# factory -5 -> 35 / +7 -> 28 became -9 -> 46 / +13 -> 31 in one save.
HP_CURVE9_BYTE_INDEX = {
    HP_CURVE9_COLD_WATER: 45,
    HP_CURVE9_WARM_WATER: 46,
    HP_CURVE9_COLD_OUTDOOR: 47,
    HP_CURVE9_WARM_OUTDOOR: 48,
}
# Hysteresis for restarting DHW heating (installer setting dTSDHW_ON): heating starts
# when the tank falls this many degrees below its target. Byte confirmed on
# 2026-12-12 by changing it 5 -> 8 on the wired controller.
HP_DHW_RESTART_DIFF = "hp_dhw_restart_diff"
# Length of the params_operate block seen on ACHP-H12/5R2HA-M; writes refuse other sizes.
HP_PARAMS_OPERATE_LENGTH = 204
# Ranges (C) the controller accepts for user-defined curve points: outdoor
# -35..35, water 25..60; also Tao_H > Tao_L and Tset_H > Tset_L.
HP_CURVE9_LIMITS = {
    HP_CURVE9_COLD_OUTDOOR: (-35, 35),
    HP_CURVE9_WARM_OUTDOOR: (-35, 35),
    HP_CURVE9_COLD_WATER: (25, 60),
    HP_CURVE9_WARM_WATER: (25, 60),
}
# Every params_operate byte Home Assistant reads or writes, and the accepted range.
HP_HEATING_CURVE = "hp_heating_curve"
HP_HEATING_CURVE_MANUAL = "manual"
HP_HEATING_CURVE_USER_DEFINED = "user_defined"
HP_HEATING_CURVE_STATES = (
    HP_HEATING_CURVE_MANUAL,
    *(f"type_{number}" for number in range(1, 9)),
    HP_HEATING_CURVE_USER_DEFINED,
)
HP_PARAMS_OPERATE_BYTES = {**HP_CURVE9_BYTE_INDEX, HP_DHW_RESTART_DIFF: 59}
HP_PARAMS_OPERATE_LIMITS = {**HP_CURVE9_LIMITS, HP_DHW_RESTART_DIFF: (2, 10)}
HP_POWER_HEATING = "hp_power_heating"
HP_POWER_HOT_WATER = "hp_power_hot_water"
# Key kept from the earlier estimate so the entity keeps its id and history.
HP_POWER_HEATER = "hp_power_heater_estimate"
# Live status blobs that the relay does not push; polled over HTTP instead.
HP_STATUS_QUERY = ("ver", HP_KEY_STATES, HP_COMMON_STATES)

HP_OPERATION_HEATING = "heating"
HP_OPERATION_HOT_WATER = "hot_water"
HP_OPERATION_DEFROST = "defrost"
HP_OPERATIONS = (HP_OPERATION_HEATING, HP_OPERATION_HOT_WATER, HP_OPERATION_DEFROST)

# key_states bytes 10-11 read 75.0 while the compressor is held at minimum for
# about three minutes after a hot-water cycle. It is not a target the unit
# regulates to, so it must not be reported as the heating setpoint.
HP_SETPOINT_LOCK_SENTINEL = 75.0

# key_states byte 7: low two bits select the circuit, bit 7 is set while the
# backup heater (IBH) runs. Byte 8 bit 5 is set for the whole defrost (reverse
# cycle). The heater usually joins 2-3 minutes into a defrost, once the water
# leaving the plate exchanger drops below 18 C, and stays on until it is back
# above 23 C, i.e. slightly past the end of the defrost.
_KS7_HEATER = 0x80
_KS7_CIRCUIT_MASK = 0x03
_KS7_CIRCUITS = {1: HP_OPERATION_HEATING, 2: HP_OPERATION_HOT_WATER}
_KS8_DEFROST = 0x20
# key_states byte 6: heating (0x08) and hot-water (0x01) demand bits. During a
# valve changeover both or neither are set for a few seconds.
_KS6_HEATING = 0x08
_KS6_HOT_WATER = 0x01

# Legacy heat-pump parameters that v3 devices replace with packed hex values
# (eco, mute, hp_auto_wtemp) or do not report at all. Their entities would stay
# unknown and send commands in the legacy format, so they are not created.
HP_V3_UNSUPPORTED_PARAMS = frozenset(
    (AUX_ECOMODE, HP_QUIET_MODE, HP_HEATER_AUTO_WATER_TEMP, AUX_ERROR_FLAG)
)

HP_V3_ENERGY_PARAMS = (
    HP_ENERGY_TOTAL,
    HP_ENERGY_HEATING,
    HP_ENERGY_COOLING,
    HP_ENERGY_HOT_WATER,
    HP_ENERGY_BACKUP_HEATER,
    HP_ENERGY_TANK_HEATER,
    HP_ENERGY_WATER_PUMP,
)

HEAT_PUMP_PRODUCT_IDS = ("000000000000000000000000c3aa0000",)

STANDARD_AC_PRODUCT_IDS = (
    "000000000000000000000000c0620000",
    "0000000000000000000000002a4e0000",
    "0000000000000000000000007faf0000",
    "00000000000000000000000082af0000",
)
TEMPDEC_AC_PRODUCT_IDS = ("0000000000000000000000001f620000",)
EXTENDED_FAN_AC_PRODUCT_IDS = (
    "00000000000000000000000028620000",
    "000000000000000000000000c5510000",
)
VRV_AC_PRODUCT_IDS = (
    "00000000000000000000000056ac0000",
    "000000000000000000000000a44e0000",
)
MULTI_SPLIT_AC_PRODUCT_IDS = ("00000000000000000000000045620000",)
SUBDEVICE_AC_PRODUCT_IDS = ("000000000000000000000000c9100100",)

AC_PARAMS = (
    AC_AUXILIARY_HEAT,
    AC_CLEAN,
    AC_SWING_HORIZONTAL,
    AC_HEALTH,
    AC_FAN_SPEED,
    AUX_MODE,
    AC_SLEEP,
    AC_SWING_VERTICAL,
    AUX_ECOMODE,
    AUX_ERROR_FLAG,
    AC_MILDEW_PROOF,
    AC_POWER,
    AC_SCREEN_DISPLAY,
    AC_TEMPERATURE_TARGET,
    AC_TEMPERATURE_AMBIENT,
    AC_POWER_LIMIT,
    AC_POWER_LIMIT_SWITCH,
    AC_CHILD_LOCK,
    AC_COMFORTABLE_WIND,
    "new_type",
    AC_TEMPERATURE_CONVERSION,
    AC_TEMPERATURE_DECIMAL,
    "sleepdiy",
    "ac_errcode1",
    AC_TEMPERATURE_UNIT,
    "tenelec",
)
AC_SPECIAL_PARAMS = (AC_MODE_SPECIAL,)

HP_PARAMS = (
    "ac_errcode1",
    AUX_MODE,
    HP_HEATER_POWER,
    HP_HEATER_TEMPERATURE_TARGET,
    AUX_ECOMODE,
    AUX_ERROR_FLAG,
    HP_HEATER_AUTO_WATER_TEMP,
    HP_WATER_FAST_HOTWATER,
    HP_HOT_WATER_TEMPERATURE_TARGET,
    HP_WATER_POWER,
    HP_QUIET_MODE,
)
HP_SPECIAL_PARAMS = (HP_HOT_WATER_TANK_TEMPERATURE,)

MULTI_SPLIT_PARAMS = tuple(
    param for param in AC_PARAMS if param not in {AC_POWER_LIMIT, AC_POWER_LIMIT_SWITCH}
)
SUBDEVICE_PARAMS = (
    AC_FAN_SPEED,
    AUX_MODE,
    AC_POWER,
    AC_SCREEN_DISPLAY,
    AC_SWING_HORIZONTAL,
    AC_SWING_VERTICAL,
    AC_TEMPERATURE_AMBIENT,
    AC_TEMPERATURE_TARGET,
    AC_TEMPERATURE_UNIT,
    AC_TEMPERATURE_DECIMAL,
    AC_TEMPERATURE_CONVERSION,
)

AC_WRITABLE_PARAMS = (
    AC_AUXILIARY_HEAT,
    AC_CHILD_LOCK,
    AC_CLEAN,
    AC_COMFORTABLE_WIND,
    AC_FAN_SPEED,
    AC_HEALTH,
    AC_MILDEW_PROOF,
    AC_POWER,
    AC_POWER_LIMIT,
    AC_POWER_LIMIT_SWITCH,
    AC_SCREEN_DISPLAY,
    AC_SLEEP,
    AC_SWING_HORIZONTAL,
    AC_SWING_VERTICAL,
    AC_TEMPERATURE_CONVERSION,
    AC_TEMPERATURE_DECIMAL,
    AC_TEMPERATURE_TARGET,
    AC_TEMPERATURE_UNIT,
    AUX_ECOMODE,
    AUX_MODE,
)
HP_WRITABLE_PARAMS = (
    AUX_ECOMODE,
    AUX_MODE,
    HP_HEATER_AUTO_WATER_TEMP,
    HP_HEATER_POWER,
    HP_HEATER_TEMPERATURE_TARGET,
    HP_HOT_WATER_TEMPERATURE_TARGET,
    HP_QUIET_MODE,
    HP_WATER_FAST_HOTWATER,
    HP_WATER_POWER,
    HP_PARAMS_OPERATE,
)

STANDARD_AC_MODES = (0, 1, 2, 3, 4)
NO_AUTO_AC_MODES = (0, 1, 2, 3)
STANDARD_FAN_SPEEDS = (0, 1, 2, 3, 4, 5)
EXTENDED_FAN_SPEEDS = (0, 1, 6, 2, 7, 3, 4, 5)
VRV_FAN_SPEEDS = (1, 2, 3)

V3_HEAT_PUMP_QUERIES = (
    ("ver",),
    HP_STATUS_QUERY,
    ("ver", "hp_auto_wtemp", "water_tank_dif", "eco"),
    ("ver", "mute"),
    ("ver", HP_PARAMS_OPERATE),
)


class DeviceType(StrEnum):
    """Device families exposed by the public AUX client contract."""

    AIR_CONDITIONER = "ac"
    HEAT_PUMP = "heat_pump"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class ProductProfile:
    """Capabilities and quirks for an AUX product family."""

    product_ids: tuple[str, ...]
    model_name: str
    params: tuple[str, ...]
    special_params: tuple[str, ...] = ()
    device_type: DeviceType = DeviceType.UNKNOWN
    writable_params: tuple[str, ...] = ()
    hvac_modes: tuple[int, ...] = ()
    fan_speeds: tuple[int, ...] = ()
    horizontal_swing: bool = False
    vertical_swing: bool = False
    half_degree_via_flag: bool = False

    def initial_param_queries(self, _device: AuxDevice) -> list[list[str]]:
        """Return HTTP parameter query batches used during device bootstrap."""
        if self.device_type is DeviceType.UNKNOWN:
            return []
        if self.device_type is DeviceType.HEAT_PUMP and is_v3_heat_pump(_device):
            return [list(query) for query in V3_HEAT_PUMP_QUERIES]
        if self.special_params:
            return [[], list(self.special_params)]
        return [[]]

    def prepare_command(
        self,
        _device: AuxDevice,
        params: list[str],
        vals: list[Any],
    ) -> tuple[list[str], list[Any]]:
        """Apply product-specific command adjustments before transport serialization."""
        prepared_params = list(params)
        prepared_vals = list(vals)
        if self.device_type is DeviceType.HEAT_PUMP:
            version = get_protocol_version(_device)
            if version is not None and "ver" not in prepared_params:
                prepared_params.append("ver")
                prepared_vals.append([{"idx": 1, "val": version}])
        return prepared_params, prepared_vals

    def fallback_param_queries(self, _device: AuxDevice) -> list[list[str]]:
        """Return alternate bootstrap queries after an unsupported primary GET."""
        if self.device_type is DeviceType.HEAT_PUMP and not is_v3_heat_pump(_device):
            return [list(query) for query in V3_HEAT_PUMP_QUERIES]
        return []

    def invalid_command_parameter(self, values: Mapping[str, Any]) -> str | None:
        """Return the first command parameter or value this profile rejects."""
        for param in values:
            if param not in self.writable_params:
                return param
        if self.device_type is DeviceType.AIR_CONDITIONER:
            return _invalid_ac_command_parameter(self, values)
        return None


def _ac_profile(
    product_ids: tuple[str, ...],
    *,
    model_name: str = "AUX Air Conditioner",
    params: tuple[str, ...] = AC_PARAMS,
    hvac_modes: tuple[int, ...] = STANDARD_AC_MODES,
    fan_speeds: tuple[int, ...] = STANDARD_FAN_SPEEDS,
    horizontal_swing: bool = True,
    vertical_swing: bool = True,
    half_degree_via_flag: bool = False,
) -> ProductProfile:
    """Build an AC profile from shared capabilities and explicit deviations."""
    return ProductProfile(
        product_ids=product_ids,
        model_name=model_name,
        params=params,
        special_params=AC_SPECIAL_PARAMS,
        device_type=DeviceType.AIR_CONDITIONER,
        writable_params=tuple(param for param in AC_WRITABLE_PARAMS if param in params),
        hvac_modes=hvac_modes,
        fan_speeds=fan_speeds,
        horizontal_swing=horizontal_swing,
        vertical_swing=vertical_swing,
        half_degree_via_flag=half_degree_via_flag,
    )


STANDARD_AC_PROFILE = _ac_profile(STANDARD_AC_PRODUCT_IDS)
TEMPDEC_AC_PROFILE = _ac_profile(
    TEMPDEC_AC_PRODUCT_IDS,
    half_degree_via_flag=True,
)
EXTENDED_FAN_AC_PROFILE = _ac_profile(
    EXTENDED_FAN_AC_PRODUCT_IDS,
    hvac_modes=NO_AUTO_AC_MODES,
    fan_speeds=EXTENDED_FAN_SPEEDS,
)
VRV_AC_PROFILE = _ac_profile(
    VRV_AC_PRODUCT_IDS,
    model_name="AUX VRV Air Conditioner",
    fan_speeds=VRV_FAN_SPEEDS,
    horizontal_swing=False,
)
MULTI_SPLIT_AC_PROFILE = _ac_profile(
    MULTI_SPLIT_AC_PRODUCT_IDS,
    model_name="AUX Multi-split Air Conditioner",
    params=MULTI_SPLIT_PARAMS,
    hvac_modes=NO_AUTO_AC_MODES,
    fan_speeds=EXTENDED_FAN_SPEEDS,
    half_degree_via_flag=True,
)
SUBDEVICE_AC_PROFILE = _ac_profile(
    SUBDEVICE_AC_PRODUCT_IDS,
    model_name="AUX Air Conditioner Sub-device",
    params=SUBDEVICE_PARAMS,
    hvac_modes=NO_AUTO_AC_MODES,
    fan_speeds=EXTENDED_FAN_SPEEDS,
    half_degree_via_flag=True,
)
HEAT_PUMP_PROFILE = ProductProfile(
    product_ids=HEAT_PUMP_PRODUCT_IDS,
    model_name="AUX Heat Pump",
    params=HP_PARAMS,
    special_params=HP_SPECIAL_PARAMS,
    device_type=DeviceType.HEAT_PUMP,
    writable_params=HP_WRITABLE_PARAMS,
)
DEFAULT_PROFILE = ProductProfile(
    product_ids=(),
    model_name="Unknown",
    params=(),
)

PRODUCT_PROFILES = (
    STANDARD_AC_PROFILE,
    TEMPDEC_AC_PROFILE,
    EXTENDED_FAN_AC_PROFILE,
    VRV_AC_PROFILE,
    MULTI_SPLIT_AC_PROFILE,
    SUBDEVICE_AC_PROFILE,
    HEAT_PUMP_PROFILE,
)
PROFILE_BY_PRODUCT_ID = {
    product_id: profile
    for profile in PRODUCT_PROFILES
    for product_id in profile.product_ids
}


def get_product_profile(product_id: str | None) -> ProductProfile:
    """Return the product profile for a product ID."""
    if product_id is None:
        return DEFAULT_PROFILE
    return PROFILE_BY_PRODUCT_ID.get(product_id, DEFAULT_PROFILE)


def get_device_profile(device: Mapping[str, Any]) -> ProductProfile:
    """Return the profile attached by the client, with a safe lookup fallback."""
    profile = device.get("profile")
    if isinstance(profile, ProductProfile):
        return profile
    product_id = device.get("productId")
    return get_product_profile(product_id if isinstance(product_id, str) else None)


def _invalid_ac_command_parameter(
    profile: ProductProfile, values: Mapping[str, Any]
) -> str | None:
    """Return the first invalid AC-specific command value."""
    mode = values.get(AUX_MODE)
    if mode is not None and mode not in profile.hvac_modes:
        return AUX_MODE
    fan_speed = values.get(AC_FAN_SPEED)
    if fan_speed is not None and fan_speed not in profile.fan_speeds:
        return AC_FAN_SPEED
    if AC_SWING_HORIZONTAL in values and not profile.horizontal_swing:
        return AC_SWING_HORIZONTAL
    if AC_SWING_VERTICAL in values and not profile.vertical_swing:
        return AC_SWING_VERTICAL
    return None


def encode_ac_temperature_command(
    device: AuxDevice, temperature_c: float
) -> dict[str, int]:
    """Encode a logical Celsius target using the AC Freedom wire format."""
    profile = get_device_profile(device)
    current_params = device.get("params", {})
    if current_params.get(AC_TEMPERATURE_UNIT) == 2:
        # AC Freedom truncates the Celsius conversion of Fahrenheit targets.
        target_x10 = int(temperature_c * 10)
        base = (target_x10 // 10) * 10
        return {
            AC_TEMPERATURE_TARGET: base,
            AC_TEMPERATURE_UNIT: 2,
            AC_TEMPERATURE_DECIMAL: 0,
            AC_TEMPERATURE_CONVERSION: target_x10 - base,
        }

    target_x10 = round(temperature_c * 10)
    if profile.half_degree_via_flag:
        base = (target_x10 // 10) * 10
        return {
            AC_TEMPERATURE_TARGET: base,
            AC_TEMPERATURE_DECIMAL: int(target_x10 - base >= 5),
        }

    return {AC_TEMPERATURE_TARGET: target_x10}


def is_v3_heat_pump(device: Mapping[str, Any]) -> bool:
    """Determine if a device is a v3 or later heat pump based on its metadata."""
    version = get_protocol_version(device)
    return bool(
        version is not None
        and version >= 3
        and device.get("productId") in HEAT_PUMP_PRODUCT_IDS
    )


def decode_v3_hp_tank_temp_from_key_states(key_states_hex: str) -> int | None:
    """Decode v3 heat-pump tank temperature from key_states into x10 Celsius."""
    if not key_states_hex or not isinstance(key_states_hex, str):
        return None

    try:
        raw = bytes.fromhex(key_states_hex)
        if len(raw) < 3:
            return None

        temp_c = raw[2] - 32
        if temp_c < -20 or temp_c > 120:
            return None

        return int(temp_c) * 10
    except ValueError:
        return None


def _key_states_bytes(params: Mapping[str, Any]) -> bytes | None:
    """Return the raw v3 key_states snapshot, if the cloud supplied one."""
    value = params.get(HP_KEY_STATES)
    if not isinstance(value, str) or not value:
        return None
    try:
        return bytes.fromhex(value)
    except ValueError:
        return None


def decode_v3_hp_outdoor_temperature(params: Mapping[str, Any]) -> int | None:
    """Decode the outdoor temperature (whole Celsius) from key_states byte 0."""
    raw = _key_states_bytes(params)
    if raw is None or len(raw) < 1:
        return None
    temp_c = raw[0] - 32
    return temp_c if -40 <= temp_c <= 60 else None


def decode_v3_hp_zone1_water_setpoint(params: Mapping[str, Any]) -> float | None:
    """Decode the raw key_states bytes 10-11 (C).

    Only while space heating is this the effective water setpoint (the weather
    curve value when active). During a hot-water cycle it shows the manual
    ac_temp, and HP_SETPOINT_LOCK_SENTINEL during the post-cycle compressor lock.
    """
    raw = _key_states_bytes(params)
    if raw is None or len(raw) < 12:
        return None
    value = int.from_bytes(raw[10:12], "little")
    return value / 10 if 0 < value <= 900 else None


def has_v3_hp_key_states(params: Mapping[str, Any]) -> bool:
    """Return whether the cloud supplied a usable key_states snapshot."""
    raw = _key_states_bytes(params)
    return raw is not None and len(raw) >= 12


def decode_v3_hp_operation(params: Mapping[str, Any]) -> str | None:
    """Decode what the unit is doing from key_states bytes 7 and 8.

    Byte 7 reads 0x15 for space heating and 0x16 for the hot-water tank (0x95
    with the backup heater on); a defrost only shows in byte 8.
    """
    raw = _key_states_bytes(params)
    if raw is None or len(raw) < 8:
        return None
    if len(raw) > 8 and raw[8] & _KS8_DEFROST:
        return HP_OPERATION_DEFROST
    return _KS7_CIRCUITS.get(raw[7] & _KS7_CIRCUIT_MASK)


def decode_v3_hp_heater_running(params: Mapping[str, Any]) -> bool | None:
    """Return whether the backup heater runs (key_states byte 7 bit 7)."""
    raw = _key_states_bytes(params)
    if raw is None or len(raw) < 8:
        return None
    return bool(raw[7] & _KS7_HEATER)


def decode_v3_hp_circuit(params: Mapping[str, Any]) -> str | None:
    """Decode which circuit the unit serves (also valid while defrosting)."""
    raw = _key_states_bytes(params)
    if raw is None or len(raw) < 8:
        return None
    return _KS7_CIRCUITS.get(raw[7] & _KS7_CIRCUIT_MASK)


def is_v3_hp_switching(params: Mapping[str, Any]) -> bool:
    """Return True while key_states byte 6 shows a circuit changeover."""
    raw = _key_states_bytes(params)
    if raw is None or len(raw) < 7:
        return False
    demand = raw[6] & (_KS6_HEATING | _KS6_HOT_WATER)
    return demand not in (_KS6_HEATING, _KS6_HOT_WATER)


# Packed temperatures are whole degrees stored as value + 32; -99 (sensor not
# fitted) therefore arrives as 189. Offsets and byte positions were matched
# against the service screens of the AUX app.
_TEMP_OFFSET = 32
_TEMP_ABSENT = (-99 + _TEMP_OFFSET) & 0xFF
# common_states byte positions.
_CS_SUPPLY = 2  # water leaving the unit, after the backup heater
_CS_RETURN = 4
_CS_FLOW = 10  # 0.01 m3/h
_CS_COMPRESSOR_FREQUENCY = 14  # Hz, running (byte 18 holds the target)
_CS_COMPRESSOR_CURRENT = 17  # 0.25 A, reported in whole amps
_CS_MIN_LENGTH = 43
# key_states byte 1: zone 1 room temperature (wired controller sensor).
_KS_ROOM = 1


def _packed_temperature(raw: int) -> int | None:
    """Decode a value + 32 packed temperature, None when the sensor is absent."""
    if raw == _TEMP_ABSENT:
        return None
    temp_c = raw - _TEMP_OFFSET
    return temp_c if -40 <= temp_c <= 100 else None


def _common_states_bytes(params: Mapping[str, Any]) -> bytes | None:
    """Return the raw v3 common_states snapshot, if usable."""
    value = params.get(HP_COMMON_STATES)
    if not isinstance(value, str) or not value:
        return None
    try:
        raw = bytes.fromhex(value)
    except ValueError:
        return None
    return raw if len(raw) >= _CS_MIN_LENGTH else None


def decode_v3_hp_supply_temperature(params: Mapping[str, Any]) -> int | None:
    """Decode the water temperature leaving the unit (C)."""
    raw = _common_states_bytes(params)
    return _packed_temperature(raw[_CS_SUPPLY]) if raw else None


def decode_v3_hp_return_temperature(params: Mapping[str, Any]) -> int | None:
    """Decode the water temperature returning to the unit (C)."""
    raw = _common_states_bytes(params)
    return _packed_temperature(raw[_CS_RETURN]) if raw else None


def decode_v3_hp_water_flow(params: Mapping[str, Any]) -> float | None:
    """Decode the water flow (m3/h)."""
    raw = _common_states_bytes(params)
    return raw[_CS_FLOW] / 100 if raw else None


def decode_v3_hp_compressor_frequency(params: Mapping[str, Any]) -> int | None:
    """Decode the running compressor frequency (Hz)."""
    raw = _common_states_bytes(params)
    return raw[_CS_COMPRESSOR_FREQUENCY] if raw else None


def decode_v3_hp_compressor_current(params: Mapping[str, Any]) -> float | None:
    """Decode the compressor current (A)."""
    raw = _common_states_bytes(params)
    return raw[_CS_COMPRESSOR_CURRENT] / 4 if raw else None


# common_states byte 43: backup heater stages switched on, bit 0 and bit 1,
# with these nominal powers on 9 kW heaters.
_CS_HEATER_STAGES = 43
HP_HEATER_STAGES_KW = (3.0, 6.0)
# The unit's own power reading rises by about 0.95x the nominal stage power
# (8.55 kW for both stages of a 9 kW heater).
HP_HEATER_DRAW_FACTOR = 0.95
_HEATER_STAGE_TOTALS = sorted(
    {
        sum(kw for bit, kw in enumerate(HP_HEATER_STAGES_KW) if mask & (1 << bit))
        for mask in range(1, 1 << len(HP_HEATER_STAGES_KW))
    }
)
# A stage switching shows up as a step of at least this much between two power
# pushes no more than _HEATER_MAX_GAP_S apart; the compressor ramps far slower.
_HEATER_STEP_KW = 2.5
_HEATER_MAX_GAP_S = 30.0


def decode_v3_hp_heater_stages(params: Mapping[str, Any]) -> float | None:
    """Return the nominal kW of the backup heater stages switched on."""
    raw = _common_states_bytes(params)
    if raw is None or len(raw) <= _CS_HEATER_STAGES:
        return None
    bits = raw[_CS_HEATER_STAGES]
    return sum(kw for bit, kw in enumerate(HP_HEATER_STAGES_KW) if bits & (1 << bit))


def _nearest_heater_stages(step_kw: float) -> float:
    """Return the stage combination whose draw best matches a power step."""
    nominal = abs(step_kw) / HP_HEATER_DRAW_FACTOR
    return min(_HEATER_STAGE_TOTALS, key=lambda total: abs(total - nominal))


class HeatPumpHeaterTracker:
    """Follow the backup heater stages between status polls.

    Whether the heater runs arrives with every push (key_states). The stage bits
    (common_states) only come with the status poll, so in between a whole-stage
    step in the pushed power reading is taken as a stage switching.
    """

    def __init__(self) -> None:
        """Start with the heater state unknown."""
        self.running: bool | None = None
        self.stages_kw = 0.0
        self._power: tuple[float, float] | None = None
        self._common_states: Any = None

    @property
    def power_kw(self) -> float | None:
        """Return the heater's electrical draw, None until its state is known."""
        if self.running is None:
            return None
        return round(self.stages_kw * HP_HEATER_DRAW_FACTOR, 2)

    def update(
        self, params: Mapping[str, Any], power_kw: float | None, now: float
    ) -> None:
        """Feed one device snapshot; now is a monotonic time in seconds."""
        step = self._power_step(power_kw, now)
        polled = None
        common_states = params.get(HP_COMMON_STATES)
        if common_states != self._common_states:
            self._common_states = common_states
            polled = decode_v3_hp_heater_stages(params)
        running = decode_v3_hp_heater_running(params)
        if running is None:
            return
        if not running:
            self.stages_kw = 0.0
        elif polled:
            self.stages_kw = polled
        elif not self.running:
            # Switched on before the next poll: size it from the power step.
            # Without one, assume every stage, as at the start of each defrost.
            if step is not None and step >= _HEATER_STEP_KW:
                self.stages_kw = _nearest_heater_stages(step)
            else:
                self.stages_kw = _HEATER_STAGE_TOTALS[-1]
        elif step is not None and abs(step) >= _HEATER_STEP_KW:
            change = _nearest_heater_stages(step)
            stages = self.stages_kw + (change if step > 0 else -change)
            self.stages_kw = min(
                max(stages, _HEATER_STAGE_TOTALS[0]), _HEATER_STAGE_TOTALS[-1]
            )
        self.running = running

    def _power_step(self, power_kw: float | None, now: float) -> float | None:
        """Return the change since the previous reading if it was recent."""
        if power_kw is None:
            return None
        last = self._power
        if last is not None and power_kw == last[1]:
            return None
        self._power = (now, power_kw)
        if last is None or now - last[0] > _HEATER_MAX_GAP_S:
            return None
        return power_kw - last[1]


def decode_v3_hp_zone1_room_temperature(params: Mapping[str, Any]) -> int | None:
    """Decode the zone 1 room temperature from key_states byte 1 (C)."""
    raw = _key_states_bytes(params)
    if raw is None or len(raw) <= _KS_ROOM:
        return None
    return _packed_temperature(raw[_KS_ROOM])


def decode_v3_hp_heating_curve(params: Mapping[str, Any]) -> int | None:
    """Decode the weather-compensation curve used for space heating.

    v3 units pack hp_auto_wtemp as heating (enabled, type, timer) followed by
    the same for cooling. Returns the curve type (1-8 for TYPE-1..TYPE-8,
    9 for the user-defined curve), 0 when heating follows the manual setpoint,
    None when unknown. Confirmed on 2026-12-14: enabling the user-defined curve
    in the app changed the first two bytes from 00 01 to 01 09.
    """
    value = params.get(HP_HEATER_AUTO_WATER_TEMP)
    if not isinstance(value, str):
        return None
    try:
        raw = bytes.fromhex(value)
    except ValueError:
        return None
    if len(raw) < 2 or raw[0] not in (0, 1):
        return None
    return raw[1] if raw[0] == 1 else 0


def decode_v3_hp_heating_curve_state(params: Mapping[str, Any]) -> str | None:
    """Return the heating curve as an enum state for a read-only sensor."""
    curve = decode_v3_hp_heating_curve(params)
    if curve is None:
        return None
    if curve == 0:
        return HP_HEATING_CURVE_MANUAL
    if curve == 9:
        return HP_HEATING_CURVE_USER_DEFINED
    if 1 <= curve <= 8:
        return f"type_{curve}"
    return None


def decode_v3_hp_params_operate_byte(
    params: Mapping[str, Any], key: str
) -> int | None:
    """Decode one known setting from the params_operate block, in C.

    Values are signed bytes (outdoor temperatures can be negative).
    """
    value = params.get(HP_PARAMS_OPERATE)
    index = HP_PARAMS_OPERATE_BYTES.get(key)
    if not isinstance(value, str) or index is None:
        return None
    try:
        raw = bytes.fromhex(value)
    except ValueError:
        return None
    if len(raw) <= index:
        return None
    byte = raw[index]
    return byte - 256 if byte > 127 else byte


def decode_v3_hp_error_code(params: Mapping[str, Any]) -> str | None:
    """Decode the ASCII error code carried after the ac_errcode2 prefix byte."""
    value = params.get(HP_ERROR_CODE)
    if not isinstance(value, str) or len(value) < 4:
        return None
    try:
        raw = bytes.fromhex(value)
    except ValueError:
        return value
    text = raw[1:].decode("ascii", errors="replace").strip("\x00 ")
    return text if text.isprintable() and text else value


def normalize_device_params(device: AuxDevice) -> None:
    """Normalize decoded parameters in-place."""
    params = device.get("params", {})
    profile = get_device_profile(device)
    _normalize_ac_temperature(params, profile.half_degree_via_flag, profile.device_type)
    _normalize_heat_pump_tank_temperature(device, params)


def _normalize_ac_temperature(
    params: dict[str, object], half_degree_via_flag: bool, device_type: DeviceType
) -> None:
    """Normalize product-specific AC target-temperature encodings."""
    target = params.get(AC_TEMPERATURE_TARGET)
    if device_type is DeviceType.AIR_CONDITIONER and isinstance(target, (int, float)):
        base = (int(target) // 10) * 10
        conversion = params.get(AC_TEMPERATURE_CONVERSION)
        if (
            params.get(AC_TEMPERATURE_UNIT) == 2
            and isinstance(conversion, (int, float))
            and 0 <= int(conversion) <= 9
        ):
            params[AC_TEMPERATURE_TARGET] = base + int(conversion)
        elif half_degree_via_flag and params.get(AC_TEMPERATURE_DECIMAL) == 1:
            params[AC_TEMPERATURE_TARGET] = base + 5


def _normalize_heat_pump_tank_temperature(
    device: AuxDevice, params: dict[str, object]
) -> None:
    """Decode the v3 heat-pump tank temperature when available."""
    if not is_v3_heat_pump(device):
        return
    key_states = params.get("key_states")
    decoded = (
        decode_v3_hp_tank_temp_from_key_states(key_states)
        if isinstance(key_states, str)
        else None
    )
    if decoded is not None:
        params[HP_HOT_WATER_TANK_TEMPERATURE] = decoded
