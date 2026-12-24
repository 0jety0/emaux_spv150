import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.helpers.selector import EntitySelector
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.emaux_spv150.api import PumpError
from custom_components.emaux_spv150.const import DOMAIN

from .conftest import MOCK_HOST, MOCK_STATUS, MOCK_SWITCH

UNREACHABLE = PumpError("connection refused")


def _patch_api(**get_status):
    """Patch the pump client; get_status answers MOCK_STATUS unless given return_value or side_effect."""
    get_status.setdefault("return_value", MOCK_STATUS)
    return patch(
        "custom_components.emaux_spv150.config_flow.PumpAPI",
        return_value=AsyncMock(get_status=AsyncMock(**get_status)),
    )


async def _setup_with_switch(hass: HomeAssistant, entry, switch_state: str) -> None:
    """Load an entry whose external power switch is in the given state."""
    hass.states.async_set(MOCK_SWITCH, switch_state)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


@pytest.mark.asyncio
async def test_user_step_success(hass: HomeAssistant):
    """A valid host that responds should create a config entry."""
    # Patch async_setup_entry so creating the entry does not start the real
    # coordinator (which would leave a lingering poll timer at teardown).
    with (
        _patch_api(),
        patch("custom_components.emaux_spv150.async_setup_entry", return_value=True),
    ):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        assert result["type"] == FlowResultType.FORM

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={"host": MOCK_HOST},
        )
        await hass.async_block_till_done()

    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"] == {"host": MOCK_HOST, "switch_entity": "", "grid_power_entity": ""}
    assert result["result"].unique_id == MOCK_HOST


# Host typed, answer of the pump and error shown.
FLOW_ERRORS = [
    ("not a host!", {}, "invalid_host"),
    ("   ", {}, "invalid_host"),
    ("192.168.1.77", {"side_effect": UNREACHABLE}, "cannot_connect"),
]


@pytest.mark.asyncio
@pytest.mark.parametrize(("host", "get_status", "error"), FLOW_ERRORS)
async def test_user_step_shows_the_error_then_accepts_a_correct_host(hass: HomeAssistant, host, get_status, error):
    """A wrong or silent host is reported on the form, and the same form can then be completed."""
    with _patch_api(**get_status):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={"host": host})

    assert result["errors"] == {"base": error}

    with _patch_api(), patch("custom_components.emaux_spv150.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={"host": MOCK_HOST})
        await hass.async_block_till_done()

    assert result["type"] == FlowResultType.CREATE_ENTRY


@pytest.mark.asyncio
async def test_reconfigure_success(hass: HomeAssistant, config_entry, mock_pump_api):
    """Reconfiguration with a valid host should update entry data and abort."""
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    new_host = "192.168.1.77"
    with _patch_api():
        result = await config_entry.start_reconfigure_flow(hass)
        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "reconfigure"

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={"host": new_host},
        )

    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert config_entry.data["host"] == new_host


@pytest.mark.asyncio
async def test_user_step_already_configured(hass: HomeAssistant, config_entry, mock_pump_api):
    """A duplicate host should abort with already_configured."""
    config_entry.add_to_hass(hass)

    with _patch_api():
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={"host": MOCK_HOST},
        )

    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "already_configured"


@pytest.mark.asyncio
async def test_user_step_skips_pump_when_switch_off(hass: HomeAssistant):
    """With the given switch OFF, the entry is created without contacting the pump."""
    hass.states.async_set(MOCK_SWITCH, "off")
    with (
        _patch_api(side_effect=UNREACHABLE) as api_cls,
        patch("custom_components.emaux_spv150.async_setup_entry", return_value=True),
    ):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={"host": MOCK_HOST, "switch_entity": MOCK_SWITCH},
        )
        await hass.async_block_till_done()

    assert result["type"] == FlowResultType.CREATE_ENTRY
    api_cls.return_value.get_status.assert_not_awaited()


