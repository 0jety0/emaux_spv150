"""Migration of an entry saved by 2.3.3 or earlier (version 1), tested through a normal setup."""

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.emaux_spv150.const import DOMAIN

from .conftest import MOCK_GRID, MOCK_HOST, MOCK_SWITCH, setup_integration


def _version_1_entry(**options) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        version=1,
        data={"host": MOCK_HOST, "switch_entity": MOCK_SWITCH, "grid_power_entity": ""},
        options=options,
        unique_id=MOCK_HOST,
    )


@pytest.mark.asyncio
async def test_entities_keep_their_entity_id_and_settings(hass: HomeAssistant, mock_pump_api):
    """Only the unique ID changes: a renamed entity keeps its entity ID, so its history and dashboards still work."""
    entry = _version_1_entry()
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    old = registry.async_get_or_create(
        "sensor", DOMAIN, "spv150_energy_kwh", suggested_object_id="my_pump_energy", config_entry=entry
    )

    await setup_integration(hass, entry)

    assert registry.async_get(old.entity_id).unique_id == f"{entry.entry_id}_energy_kwh"
    assert hass.states.get("sensor.my_pump_energy") is not None
    unique_ids = [e.unique_id for e in er.async_entries_for_config_entry(registry, entry.entry_id)]
    assert len(unique_ids) == 17  # none left behind under its old unique ID


@pytest.mark.asyncio
async def test_interrupted_migration_can_run_again(hass: HomeAssistant, mock_pump_api):
    """An entity already migrated when Home Assistant stopped halfway is left as it is."""
    entry = _version_1_entry()
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    unique_id = f"{entry.entry_id}_energy_kwh"
    migrated = registry.async_get_or_create("sensor", DOMAIN, unique_id, config_entry=entry)

    await setup_integration(hass, entry)

    assert registry.async_get(migrated.entity_id).unique_id == unique_id


@pytest.mark.asyncio
async def test_connection_saved_in_the_options_moves_to_the_data(hass: HomeAssistant, mock_pump_api):
    """The options used to win over the data: their connection settings are the ones in use, so they are kept."""
    entry = _version_1_entry(
        host="192.168.1.99", switch_entity="", grid_power_entity=MOCK_GRID, setpoint=80, control_mode="solar"
    )

    await setup_integration(hass, entry)

    assert entry.version == 2
    assert entry.data == {"host": "192.168.1.99", "switch_entity": "", "grid_power_entity": MOCK_GRID}
    assert entry.options == {"setpoint": 80, "control_mode": "solar"}
    assert entry.unique_id == "192.168.1.99"


@pytest.mark.asyncio
async def test_entry_without_connection_options_keeps_its_data(hass: HomeAssistant, mock_pump_api):
    """An entry whose connection was never changed in the options is only marked as version 2."""
    entry = _version_1_entry(setpoint=80)
    data = dict(entry.data)

    await setup_integration(hass, entry)

    assert entry.version == 2
    assert (entry.data, entry.options, entry.unique_id) == (data, {"setpoint": 80}, MOCK_HOST)
