"""Original score and UI sounds for PCB Vision. Run with Python + NumPy.

Optional cues.json holds two lists of times in seconds for clicks and moves.
The score is deterministic. It contains no recorded samples.
"""

import json
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np

WORK = Path(__file__).resolve().parent / "work"
RATE = 48_000
BEAT = 60 / 96
BAR = 4 * BEAT
FRAMES = 24 * round(BAR * RATE)
TAU = 2 * np.pi
RNG = np.random.default_rng(951)


def seconds(length):
    return np.arange(round(RATE * length)) / RATE


def hz(pitch):
    return 440 * 2 ** ((pitch - 69) / 12)


def gate(t, attack, release):
    """Short raised-cosine ramps on both edges prevent discontinuities."""
    return (np.sin(np.minimum(t / attack, 1) * np.pi / 2)
            * np.sin(np.minimum((t[-1] - t) / release, 1) * np.pi / 2)) ** 2


def layer(bus, when, sound, level=1.0, pan=0.0):
    i = round(when * RATE)
    lo, hi = max(0, i), min(FRAMES, i + len(sound))
    if hi <= lo:
        return
    clip = sound[lo - i:hi - i]
    bus[lo:hi, 0] += clip * (level * np.sqrt(1 - pan))
    bus[lo:hi, 1] += clip * (level * np.sqrt(1 + pan))


def noise(length, low, high):
    f = np.fft.rfftfreq(length, 1 / RATE)
    spectrum = np.fft.rfft(RNG.normal(size=length))
    spectrum *= (1 - np.exp(-(f / low) ** 4)) * np.exp(-(f / high) ** 4)
    signal = np.fft.irfft(spectrum, n=length)
    return signal / signal.std()


@lru_cache(None)
def pad(note, side):
    t = seconds(BAR + 1.13)
    f = hz(note)
    phase = TAU * f * t
    drift = np.sin(TAU * (.31 + .02 * (note % 4)) * t + side * 1.2)
    # Two slow oscillators with slight beating and a soft opening harmonic.
    tone = np.sin(phase * (1 + side * .0008) + .32 * drift)
    tone += .46 * np.sin(phase * (1 - side * .0021) - side)
    tone += .22 * np.sin(phase * 2.002 + .8 * drift)
    tone += .13 * np.sin(phase * 3.001 - .3 * drift) * np.exp(-t * 1.1)
    return tone * gate(t, .35, 1.13) * (.8 + .2 * np.cos(3 * t))


@lru_cache(None)
def keys(note, short):
    t = seconds(.82 if short else 2.18)
    p = TAU * hz(note) * t
    modulation = (.26 if short else .51) * np.exp(-10 * t) * np.sin(2 * p)
    sound = np.sin(p + modulation) + .37 * np.sin(1.0017 * p + .31)
    sound += .23 * np.sin(2.004 * p) * np.exp(-3.5 * t)
    sound += .13 * np.sin(3.99 * p) * np.exp(-18 * t)
    return sound * gate(t, .004, .25) * np.exp(-t * (7.7 if short else 2.55))


@lru_cache(None)
def bass(note, beats):
    t = seconds(beats * BEAT)
    phase = TAU * hz(note) * (t + .0006 * (1 - np.exp(-55 * t)))
    body = np.sin(phase) + .33 * np.sin(phase * 2)
    body += (.17 * np.sin(phase * 3) + .08 * np.sin(phase * 4)) * np.exp(-5 * t)
    return np.tanh(body * 1.12) * np.exp(-1.05 * t) * gate(t, .022, .095)


def kick():
    t = seconds(.47)
    p = TAU * (51.9 * t + 97 * .028 * (1 - np.exp(-t / .028))
               + 389 * .002 * (1 - np.exp(-t / .002)))
    tone = np.tanh(1.55 * np.sin(p) + .13 * np.sin(p * 2)) * np.exp(-8.1 * t)
    transient = .13 * noise(t.size, 1100, 4600) * np.exp(-215 * t)
    return (tone + transient) * gate(t, .0006, .12)


def rim():
    t = seconds(.24)
    wavelet = noise(t.size, 1150, 7650)
    envelope = sum(np.exp(-85 * abs(t - offset)) for offset in (.002, .013, .022))
    sound = .34 * wavelet * envelope + .42 * np.exp(-17 * t) * noise(t.size, 630, 5100)
    sound += .81 * np.sin(TAU * (215 * t - .77 * np.exp(-t * 60))) * np.exp(-27 * t)
    return sound * gate(t, .0012, .04)


