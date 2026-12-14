"""AUX Cloud coordinator."""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import logging
from datetime import timedelta
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import update_coordinator
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    AuxApiError,
    AuxAuthError,
    AuxCloudClient,
    AuxNetworkError,
    AuxRateLimitError,
    AuxServerError,
    AuxSessionExpired,
)
from .api.models import AuxCredentials, AuxDevice, DeviceUpdate, EnergyStatistics
from .const import (
    CONF_PHONE_NUMBER,
    DOMAIN,
    TOPOLOGY_SCAN_INTERVAL_MINUTES,
)
from .devices import (
    HP_COMMON_STATES,
    HP_HARDWARE_VERSION,
    HP_PARAMS_OPERATE,
    HP_PARAMS_OPERATE_LENGTH,
    HP_SOFTWARE_VERSION,
    HP_STATUS_QUERY,
    DeviceType,
    get_device_profile,
    is_v3_heat_pump,
    normalize_device_params,
)
from .identifiers import device_identifier
from .state import (
    AccountState,
    CoordinatorData,
    InventoryDelta,
)

_LOGGER = logging.getLogger(__name__)

# Home Assistant 2026.12 distinguishes an unreachable service from other failures.
_UpdateFailedUnreachable = getattr(
    update_coordinator, "UpdateFailedUnreachable", UpdateFailed
)

FALLBACK_SCAN_INTERVAL = timedelta(minutes=5)
# v3 heat pumps push energy counters and some packed states only in the relay's
# subscription snapshot, so the subscription is renewed to keep them current.
RELAY_SNAPSHOT_INTERVAL = timedelta(minutes=5)
# common_states (water temperatures, flow, compressor) is never pushed live and
# the relay's cached copy can be hours old, so it is polled over HTTP.
STATUS_POLL_INTERVAL = timedelta(seconds=60)
TOPOLOGY_SCAN_INTERVAL = timedelta(minutes=TOPOLOGY_SCAN_INTERVAL_MINUTES)
_API_OUTAGE_NOTIFICATION_ID = f"{DOMAIN}_api_outage"
_API_OUTAGE_NOTIFICATION_TITLE = "AUX/BroadLink Cloud outage"


