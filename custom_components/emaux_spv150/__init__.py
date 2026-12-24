from typing import Any

from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event

from .const import CONF_GRID_POWER_ENTITY, CONF_SWITCH_ENTITY, PLATFORMS
from .coordinator import PumpConfigEntry, PumpCoordinator

# Prefix of every entity unique ID in version 1, the same for all entries.
V1_UNIQUE_ID_PREFIX = "spv150_"


async def async_migrate_entry(hass: HomeAssistant, entry: PumpConfigEntry) -> bool:
    """Migrate an entry saved by version 2.3.3 or earlier of the integration.

    Version 1 -> 2: entity unique IDs start with the entry ID, and the connection settings live only in
    the entry data (the options flow used to keep a copy in the options, which won over the data).
    """
    if entry.version == 1:

        @callback
        def prefix_with_entry_id(entity: er.RegistryEntry) -> dict[str, Any] | None:
            if not entity.unique_id.startswith(V1_UNIQUE_ID_PREFIX):
                return None
            return {"new_unique_id": f"{entry.entry_id}_{entity.unique_id.removeprefix(V1_UNIQUE_ID_PREFIX)}"}

        await er.async_migrate_entries(hass, entry.entry_id, prefix_with_entry_id)

        options = dict(entry.options)
        connection_keys = (CONF_HOST, CONF_SWITCH_ENTITY, CONF_GRID_POWER_ENTITY)
        data = {**entry.data, **{key: options.pop(key) for key in connection_keys if key in options}}
        hass.config_entries.async_update_entry(entry, data=data, options=options, unique_id=data[CONF_HOST], version=2)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: PumpConfigEntry) -> bool:
    """Set up the Emaux SPV150 integration from a config entry."""
    coordinator = PumpCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    if coordinator.switch_entity_id:
        entry.async_on_unload(
            async_track_state_change_event(hass, coordinator.switch_entity_id, coordinator.async_on_switch_change)
        )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PumpConfigEntry) -> bool:
    """Unload the Emaux SPV150 integration cleanly."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_update_listener(hass: HomeAssistant, entry: PumpConfigEntry) -> None:
    """Reload only when the connection settings (entry data) change; otherwise apply the options live.

    Only host / switch / grid-power entity require a full reload. Regulation
    parameters (setpoint, dead band, steps, RPM, poll interval, mode) are applied
    live on the coordinator — whether they came from a number entity or the
    options flow — so energy, uptime and the regulation state machine are not
    reset on every adjustment. Comparing values (rather than a flag) makes this
    race-free.
    """
    coordinator = entry.runtime_data
    if coordinator.connection_settings_changed(entry):
        await hass.config_entries.async_reload(entry.entry_id)
    else:
        coordinator.apply_options(entry)