@pytest.mark.asyncio
async def test_reconfigure_skips_pump_when_switch_off(hass: HomeAssistant, config_entry_with_switch, mock_pump_api):
    """With the switch OFF, reconfiguration is saved without contacting the pump."""
    await _setup_with_switch(hass, config_entry_with_switch, "off")

    new_host = "192.168.1.77"
    with _patch_api(side_effect=UNREACHABLE) as api_cls:
        result = await config_entry_with_switch.start_reconfigure_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={"host": new_host, "switch_entity": MOCK_SWITCH},
        )

    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert config_entry_with_switch.data["host"] == new_host
    api_cls.return_value.get_status.assert_not_awaited()


@pytest.mark.asyncio
async def test_reconfigure_does_not_use_deprecated_reload_helper(
    hass: HomeAssistant, config_entry, mock_pump_api, caplog
):
    """Reconfigure must let the update listener reload (the reload helper breaks in HA 2026.12)."""
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    with _patch_api():
        result = await config_entry.start_reconfigure_flow(hass)
        await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={"host": "192.168.1.77"},
        )
        await hass.async_block_till_done()

    assert "should use it for scheduling a reload" not in caplog.text


@pytest.mark.asyncio
async def test_user_step_strips_spaces_around_host(hass: HomeAssistant):
    """A host pasted with surrounding spaces is stored clean (it is used in every request URL)."""
    with (
        _patch_api(),
        patch("custom_components.emaux_spv150.async_setup_entry", return_value=True),
    ):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], user_input={"host": "  192.168.1.50 "}
        )
        await hass.async_block_till_done()

    assert result["data"]["host"] == MOCK_HOST


@pytest.mark.asyncio
async def test_reconfigure_can_remove_the_power_switch(hass: HomeAssistant, config_entry_with_switch, mock_pump_api):
    """Clearing the optional switch field in reconfigure must remove the switch."""
    await _setup_with_switch(hass, config_entry_with_switch, "on")

    with _patch_api():
        result = await config_entry_with_switch.start_reconfigure_flow(hass)
        result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={"host": MOCK_HOST})

    assert result["reason"] == "reconfigure_successful"
    assert config_entry_with_switch.data["switch_entity"] == ""


STRINGS = json.loads(
    (Path(__file__).parents[3] / "custom_components" / "emaux_spv150" / "strings.json").read_text(encoding="utf-8")
)


FORM_OPENERS = {
    "user": lambda hass, entry: hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"}),
    "reconfigure": lambda hass, entry: entry.start_reconfigure_flow(hass),
    "init": lambda hass, entry: hass.config_entries.options.async_init(entry.entry_id),
}

FORM_STRINGS = {
    "user": STRINGS["config"]["step"]["user"],
    "reconfigure": STRINGS["config"]["step"]["reconfigure"],
    "init": STRINGS["options"]["step"]["init"],
}


@pytest.mark.asyncio
@pytest.mark.parametrize("step_id", FORM_STRINGS)
async def test_every_form_field_has_a_label_and_a_description(
    hass: HomeAssistant, config_entry, mock_pump_api, step_id
):
    """Each field of every form is explained in strings.json (data + data_description)."""
    await _setup_with_switch(hass, config_entry, "on")

    form = await FORM_OPENERS[step_id](hass, config_entry)

    fields = {str(key) for key in form["data_schema"].schema}
    assert fields - FORM_STRINGS[step_id]["data"].keys() == set()
    assert fields - FORM_STRINGS[step_id]["data_description"].keys() == set()


@pytest.mark.asyncio
@pytest.mark.parametrize("step_id", ["user", "reconfigure"])
async def test_entity_fields_offer_only_matching_entities(hass: HomeAssistant, config_entry, mock_pump_api, step_id):
    """The power switch field lists switches and the grid field lists power sensors, instead of free text."""
    await _setup_with_switch(hass, config_entry, "on")

    form = await FORM_OPENERS[step_id](hass, config_entry)

    schema = {str(key): value for key, value in form["data_schema"].schema.items()}
    assert isinstance(schema["switch_entity"], EntitySelector)
    assert schema["switch_entity"].config["filter"] == [{"domain": ["switch"]}]
    assert schema["grid_power_entity"].config["filter"] == [{"domain": ["sensor"], "device_class": ["power"]}]