class AuxCloudCoordinator(DataUpdateCoordinator[CoordinatorData]):
    """Own AUX Cloud inventory, push state, and command transactions."""

    def __init__(
        self,
        hass: HomeAssistant,
        api: AuxCloudClient,
        *,
        config_entry: ConfigEntry,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name="AUX Cloud",
            update_interval=TOPOLOGY_SCAN_INTERVAL,
            # Energy history and the local day can change between identical inventories.
            always_update=True,
        )
        self.config_entry: ConfigEntry = config_entry
        self.api = api
        self._state = AccountState(normalize_device_params)
        self._energy: dict[str, EnergyStatistics] = {}
        self._command_locks: dict[str, asyncio.Lock] = {}
        self._pending_recoveries: set[tuple[str, int]] = set()
        self._recoveries_in_scan: set[tuple[str, int]] | None = None
        self._reserved_entity_unique_ids: dict[tuple[str, str], str] = {}
        self._websocket_task: asyncio.Task[None] | None = None
        self._websocket_degraded = False
        self._api_outage_reported = False
        self._device_versions: dict[str, tuple[str | None, str | None]] = {}
        self._relay_snapshot_scheduled = False

    @callback
    def start_realtime(self) -> None:
        """Start relay supervision after platforms finish setup."""
        if self._websocket_task is not None and not self._websocket_task.done():
            return
        self._websocket_task = self.config_entry.async_create_background_task(
            self.hass,
            self._run_websocket(),
            "aux_cloud_websocket_runner",
        )
        if not self._relay_snapshot_scheduled:
            self._relay_snapshot_scheduled = True
            self.config_entry.async_on_unload(
                async_track_time_interval(
                    self.hass,
                    self._async_renew_relay_snapshot,
                    RELAY_SNAPSHOT_INTERVAL,
                    name="aux_cloud_relay_snapshot",
                    cancel_on_shutdown=True,
                )
            )
            self.config_entry.async_on_unload(
                async_track_time_interval(
                    self.hass,
                    self._async_poll_status,
                    STATUS_POLL_INTERVAL,
                    name="aux_cloud_status_poll",
                    cancel_on_shutdown=True,
                )
            )

    async def _async_renew_relay_snapshot(self, _now: Any = None) -> None:
        """Re-subscribe v3 heat pumps so the relay resends its cached snapshot."""
        if self._websocket_degraded or not any(
            is_v3_heat_pump(device) for device in self._state.devices
        ):
            return
        try:
            await self.api.update_realtime_devices(self._state.devices)
        except AuxApiError as exc:
            _LOGGER.debug("AUX relay snapshot renewal failed: %s", exc)

    async def _async_poll_status(self, _now: Any = None) -> None:
        """Fetch the live status blobs of online v3 heat pumps over HTTP."""
        updates: list[DeviceUpdate] = []
        for device in self._state.devices:
            if not is_v3_heat_pump(device) or device.get("state", 1) == 0:
                continue
            try:
                params = await self.api.get_device_params(device, list(HP_STATUS_QUERY))
            except AuxApiError as exc:
                _LOGGER.debug("AUX status poll failed: %s", exc)
                continue
            if params:
                updates.append(DeviceUpdate(device["endpointId"], params))
        if updates:
            self._handle_websocket_updates(tuple(updates))

    @callback
    def _set_websocket_connected(self, connected: bool) -> None:
        """Publish relay health transitions and adjust topology polling."""
        degraded = not connected
        if degraded == self._websocket_degraded:
            return
        self._websocket_degraded = degraded
        _LOGGER.info(
            "AUX Cloud websocket %s",
            "unavailable; enabling fallback polling" if degraded else "restored",
        )
        self.update_interval = (
            TOPOLOGY_SCAN_INTERVAL if connected else FALLBACK_SCAN_INTERVAL
        )
        if not connected:
            self.config_entry.async_create_task(
                self.hass,
                self.async_request_refresh(),
                "aux_cloud_fallback_refresh",
            )

    async def async_close(self) -> None:
        """Close coordinator resources."""
        if self._websocket_task is not None and not self._websocket_task.done():
            self._websocket_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._websocket_task
        self._websocket_task = None
        await self.api.close()

    def get_device_by_endpoint_id(self, endpoint_id: str) -> AuxDevice | None:
        """Return a device by its raw cloud endpoint ID."""
        return (self.data or self._state.data).get(endpoint_id)

    def get_energy_statistics(self, endpoint_id: str) -> EnergyStatistics | None:
        """Return the last energy history fetched for a device, if it has one."""
        return self._energy.get(endpoint_id)

    @property
    def websocket_degraded(self) -> bool:
        """Return whether HTTP fallback polling is currently active."""
        return self._websocket_degraded

    async def async_set_device_params(
        self, endpoint_id: str, params: dict[str, Any]
    ) -> None:
        """Serialize and publish one optimistic device command transaction."""
        async with self._command_locks.setdefault(endpoint_id, asyncio.Lock()):
            current = self.get_device_by_endpoint_id(endpoint_id)
            if current is None:
                raise AuxApiError("AUX Cloud device is no longer available")
            token = self._state.begin_command(endpoint_id, params)
            if token is None:
                raise AuxApiError("AUX Cloud device is no longer available")
            if token.changed:
                self._publish_devices()
            try:
                await self.api.set_device_params(current, params)
            except (asyncio.CancelledError, Exception):
                if self._state.rollback_command(token):
                    self._publish_devices()
                raise
            # AUX command acknowledgements can contain the snapshot from before
            # the command was applied. Treat success as an acknowledgement of
            # the requested values; later device pushes remain authoritative.
            if self._state.confirm_command(token, params):
                self._publish_devices()

    async def async_set_params_operate_byte(
        self, endpoint_id: str, index: int, value: int
    ) -> None:
        """Change one byte of the settings block (params_operate) and verify it.

        The block also carries installer settings, so it is re-read right before
        the write, only the requested byte changes, the write goes over HTTP (the
        transport tested against the unit) and the result is read back.
        """
        async with self._command_locks.setdefault(endpoint_id, asyncio.Lock()):
            device = self.get_device_by_endpoint_id(endpoint_id)
            if device is None:
                raise AuxApiError("AUX Cloud device is no longer available")
            current = (
                await self.api.get_device_params(device, ["ver", HP_PARAMS_OPERATE])
            ).get(HP_PARAMS_OPERATE)
            try:
                raw = bytearray.fromhex(current) if isinstance(current, str) else None
            except ValueError:
                raw = None
            if raw is None or len(raw) != HP_PARAMS_OPERATE_LENGTH or index >= len(raw):
                raise AuxApiError("Unexpected AUX settings block; nothing was sent")
            raw[index] = value & 0xFF
            wanted = raw.hex()
            if wanted != current:
                set_http = getattr(self.api, "set_device_params_http", None)
                if set_http is not None:
                    await set_http(device, {HP_PARAMS_OPERATE: wanted})
                else:
                    await self.api.set_device_params(device, {HP_PARAMS_OPERATE: wanted})
                confirmed = (
                    await self.api.get_device_params(device, ["ver", HP_PARAMS_OPERATE])
                ).get(HP_PARAMS_OPERATE)
                if confirmed != wanted:
                    raise AuxApiError("AUX did not confirm the settings change")
            self._handle_websocket_updates(
                (DeviceUpdate(endpoint_id, {HP_PARAMS_OPERATE: wanted}),)
            )

    @callback
    def _handle_websocket_updates(self, updates: tuple[DeviceUpdate, ...]) -> None:
        """Merge one validated relay frame in one coordinator write."""
        updates = tuple(
            dataclasses.replace(
                update,
                params={
                    key: value
                    for key, value in update.params.items()
                    if key != HP_COMMON_STATES
                },
            )
            if update.cached and HP_COMMON_STATES in update.params
            else update
            for update in updates
        )
        changed, recoveries = self._state.apply_updates(updates)
        if changed:
            self._publish_devices()
        already_queued = bool(self._pending_recoveries)
        for endpoint_id, revision in recoveries:
            device = self._state.get(endpoint_id)
            if device and get_device_profile(device).initial_param_queries(device):
                self._pending_recoveries.add((endpoint_id, revision))
        if self._recoveries_in_scan is not None:
            self._pending_recoveries.difference_update(self._recoveries_in_scan)
        elif self._pending_recoveries and not already_queued:
            self._request_recovery_refresh()

    @callback
    def _request_recovery_refresh(self) -> None:
        """Queue a batched refresh after the current coordinator callback returns."""
        self.config_entry.async_create_task(
            self.hass,
            self.async_request_refresh(),
            "aux_cloud_device_online_refresh",
            eager_start=False,
        )

    @callback
    def _publish_devices(self) -> None:
        """Publish push state without postponing the topology scan timer."""
        self.data = self._state.data
        self.last_update_success = True
        self.logger.debug("Manually updated %s data", self.name)
        self._sync_device_versions()
        self.async_update_listeners()

    @callback
    def _sync_device_versions(self) -> None:
        """Copy firmware and hardware versions reported by the relay to devices."""
        registry: dr.DeviceRegistry | None = None
        for endpoint_id, device in (self.data or {}).items():
            params = device.get("params", {})
            software = params.get(HP_SOFTWARE_VERSION)
            hardware = params.get(HP_HARDWARE_VERSION)
            versions = (
                software if isinstance(software, str) and software else None,
                hardware if isinstance(hardware, str) and hardware else None,
            )
            if versions == (None, None) or self._device_versions.get(
                endpoint_id
            ) == versions:
                continue
            if registry is None:
                registry = dr.async_get(self.hass)
            entry = next(
                (
                    device_entry
                    for device_entry in dr.async_entries_for_config_entry(
                        registry, self.config_entry.entry_id
                    )
                    if device_identifier(endpoint_id) in device_entry.identifiers
                ),
                None,
            )
            if entry is None:
                continue
            self._device_versions[endpoint_id] = versions
            registry.async_update_device(
                entry.id, sw_version=versions[0], hw_version=versions[1]
            )

    async def _async_update_data(self) -> CoordinatorData:
        """Run an authoritative account topology and state scan."""
        self._recoveries_in_scan = self._pending_recoveries
        self._pending_recoveries = set()
        try:
            data = await self._async_scan_devices()
        except (AuxAuthError, AuxSessionExpired) as exc:
            raise ConfigEntryAuthFailed(
                "AUX Cloud credentials must be updated"
            ) from exc
        except AuxNetworkError as exc:
            raise _UpdateFailedUnreachable(str(exc)) from exc
        except AuxRateLimitError as exc:
            raise UpdateFailed(str(exc), retry_after=exc.retry_after) from exc
        except AuxServerError as exc:
            if exc.http_status is not None and exc.http_status >= 500:
                self._report_api_outage(exc.http_status)
            raise UpdateFailed(str(exc)) from exc
        except AuxApiError as exc:
            raise UpdateFailed(str(exc)) from exc
        finally:
            self._recoveries_in_scan = None
            # A scan started before these reconnects cannot supply their readings.
            if self._pending_recoveries:
                self._request_recovery_refresh()
        persistent_notification.async_dismiss(
            self.hass,
            _API_OUTAGE_NOTIFICATION_ID,
        )
        self._api_outage_reported = False
        return data

    @callback
    def _report_api_outage(self, http_status: int) -> None:
        """Tell the user that a failed refresh is a vendor-cloud outage."""
        if self._api_outage_reported:
            return
        self._api_outage_reported = True
        persistent_notification.async_create(
            self.hass,
            (
                f"The AUX/BroadLink cloud service is returning HTTP {http_status}. "
                "This is an external service outage, not a Home Assistant "
                "configuration problem. The integration will retry automatically and "
                "this notification will disappear when the service recovers. There is "
                "normally no need to remove or reconfigure the integration, or to "
                "report this outage on GitHub."
            ),
            title=_API_OUTAGE_NOTIFICATION_TITLE,
            notification_id=_API_OUTAGE_NOTIFICATION_ID,
        )

    async def _async_scan_devices(self) -> CoordinatorData:
        """Fetch, reconcile, and publish an account inventory snapshot."""
        scan_revision = self._state.revision
        await self._async_ensure_login()
        inventory = await self.api.scan_devices()
        delta = self._state.reconcile(
            inventory.devices,
            complete=inventory.complete,
            scan_revision=scan_revision,
            registry_ids=self._registered_endpoint_ids(),
        )
        self._handle_inventory_changes(delta)
        await self._async_refresh_energy()
        return self._state.data

    async def _async_refresh_energy(self) -> None:
        """Refresh energy history for air conditioners after each inventory scan."""
        devices = self._state.devices
        endpoint_ids = {device["endpointId"] for device in devices}
        self._energy = {
            endpoint_id: statistics
            for endpoint_id, statistics in self._energy.items()
            if endpoint_id in endpoint_ids
        }
        for device in devices:
            profile = get_device_profile(device)
            if profile.device_type is not DeviceType.AIR_CONDITIONER:
                continue
            endpoint_id = device["endpointId"]
            try:
                statistics = await self.api.get_energy_statistics(device)
            except AuxApiError as exc:
                _LOGGER.debug(
                    "AUX energy statistics unavailable for %s: %s", endpoint_id, exc
                )
                continue
            # Products without energy reporting answer with an empty table.
            if statistics.readings:
                self._energy[endpoint_id] = statistics

    def _handle_inventory_changes(self, delta: InventoryDelta) -> None:
        """Clean up removals and refresh relay membership."""
        for endpoint_id in delta.removed:
            self._command_locks.pop(endpoint_id, None)
            self._reserved_entity_unique_ids = {
                key: owner
                for key, owner in self._reserved_entity_unique_ids.items()
                if owner != endpoint_id
            }
        self._async_remove_stale_devices(set(delta.removed))

        if delta.added or delta.removed:
            self.config_entry.async_create_task(
                self.hass,
                self._async_refresh_websocket_subscriptions(),
                "aux_cloud_websocket_membership",
            )

    async def _async_refresh_websocket_subscriptions(self) -> None:
        """Reset relay membership after account inventory changes."""
        try:
            await self.api.update_realtime_devices(self._state.devices)
        except AuxApiError:
            await self.api.close()

    async def _run_websocket(self) -> None:
        """Reconnect the account relay until the config entry unloads."""
        try:
            await self.api.run_realtime(
                devices=self._state.devices,
                listener=self._handle_websocket_updates,
                connection_listener=self._set_websocket_connected,
            )
        finally:
            if self._websocket_task is asyncio.current_task():
                self._websocket_task = None

    async def _async_ensure_login(self) -> None:
        """Authenticate when the shared API session has no active identity."""
        if self.api.is_logged_in():
            return
        entry_data = self.config_entry.data
        password = entry_data[CONF_PASSWORD]
        if phone_number := entry_data.get(CONF_PHONE_NUMBER):
            credentials = AuxCredentials.phone(phone_number, password)
        else:
            email = entry_data.get(CONF_EMAIL)
            if not email:
                raise AuxAuthError("Missing AUX Cloud account credentials")
            credentials = AuxCredentials.email(email, password)
        await self.api.login(credentials)

    def _registered_endpoint_ids(self) -> set[str]:
        """Return this entry's AUX endpoint IDs from the device registry."""
        registry = dr.async_get(self.hass)
        return {
            identifier[1]
            for device in dr.async_entries_for_config_entry(
                registry, self.config_entry.entry_id
            )
            for identifier in device.identifiers
            if identifier[0] == DOMAIN
        }

    @callback
    def _async_remove_stale_devices(self, endpoint_ids: set[str]) -> None:
        """Remove devices confirmed absent from two complete inventory scans."""
        if not endpoint_ids:
            return
        registry = dr.async_get(self.hass)
        for device in dr.async_entries_for_config_entry(
            registry, self.config_entry.entry_id
        ):
            if not any(
                domain == DOMAIN and endpoint_id in endpoint_ids
                for domain, endpoint_id in device.identifiers
            ):
                continue
            # Before HA 2026.8, one registry device could belong to multiple
            # entries. Detach only our entry in that legacy shared-device case.
            if not hasattr(device, "config_entry_id") and device.config_entries != {
                self.config_entry.entry_id
            }:
                registry.async_update_device(
                    device_id=device.id,
                    remove_config_entry_id=self.config_entry.entry_id,
                )
            else:
                registry.async_remove_device(device.id)


type AuxCloudConfigEntry = ConfigEntry[AuxCloudCoordinator]