def hat(decay):
    t = seconds(.17)
    signal = noise(t.size, 5550, 11500) + .23 * noise(t.size, 2100, 5900)
    return signal * gate(t, .0028, .035) * np.exp(-decay * t)


def space(stems):
    """Diffuse stereo tail and dotted eighth-note echoes on the pitched instruments."""
    wet = np.zeros_like(stems)
    for k, level in enumerate((.15, .083, .039), 1):
        shift = round(.75 * BEAT * RATE * k)
        wet[shift:] += stems[:-shift, ::-1 if k % 2 else 1] * level
    t = seconds(1.8)
    n = 1 << (FRAMES + len(t) - 1).bit_length()
    for channel in (0, 1):
        tail = noise(t.size, 275, 4750) * np.exp(-3.25 * t) * gate(t, .026, .21)
        tail *= .24 / np.linalg.norm(tail)
        spectrum = np.fft.rfft(stems[:, channel] + wet[:, channel], n)
        spectrum *= np.fft.rfft(tail, n)
        wet[:, channel] += np.fft.irfft(spectrum, n)[:FRAMES]
    return stems + wet


# MIDI pitches in concert A. Inverted voicings keep the top lines connected.
VOICES = {
    "D": (38, (54, 57, 61, 64)),  # Dmaj9
    "A/C": (37, (52, 57, 59, 64)),
    "F": (30, (52, 56, 57, 61)),
    "E": (40, (47, 54, 56, 61)),
    "B": (35, (50, 54, 57, 61)),
    "C": (37, (52, 56, 59, 64)),
    "A": (33, (52, 57, 59, 61)),
}
PROGRESSION = (
    "D", "A/C", "F", "E", "D", "A/C", "F", "E",
    "B", "A", "D", "E", "F", "A/C", "D", "E",
    "B", "C", "D", "E", "D", "E", "A", "A",
)

# Open spaces leave room for narration, mouse movements and interface sounds.
MELODY = {
    0: ((.25, 76), (.75, 73), (1.5, 69), (3.25, 73)),
    1: ((.5, 71), (2, 69)),
    3: ((2.5, 68), (3.5, 71)),
    4: ((0, 73), (1.5, 69), (2.75, 76)),
    5: ((.5, 71), (2.5, 69)),
    7: ((.75, 68), (2, 66), (3, 64)),
    8: ((.5, 66), (1.5, 69), (2.75, 73)),
    9: ((.5, 71), (1.25, 69), (3, 64)),
    10: ((1.5, 73), (2, 76), (3.5, 78)),
    11: ((.75, 76), (2.5, 71)),
    12: ((0, 73), (2, 68), (3.5, 69)),
    13: ((1.5, 64),),
    14: ((.5, 66), (1, 69), (2.5, 76)),
    15: ((.5, 71), (2.5, 68)),
    16: ((0, 69), (1.5, 66), (2.75, 73)),
    17: ((.5, 71), (1.25, 68), (3, 76)),
    18: ((.25, 73), (1, 74), (2, 76), (3.5, 78)),
    19: ((.5, 76), (2, 71), (3.25, 68)),
    20: ((.25, 76), (.75, 73), (1.5, 69), (3.25, 73)),
    21: ((.5, 71), (2, 68)),
    22: ((0, 69), (.5, 73), (1.5, 76)),
    23: ((0, 69),),
}


