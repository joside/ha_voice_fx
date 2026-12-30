# ha_voice_fx

Home Assistant integration that adds sound effects to any text-to-speech engine: let your smart home speak
like a dwarf, a collective of many voices, a giant, a robot or a two-way radio.

It creates an additional TTS engine. Your original one stays unchanged, and no extra cloud service is involved:
the effect is added locally with the ffmpeg that ships with Home Assistant.

## Effects

| Effect | Sound | Sample (German) |
|---|---|---|
| – | original voice | [original.mp3](samples/original.mp3) |
| `dwarf` | small and shrill | [dwarf.mp3](samples/dwarf.mp3) |
| `collective` | many voices speaking as one in a metal hall | [collective.mp3](samples/collective.mp3) |
| `giant` | deep and slow | [giant.mp3](samples/giant.mp3) |
| `robot` | monotone machine voice | [robot.mp3](samples/robot.mp3) |
| `radio` | narrow, compressed two-way radio | [radio.mp3](samples/radio.mp3) |

All samples use a strength of 50 %.

**Why not just use the pitch setting of the TTS engine?** It usually keeps the timbre, so an adult simply sounds
like a teenager. This integration shifts pitch *and* timbre, like a tape running at another speed.

## Installation

### HACS (custom repository)

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=joside&repository=ha_voice_fx&category=integration)

1. Use the button above, or HACS → ⋮ → *Custom repositories* → add `https://github.com/joside/ha_voice_fx`
   with type *Integration*.
2. Download it and restart Home Assistant.

### Manual

Copy `custom_components/voice_fx` to `config/custom_components/` and restart Home Assistant.

### Setup

[![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=voice_fx)

Choose a name, the TTS engine that does the talking, an effect and its strength (0 % = unchanged).
Voice, pitch and speed are optional and passed on if the engine supports them. Add the integration again for
every further voice.

## Usage

Select the new engine in a voice assistant, or use it in automations:

```yaml
action: tts.speak
target:
  entity_id: tts.voice_fx
data:
  media_player_entity_id: media_player.office
  message: The doorbell rang. I am not opening.
```

Effect and strength can be changed per call, along with all options of the underlying engine:

```yaml
  options:
    effect: collective
    strength: 80
```

## Good to know

- The effect needs the complete audio first, so speech is not streamed while it is generated.
- Tested with Home Assistant 2026.10 and 2026.11.

## Troubleshooting

```yaml
logger:
  logs:
    custom_components.voice_fx: debug
```

## Credits

The samples were made with the [Piper](https://github.com/OHF-Voice/piper1-gpl) voice *Thorsten*.
