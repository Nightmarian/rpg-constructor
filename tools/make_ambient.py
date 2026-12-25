"""Создаёт тихие фоновые треки редактора в assets/ambient (петли без щелчков).

Запуск: python tools/make_ambient.py
Свои файлы (wav, mp3, ogg, flac) можно просто положить в ту же папку.
"""
import math
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'assets' / 'ambient'
RATE = 16000
LENGTH = 56.0
N = int(RATE * LENGTH)


def note(name):
    names = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
    letter = name[0]
    shift = 0
    rest = name[1:]
    if rest and rest[0] == '#':
        shift, rest = 1, rest[1:]
    elif rest and rest[0] == 'b':
        shift, rest = -1, rest[1:]
    midi = 12 * (int(rest) + 1) + names[letter] + shift
    return 440.0 * 2 ** ((midi - 69) / 12)


def put(out, start, signal):
    start = int(start * RATE) % N
    end = start + len(signal)
    if end <= N:
        out[start:end] += signal
    else:
        cut = N - start
        out[start:] += signal[:cut]
        out[:end - N] += signal[cut:]


def tone(freq, length, attack, release, harmonics=(1.0, 0.3, 0.1), detune=0.0):
    t = np.arange(int(length * RATE)) / RATE
    env = np.minimum(1.0, t / attack) * np.minimum(1.0, (length - t) / release)
    wave_ = np.zeros_like(t)
    for k, amp in enumerate(harmonics, 1):
        wave_ += amp * np.sin(2 * math.pi * freq * k * t)
        if detune:
            wave_ += amp * 0.6 * np.sin(2 * math.pi * freq * k * (1 + detune) * t)
    return env * wave_


def pluck(freq, length=1.6, decay=3.0, harmonics=(1.0, 0.4, 0.2)):
    t = np.arange(int(length * RATE)) / RATE
    env = np.exp(-decay * t) * np.minimum(1.0, t * 400)
    return env * sum(a * np.sin(2 * math.pi * freq * k * t) for k, a in enumerate(harmonics, 1))


def echo(out, delay, feedback, times=4):
    result = out.copy()
    for i in range(1, times + 1):
        result += np.roll(out, int(delay * RATE * i)) * (feedback ** i)
    return result


def finish(out, peak=0.55):
    out = out - out.mean()
    out = out / max(1e-6, np.abs(out).max()) * peak
    return out


def save(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(data, -1, 1) * 32000).astype('<i2')
    with wave.open(str(OUT / (name + '.wav')), 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(pcm.tobytes())


def drift():
    out = np.zeros(N)
    chords = [('D3', 'A3', 'C4', 'E4', 'F4'), ('Bb2', 'F3', 'A3', 'D4', 'F4'), ('F3', 'C4', 'E4', 'A4', 'G4'), ('C3', 'G3', 'B3', 'E4', 'D4')]
    each = LENGTH / len(chords)
    for i, chord in enumerate(chords):
        for n in chord:
            put(out, i * each - 3.0, tone(note(n), each + 6.0, 4.0, 4.0, detune=0.003))
    rng = np.random.default_rng(7)
    for _ in range(14):
        put(out, rng.uniform(0, LENGTH), 0.18 * pluck(note(rng.choice(['A5', 'D5', 'F5', 'E5', 'C5'])), 2.5, 2.0, (1.0, 0.2)))
    return finish(echo(out, 0.37, 0.4))


def neon():
    out = np.zeros(N)
    beat = 60.0 / 84.0
    chords = [('A2', 'A3', 'C4', 'E4'), ('F2', 'F3', 'A3', 'C4'), ('C3', 'C4', 'E4', 'G4'), ('G2', 'G3', 'B3', 'D4')]
    bar = beat * 4
    total_bars = int(LENGTH / bar)
    for b in range(total_bars):
        chord = chords[b % 4]
        put(out, b * bar, 0.9 * pluck(note(chord[0]), bar, 1.2, (1.0, 0.5)))
        for i in range(8):
            n = chord[1 + (i * 2 + (i // 4)) % 3]
            put(out, b * bar + i * beat / 2, 0.35 * pluck(note(n) * (2 if i % 4 == 3 else 1), 0.9, 4.0))
        for n in chord[1:]:
            put(out, b * bar - 0.5, 0.12 * tone(note(n), bar + 1.0, 1.0, 1.0))
    return finish(echo(out, beat * 0.75, 0.35, 3))


def garden():
    out = np.zeros(N)
    scale = ['C4', 'D4', 'E4', 'G4', 'A4', 'C5', 'D5', 'E5']
    rng = np.random.default_rng(11)
    t = 0.0
    while t < LENGTH:
        put(out, t, 0.5 * pluck(note(rng.choice(scale)), 3.0, 1.6, (1.0, 0.25, 0.08)))
        t += rng.choice([1.4, 2.1, 2.8, 3.5])
    for i, n in enumerate(['C3', 'A2', 'F2', 'G2']):
        put(out, i * LENGTH / 4 - 2.0, 0.5 * tone(note(n), LENGTH / 4 + 4.0, 3.0, 3.0, (1.0, 0.2)))
    return finish(echo(out, 0.52, 0.5, 5))


def deep():
    out = np.zeros(N)
    t = np.arange(N) / RATE
    for freq, amp, rate in ((55.0, 1.0, 0.05), (82.41, 0.7, 0.07), (110.0, 0.4, 0.03), (164.81, 0.25, 0.09)):
        lfo = 0.6 + 0.4 * np.sin(2 * math.pi * rate * t)
        out += amp * lfo * np.sin(2 * math.pi * freq * t)
    rng = np.random.default_rng(3)
    for _ in range(10):
        f = rng.choice([440.0, 659.25, 880.0, 987.77])
        put(out, rng.uniform(0, LENGTH), 0.12 * tone(f, 6.0, 2.5, 3.0, (1.0, 0.1)))
    return finish(echo(out, 0.8, 0.45, 4))


def main():
    for name, make in (('Звёздный дрейф', drift), ('Неоновая ночь', neon), ('Лунный сад', garden), ('Глубокий космос', deep)):
        save(name, make())
        print('Готово:', name)


if __name__ == '__main__':
    main()