def compose():
    pitched = np.zeros((FRAMES, 2), np.float32)
    rhythm = np.zeros_like(pitched)
    duck = np.ones(FRAMES, np.float32)
    drum = kick()
    for bar, chord in enumerate(PROGRESSION):
        start = bar * BAR
        root, notes = VOICES[chord]
        groove = 2 <= bar <= 11 or 14 <= bar <= 21
        peak = 8 <= bar <= 11 or 16 <= bar <= 19
        if bar != 23:
            for j, note in enumerate(notes):
                for side in (-1, 1):
                    layer(pitched, start - .09, pad(note, side), .022, side * .84)
                layer(pitched, start + j * .014, keys(note, False), .038, (j - 1.5) * .26)
        for j, (position, note) in enumerate(MELODY.get(bar, ())):
            layer(pitched, start + position * BEAT, keys(note, False),
                  .076 if j == 0 else .061, .23 * np.sin(bar + j))
        if 1 <= bar <= 21 and bar != 12:
            pattern = (0, 2, 1, 3, 0, 1, 2, 3) if bar % 2 else (1, 0, 3, 2, 0, 3, 1, 2)
            for j, index in enumerate(pattern):
                if j == 0 or (not groove and j % 2 == 0):
                    continue
                note = notes[index] + (12 if j in (3, 6) else 0)
                layer(pitched, start + j * .5 * BEAT + (j % 2) * .009,
                      keys(note, True), .037 if j % 2 else .022, (-1) ** j * .55)
        if not groove:
            if bar != 23:
                layer(rhythm, start, bass(root, 3.85), .107)
            if bar not in (12, 22):
                continue
        else:
            for offset, pitch, length, volume in (
                (.07, root, 1.1, .21), (1.53, root + 12, .34, .087),
                (2.06, root, .73, .20), (2.83, root, .39, .115),
                (3.51, root + 12, .35, .085),
            ):
                layer(rhythm, start + offset * BEAT, bass(pitch, length), volume)
        pulse = (0,) if not groove else ((0, 1, 2, 3) if peak else (0, 1.5, 2.5))
        for i in pulse:
            onset = start + i * BEAT
            layer(rhythm, onset, drum, .35 if i == 0 else .31)
            first = round(onset * RATE)
            curve = 1 - .36 * np.exp(-seconds(.34) * 13)
            duck[first:first + curve.size] = curve
        if groove:
            for offset in (1, 3):
                layer(rhythm, start + offset * BEAT + .009, rim(), .068)
            for i in range(8):
                if i % 2 == 0 and not peak:
                    continue
                layer(rhythm, start + i * BEAT / 2 + RNG.uniform(.002, .012),
                      hat(30 if i == 7 else 52), .03 if i % 2 else .012, .32 * (-1) ** i)
            if peak:
                for i in (3, 9, 13, 15):
                    layer(rhythm, start + i * BEAT / 4 + .014, hat(74), .014, .55)
    return rhythm + space(pitched) * duck[:, None]


def cues(mix, timeline):
    for i, when in enumerate(timeline.get("clicks", [])):
        # Soft mechanical tap with two contact sounds and a faint glassy ring.
        t = seconds(.098)
        for j, delay in enumerate((0, .051)):
            pitch = (945 + 50 * (i % 3)) * (1 + .42 * j)
            tap = .48 * noise(t.size, 790, 5850) * np.exp(-t * 220)
            tap += np.sin(TAU * pitch * t) * np.exp(-t * 145)
            tap += .31 * np.sin(TAU * 2.2 * pitch * t) * np.exp(-t * 95)
            layer(mix, when + delay, tap * gate(t, .00075, .02), .132 if not j else .062)
    for i, when in enumerate(timeline.get("moves", [])):
        t = seconds(.70)
        shell = gate(t, .22, .48)
        motion = np.sin(np.pi * t / .7)
        soft = noise(t.size, 205, 1150) * .025
        air = noise(t.size, 2150, 9500) * .006
        for side in (-1, 1):
            pan = .83 * side * (-1) ** i
            layer(mix, when - .22, shell * (soft + air * motion) * (.5 + side * (t - .35)), .86, pan)


def render():
    WORK.mkdir(parents=True, exist_ok=True)
    path = WORK.parent / "cues.json"
    timeline = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
    music = compose()
    cues(music, timeline)
    music *= gate(seconds(60), .11, 2.18)[:, None]
    # Remove subsonic content and keep AAC encoding headroom.
    frequency = np.fft.rfftfreq(FRAMES, 1 / RATE)
    eq = (1 - np.exp(-(frequency / 31) ** 6)) * np.exp(-(frequency / 17700) ** 8)
    for channel in (0, 1):
        music[:, channel] = np.fft.irfft(np.fft.rfft(music[:, channel]) * eq)
    music = .84 * np.tanh(music * (.144 / np.sqrt(np.mean(music ** 2))))
    print("Stereo RMS %.2f dBFS, peak %.2f dBFS" % (
        10 * np.log10(np.mean(music ** 2)), 20 * np.log10(np.max(abs(music)))))
    print("UI cues:", {key: len(values) for key, values in timeline.items()})
    with wave.open(str(WORK / "mix.wav"), "wb") as track:
        track.setparams((2, 2, RATE, FRAMES, "NONE", ""))
        track.writeframes(np.rint(music * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    render()