@pytest.mark.asyncio
@pytest.mark.parametrize(("host", "get_status", "error"), FLOW_ERRORS)
async def test_reconfigure_shows_the_error_then_accepts_a_correct_host(
    hass: HomeAssistant, config_entry, mock_pump_api, host, get_status, error
):
    """A wrong or silent host is reported and the entry left untouched, then the same form can be completed."""
    await _setup_with_switch(hass, config_entry, "on")

    with _patch_api(**get_status):
        result = await config_entry.start_reconfigure_flow(hass)
        result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={"host": host})

    assert result["errors"] == {"base": error}
    assert config_entry.data["host"] == MOCK_HOST

    with _patch_api():
        result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={"host": "192.168.1.78"})

    assert result["reason"] == "reconfigure_successful"
    assert (config_entry.data["host"], config_entry.unique_id) == ("192.168.1.78", "192.168.1.78")


@pytest.mark.asyncio
async def test_options_flow_refuses_a_reversed_dead_band_then_accepts_a_valid_one(
    hass: HomeAssistant, config_entry, mock_pump_api
):
    """A dead band whose lower bound is above the upper one is reported and not saved; the form can be corrected."""
    await _setup_with_switch(hass, config_entry, "on")

    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={"dead_band_lower": 100, "dead_band_upper": 0}
    )

    assert result["errors"] == {"dead_band_lower": "dead_band_range_invalid"}
    assert config_entry.options == {}

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={"dead_band_lower": 0, "dead_band_upper": 100}
    )

    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert (config_entry.options["dead_band_lower"], config_entry.options["dead_band_upper"]) == (0, 100)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("key", "value"),
    [("setpoint", 5010), ("dead_band_lower", -5010), ("dead_band_upper", 5010), ("step_up", -100), ("step_down", 510)],
)
async def test_options_flow_refuses_a_value_outside_the_entity_bounds(
    hass: HomeAssistant, config_entry, mock_pump_api, key, value
):
    """The options flow accepts only what the matching number entity accepts (a negative step, for example)."""
    await _setup_with_switch(hass, config_entry, "on")

    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    with pytest.raises(InvalidData) as exc_info:
        await hass.config_entries.options.async_configure(result["flow_id"], user_input={key: value})

    assert key in exc_info.value.schema_errors
    assert config_entry.options == {}


@pytest.mark.asyncio
async def test_reconfigure_to_the_host_of_another_pump_is_aborted(hass: HomeAssistant, config_entry, mock_pump_api):
    """Two entries must not drive the same pump: reconfiguring to a host already configured is refused."""
    other_host = "192.168.1.60"
    other = MockConfigEntry(
        domain=DOMAIN, version=2, data={"host": other_host, "switch_entity": ""}, unique_id=other_host
    )
    other.add_to_hass(hass)
    await _setup_with_switch(hass, config_entry, "on")

    with _patch_api():
        result = await config_entry.start_reconfigure_flow(hass)
        result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={"host": other_host})

    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert (config_entry.data["host"], config_entry.unique_id) == (MOCK_HOST, MOCK_HOST)
    assert (other.data["host"], other.unique_id) == (other_host, other_host)


@pytest.mark.asyncio
async def test_options_flow_brings_an_old_out_of_range_value_back_within_bounds(hass: HomeAssistant, mock_pump_api):
    """A value saved by an older version outside today's bounds must not block saving another option."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        data={"host": MOCK_HOST, "switch_entity": ""},
        options={"step_up": 5},
        unique_id=MOCK_HOST,
    )
    await _setup_with_switch(hass, entry, "on")

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], user_input={"setpoint": 80})

    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert entry.options["step_up"] == 10
