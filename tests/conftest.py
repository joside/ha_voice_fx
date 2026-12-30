"""Fixtures for the Voice FX tests."""

from __future__ import annotations

import asyncio
import subprocess
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    MockModule,
    MockPlatform,
    mock_config_flow,
    mock_integration,
    mock_platform,
)

from homeassistant.components.tts import TextToSpeechEntity, Voice
from homeassistant.config_entries import ConfigFlow
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

SOURCE = "tts.source"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load custom_components/ in every test."""
    yield


@pytest.fixture(autouse=True)
def tts_cache_dir(tmp_path):
    """Keep the TTS cache out of the installed package."""
    from unittest.mock import patch

    with patch("homeassistant.components.tts._init_tts_cache_dir", return_value=str(tmp_path)), \
         patch("homeassistant.components.tts._get_cache_files", return_value={}):
        yield


@pytest.fixture(scope="session")
def tone() -> bytes:
    """One second of a 200 Hz tone with harmonics."""
    return subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
         "aevalsrc=0.2*sin(2*PI*200*t)+0.1*sin(2*PI*400*t):s=24000:d=1",
         "-f", "mp3", "pipe:1"],
        check=True, capture_output=True,
    ).stdout


class SourceEntity(TextToSpeechEntity):
    """A TTS engine that records how it is called."""

    _attr_name = "Source"
    _attr_unique_id = "source"
    _attr_default_language = "de-DE"
    _attr_supported_languages = ["de-DE", "en-US"]
    _attr_supported_options = ["voice", "pitch", "speed", "preferred_format"]

    def __init__(self, audio: bytes) -> None:
        self.audio: bytes | None = audio
        self.calls: list[tuple[str, str, dict[str, Any]]] = []

    def async_get_supported_voices(self, language: str) -> list[Voice] | None:
        return [Voice("a", "Voice A")]

    async def async_get_tts_audio(self, message, language, options):
        self.calls.append((message, language, dict(options)))
        return ("mp3", self.audio) if self.audio is not None else (None, None)


@pytest.fixture
async def source(hass: HomeAssistant, tone: bytes) -> SourceEntity:
    """Set up the source engine."""
    entity = SourceEntity(tone)

    async def setup_entry(hass, entry):
        await hass.config_entries.async_forward_entry_setups(entry, [Platform.TTS])
        return True

    async def unload_entry(hass, entry):
        return await hass.config_entries.async_unload_platforms(entry, [Platform.TTS])

    async def setup_platform(hass, entry, add):
        add([entity])

    mock_integration(hass, MockModule("test", async_setup_entry=setup_entry, async_unload_entry=unload_entry))
    mock_platform(hass, "test.config_flow")
    mock_platform(hass, "test.tts", MockPlatform(async_setup_entry=setup_platform))

    class Flow(ConfigFlow):
        """Needed to load the entry."""

    with mock_config_flow("test", Flow):
        entry = MockConfigEntry(domain="test")
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        yield entity
