"""Config flow for Voice FX."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
)

from .const import (
    CONF_EFFECT,
    CONF_PITCH,
    CONF_SOURCE,
    CONF_SPEED,
    CONF_STRENGTH,
    CONF_VOICE,
    DEFAULT_STRENGTH,
    DOMAIN,
)
from .effects import EFFECTS


def _own_entities(hass: HomeAssistant) -> list[str]:
    """Return our own entities, which would only loop as a source."""
    return [
        entity.entity_id
        for entity in er.async_get(hass).entities.values()
        if entity.platform == DOMAIN
    ]


def _options_schema(hass: HomeAssistant) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_SOURCE): EntitySelector(
                EntitySelectorConfig(domain="tts", exclude_entities=_own_entities(hass))
            ),
            vol.Required(CONF_EFFECT, default="dwarf"): SelectSelector(
                SelectSelectorConfig(options=list(EFFECTS), translation_key="effect")
            ),
            vol.Required(CONF_STRENGTH, default=DEFAULT_STRENGTH): NumberSelector(
                NumberSelectorConfig(
                    min=0,
                    max=100,
                    step=1,
                    unit_of_measurement="%",
                    mode=NumberSelectorMode.SLIDER,
                )
            ),
            vol.Optional(CONF_VOICE): TextSelector(),
            vol.Optional(CONF_PITCH): NumberSelector(
                NumberSelectorConfig(min=-20, max=20, step=0.5, mode=NumberSelectorMode.BOX)
            ),
            vol.Optional(CONF_SPEED): NumberSelector(
                NumberSelectorConfig(min=0.25, max=4, step=0.01, mode=NumberSelectorMode.BOX)
            ),
        }
    )


class VoiceFxConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the initial setup."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the name, the source and the effect."""
        if user_input is not None:
            name = user_input.pop(CONF_NAME)
            return self.async_create_entry(title=name, data={}, options=user_input)
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {vol.Required(CONF_NAME, default="Voice FX"): TextSelector()}
            ).extend(_options_schema(self.hass).schema),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return VoiceFxOptionsFlow()


class VoiceFxOptionsFlow(OptionsFlow):
    """Change the source or the effect later."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the current settings."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                _options_schema(self.hass), self.config_entry.options
            ),
        )
