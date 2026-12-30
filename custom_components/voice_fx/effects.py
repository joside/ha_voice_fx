"""The effects, as ffmpeg filter graphs.

Only filters built into ffmpeg itself are used, so every effect works with the
ffmpeg that ships with Home Assistant (no librubberband needed).
"""

from __future__ import annotations

from collections.abc import Callable

SAMPLE_RATE = 24000


def _shift(semitones: float, tempo: float = 1.0) -> str:
    """Shift pitch and timbre like a tape running at another speed.

    Pitch controls of TTS engines usually keep the timbre, which still sounds
    like the same person. Playing the samples faster moves both; atempo then
    restores the speaking rate.
    """
    factor = 2 ** (semitones / 12)
    # atempo accepts no less than 0.5, so split the correction into two steps
    step = (tempo / factor) ** 0.5
    return (
        f"asetrate={round(SAMPLE_RATE * factor)},"
        f"aresample={SAMPLE_RATE},atempo={step:.4f},atempo={step:.4f}"
    )


def _dwarf(amount: float) -> str:
    return f"[in]{_shift(16 * amount, 1.08)},treble=g=4:f=3000[out]"


def _giant(amount: float) -> str:
    return (
        f"[in]{_shift(-10 * amount, 0.95)},bass=g={6 * amount:.1f}:f=120,"
        f"aecho=0.8:0.7:60:{0.3 * amount:.3f}[out]"
    )


def _collective(amount: float) -> str:
    """Many voices speaking as one, slightly apart, in a metal hall."""
    layers = [(-1.0, 0, 1.0), (-4.0, 14, 0.9), (2.0, 23, 0.6), (-7.0, 34, 0.8)]
    split = "".join(f"[l{i}]" for i in range(len(layers)))
    graph = [f"[in]asplit={len(layers)}{split}"]
    for index, (semitones, delay, volume) in enumerate(layers):
        # The first voice stays in front, the others fade in with the strength
        level = volume if index == 0 else volume * min(1.0, 2 * amount)
        graph.append(
            f"[l{index}]{_shift(semitones * min(1.5, 0.5 + amount))},"
            f"adelay={round(delay * (0.5 + amount))},volume={level:.3f}[v{index}]"
        )
    mix = "".join(f"[v{i}]" for i in range(len(layers)))
    graph.append(
        f"{mix}amix=inputs={len(layers)}:normalize=0,volume=1.1,"
        # A very short comb filter makes it metallic, the longer taps are the hall
        f"aecho=0.8:0.8:7|11:{0.6 * amount:.3f}|{0.5 * amount:.3f},"
        f"aecho=0.8:0.8:55|90:{0.5 * amount:.3f}|{0.35 * amount:.3f},"
        "highpass=f=80[out]"
    )
    return ";".join(graph)


def _robot(amount: float) -> str:
    """Zero the phase of every frame, which removes the melody of speech."""
    return (
        "[in]asplit=2[dry][wet];"
        "[wet]afftfilt=real='hypot(re,im)':imag='0':win_size=512:overlap=0.75,"
        f"volume={1.2 + 2.6 * amount:.3f}[fx];"
        f"[dry]volume={max(0.0, 0.6 - 1.2 * amount):.3f}[clean];"
        "[clean][fx]amix=inputs=2:normalize=0[out]"
    )


def _radio(amount: float) -> str:
    """Two-way radio: narrow band, compressed and slightly crushed."""
    return (
        f"[in]highpass=f={round(200 + 400 * amount)},"
        f"lowpass=f={round(4200 - 2000 * amount)},"
        "acompressor=threshold=0.05:ratio=8:attack=5:release=80:makeup=4,"
        f"acrusher=bits={round(12 - 6 * amount)}:mode=log:mix={0.5 * amount:.3f},volume=1.7[out]"
    )


EFFECTS: dict[str, Callable[[float], str]] = {
    "dwarf": _dwarf,
    "collective": _collective,
    "giant": _giant,
    "robot": _robot,
    "radio": _radio,
}


def build_filter(effect: str, strength: float) -> str:
    """Return the -filter_complex graph for an effect.

    strength is a percentage. At 0 the speech passes through unchanged.
    """
    amount = min(100.0, max(0.0, strength)) / 100
    prepare = f"[0:a]aformat=channel_layouts=mono,aresample={SAMPLE_RATE}"
    finish = "alimiter=limit=0.9:level=0"
    if amount == 0:
        return f"{prepare},{finish}[result]"
    return f"{prepare}[in];{EFFECTS[effect](amount)};[out]{finish}[result]"
