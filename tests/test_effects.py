"""Tests for the filter graphs, run through the real ffmpeg."""

import array
import math
import subprocess

import pytest

from custom_components.voice_fx.effects import EFFECTS, SAMPLE_RATE, build_filter


def _render(audio: bytes, effect: str, strength: float) -> array.array:
    result = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", "pipe:0", "-filter_complex", build_filter(effect, strength),
         "-map", "[result]", "-f", "s16le", "pipe:1"],
        input=audio, capture_output=True,
    )
    assert result.returncode == 0, result.stderr.decode()
    return array.array("h", result.stdout)


def _level(samples: array.array, frequency: float) -> float:
    """Strength of one frequency (Goertzel)."""
    part = samples[6000:18000]
    coefficient = 2 * math.cos(2 * math.pi * frequency / SAMPLE_RATE)
    one = two = 0.0
    for sample in part:
        one, two = sample + coefficient * one - two, one
    return math.sqrt(max(0.0, one**2 + two**2 - coefficient * one * two)) / len(part)


@pytest.mark.parametrize("effect", EFFECTS)
@pytest.mark.parametrize("strength", [0, 1, 50, 100])
def test_effects_render(tone: bytes, effect: str, strength: int) -> None:
    samples = _render(tone, effect, strength)
    assert 0.7 * SAMPLE_RATE < len(samples) < 2 * SAMPLE_RATE
    assert 1000 < max(samples) <= 32767 * 0.95


def test_zero_strength_keeps_the_pitch(tone: bytes) -> None:
    samples = _render(tone, "dwarf", 0)
    assert _level(samples, 200) > 10 * _level(samples, 317)


def test_dwarf_raises_the_pitch(tone: bytes) -> None:
    samples = _render(tone, "dwarf", 50)
    assert _level(samples, 200 * 2 ** (8 / 12)) > 10 * _level(samples, 200)


def test_giant_lowers_the_pitch(tone: bytes) -> None:
    samples = _render(tone, "giant", 60)
    assert _level(samples, 200 * 2 ** (-6 / 12)) > 10 * _level(samples, 200)


def test_strength_is_clamped() -> None:
    assert build_filter("dwarf", 500) == build_filter("dwarf", 100)
    assert build_filter("dwarf", -5) == build_filter("dwarf", 0)
