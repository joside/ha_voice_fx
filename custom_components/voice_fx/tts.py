"""Text-to-speech entity that adds an effect to another TTS entity."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, Mapping
import logging
from typing import Any

from homeassistant.components import ffmpeg
from homeassistant.components.tts import (
    ATTR_PREFERRED_BITRATE,
    ATTR_PREFERRED_FORMAT,
    ATTR_PREFERRED_SAMPLE_BYTES,
    ATTR_PREFERRED_SAMPLE_CHANNELS,
    ATTR_PREFERRED_SAMPLE_RATE,
    TextToSpeechEntity,
    TtsAudioType,
    Voice,
)
from homeassistant.components.tts.const import DATA_COMPONENT
from homeassistant.components.tts.entity import TTSAudioRequest
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, PlatformNotReady
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    CONF_EFFECT,
    CONF_PITCH,
    CONF_SOURCE,
    CONF_SPEED,
    CONF_STRENGTH,
    CONF_VOICE,
    DOMAIN,
)
from .effects import EFFECTS, build_filter

_LOGGER = logging.getLogger(__name__)

FFMPEG_TIMEOUT = 30

# Home Assistant converts our output itself, so the source must not see these
_FORMAT_OPTIONS = {
    ATTR_PREFERRED_BITRATE,
    ATTR_PREFERRED_FORMAT,
    ATTR_PREFERRED_SAMPLE_BYTES,
    ATTR_PREFERRED_SAMPLE_CHANNELS,
    ATTR_PREFERRED_SAMPLE_RATE,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the entity once its source exists."""
    source_id = entry.options[CONF_SOURCE]
    if (source := hass.data[DATA_COMPONENT].get_entity(source_id)) is None:
        raise PlatformNotReady(f"{source_id} is not available yet")
    async_add_entities([VoiceFxEntity(entry, source)])


class VoiceFxEntity(TextToSpeechEntity):
    """A TTS engine that speaks through another one and changes the sound."""

    def __init__(self, entry: ConfigEntry, source: TextToSpeechEntity) -> None:
        """Take languages and options over from the source."""
        self._source_id = source.entity_id
        self._attr_name = entry.title
        self._attr_unique_id = entry.entry_id
        self._attr_device_info = dr.DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            entry_type=dr.DeviceEntryType.SERVICE,
        )
        self._attr_default_language = source.default_language
        self._attr_supported_languages = source.supported_languages
        source_options = [
            option
            for option in source.supported_options or []
            if option not in _FORMAT_OPTIONS
        ]
        self._attr_supported_options = [CONF_EFFECT, CONF_STRENGTH, *source_options]
        # Listed as defaults so that they are part of the cache key: changed
        # settings must not be answered with old audio
        self._attr_default_options = {
            CONF_EFFECT: entry.options[CONF_EFFECT],
            CONF_STRENGTH: entry.options[CONF_STRENGTH],
            **{
                option: entry.options[option]
                for option in (CONF_VOICE, CONF_PITCH, CONF_SPEED)
                if option in source_options
                and entry.options.get(option) not in (None, "")
            },
        }

    def _get_source(self) -> TextToSpeechEntity:
        """Look the source up each time, since it may have been reloaded."""
        source = self.hass.data[DATA_COMPONENT].get_entity(self._source_id)
        if source is None or source is self:
            raise HomeAssistantError(f"{self._source_id} is not available")
        return source

    @callback
    def async_get_supported_voices(self, language: str) -> list[Voice] | None:
        """Offer the voices of the source."""
        source = self.hass.data[DATA_COMPONENT].get_entity(self._source_id)
        return source.async_get_supported_voices(language) if source else None

    async def async_get_tts_audio(
        self, message: str, language: str, options: Mapping[str, Any]
    ) -> TtsAudioType:
        """Let the source speak and add the effect."""
        settings = {**(self.default_options or {}), **options}
        effect = settings.pop(CONF_EFFECT)
        if effect not in EFFECTS:
            raise HomeAssistantError(
                f"Unknown effect {effect}, use one of {', '.join(EFFECTS)}"
            )
        try:
            graph = build_filter(effect, float(settings.pop(CONF_STRENGTH)))
        except (TypeError, ValueError) as err:
            raise HomeAssistantError("The strength must be a number") from err

        async def message_gen() -> AsyncGenerator[str]:
            yield message

        response = await self._get_source().internal_async_stream_tts_audio(
            TTSAudioRequest(language, settings, message_gen())
        )
        audio = b"".join([chunk async for chunk in response.data_gen])
        return "mp3", await self._async_apply(audio, graph)

    async def _async_apply(self, audio: bytes, graph: str) -> bytes:
        """Run the audio through ffmpeg."""
        process = await asyncio.create_subprocess_exec(
            ffmpeg.get_ffmpeg_manager(self.hass).binary,
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            "pipe:0",
            "-filter_complex",
            graph,
            "-map",
            "[result]",
            "-f",
            "mp3",
            "-q:a",
            "2",
            "pipe:1",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            async with asyncio.timeout(FFMPEG_TIMEOUT):
                result, error = await process.communicate(audio)
        except TimeoutError as err:
            raise HomeAssistantError("Adding the effect took too long") from err
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()
        if process.returncode or not result:
            _LOGGER.error("ffmpeg failed: %s", error.decode(errors="replace").strip())
            raise HomeAssistantError("Adding the effect failed")
        return result
