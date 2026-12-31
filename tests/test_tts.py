"""Tests for the TTS entity."""

from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.components import tts
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from custom_components.voice_fx.const import DOMAIN

from .conftest import SOURCE

OPTIONS = {"source": SOURCE, "effect": "dwarf", "strength": 50, "voice": "a", "pitch": 12}
ENTITY = "tts.gnome"


async def _setup(hass: HomeAssistant, options=OPTIONS) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, title="Gnome", options=options)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _speak(hass: HomeAssistant, message="Hallo", options=None, language="de-DE"):
    return await tts.async_get_media_source_audio(
        hass, tts.generate_media_source_id(hass, message, ENTITY, language, options)
    )


async def test_speak(hass: HomeAssistant, source) -> None:
    await _setup(hass)
    extension, audio = await _speak(hass)
    assert extension == "mp3"
    assert audio and audio != source.audio
    # Our own options stay here, the engine only sees what it knows
    assert source.calls == [("Hallo", "de-DE", {"voice": "a", "pitch": 12})]


async def test_source_is_used_through_the_public_api(hass: HomeAssistant, source) -> None:
    await _setup(hass)
    with patch(
        "custom_components.voice_fx.tts.async_create_stream", wraps=tts.async_create_stream
    ) as create_stream:
        await _speak(hass)
    create_stream.assert_called_once_with(
        hass, SOURCE, "de-DE", {"voice": "a", "pitch": 12}
    )


async def test_uncached_message_stays_off_the_disk(hass: HomeAssistant, source, tmp_path) -> None:
    await _setup(hass)
    await tts.async_get_media_source_audio(
        hass, tts.generate_media_source_id(hass, "Hallo", ENTITY, "de-DE", None, cache=False)
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(source.calls) == 1
    assert not list(tmp_path.glob("*.mp3"))


async def test_options_per_call(hass: HomeAssistant, source) -> None:
    await _setup(hass)
    _, dwarf = await _speak(hass)
    _, borgish = await _speak(hass, options={"effect": "collective", "strength": 80, "speed": 0.9})
    assert dwarf != borgish
    assert source.calls[-1][2] == {"voice": "a", "pitch": 12, "speed": 0.9}


async def test_changed_strength_is_not_cached(hass: HomeAssistant, source) -> None:
    entry = await _setup(hass)
    _, before = await _speak(hass)
    hass.config_entries.async_update_entry(entry, options={**OPTIONS, "strength": 90})
    await hass.async_block_till_done()
    _, after = await _speak(hass)
    assert before != after


async def test_languages_and_voices(hass: HomeAssistant, source) -> None:
    await _setup(hass)
    entity = hass.data[tts.const.DATA_COMPONENT].get_entity(ENTITY)
    assert entity.supported_languages == ["de-DE", "en-US"]
    assert "preferred_format" not in entity.supported_options
    assert entity.async_get_supported_voices("de-DE")[0].voice_id == "a"


@pytest.mark.parametrize("options", [{"effect": "nope"}, {"strength": "loud"}])
async def test_bad_options(hass: HomeAssistant, source, options) -> None:
    await _setup(hass)
    with pytest.raises(HomeAssistantError):
        await _speak(hass, options=options)


@pytest.mark.parametrize("audio", [None, b"not audio"])
async def test_broken_source(hass: HomeAssistant, source, audio) -> None:
    await _setup(hass)
    source.audio = audio
    with pytest.raises(HomeAssistantError):
        await _speak(hass)


async def test_missing_source_and_unload(hass: HomeAssistant, source) -> None:
    entry = await _setup(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_waits_for_the_source(hass: HomeAssistant) -> None:
    await _setup(hass)
    assert hass.states.get(ENTITY) is None
