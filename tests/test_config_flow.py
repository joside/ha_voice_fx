"""Tests for the config flow."""

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.voice_fx.const import DOMAIN

from .conftest import SOURCE


async def test_setup_and_options(hass: HomeAssistant, source) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Gnome", "source": SOURCE, "effect": "dwarf"}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Gnome"
    entry = result["result"]
    assert entry.options == {"source": SOURCE, "effect": "dwarf", "strength": 50}

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"source": SOURCE, "effect": "robot", "strength": 70}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["effect"] == "robot"


async def test_own_entities_are_not_offered(hass: HomeAssistant, source) -> None:
    await test_setup_and_options(hass, source)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    selector = result["data_schema"].schema["source"]
    assert selector.config["exclude_entities"] == ["tts.gnome"]
