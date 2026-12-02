#!/usr/bin/env python3
"""
CEUTA v5 — banda sonora: voz, pulsos y foley, todo sintetizado.

  · la música es una retícula: un pulso y un arpegio a 96 bpm
  · cada aparición de un dato cae en un pulso (la imagen y el sonido comparten
    el mismo archivo de tiempos, no se sincroniza después)
  · el foley sigue los materiales del papel: clac de imprenta, cuchilla, regla
  · mix a −14 LUFS con la voz 6 dB por encima de la música

Salida: v5/out/mix.wav (48 kHz, estéreo) y v5/out/cues.json
"""
import json
import os
import wave

import numpy as np

import scenes

SR = 48000
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")


# ─────────────────────────────────────────── utilidades
def t_(d):
    return np.arange(int(round(d * SR))) / SR


def env_exp(d, tau):
    return np.exp(-t_(d) / tau)


def rng(seed=7):
    return np.random.default_rng(seed)


def norm(x, p=1.0):
    m = np.abs(x).max()
    return x * (p / m) if m > 0 else x


def bp(x, lo, hi, o=2):
    from scipy.signal import butter, sosfilt
    return sosfilt(butter(o, [lo, hi], "band", fs=SR, output="sos"), x)


def lp(x, f, o=2):
    from scipy.signal import butter, sosfilt
    return sosfilt(butter(o, f, "low", fs=SR, output="sos"), x)


def hp(x, f, o=2):
    from scipy.signal import butter, sosfilt
    return sosfilt(butter(o, f, "high", fs=SR, output="sos"), x)


# ─────────────────────────────────────────── foley de imprenta
def clack(pitch=1.0, v=1.0):
    """Golpe seco de plancha: transitorio + dos resonancias cortas."""
    d = 0.10
    tt = t_(d)
    tr = hp(rng(1).standard_normal(len(tt)), 2200) * env_exp(d, 0.0022)
    res = sum(a * np.sin(2 * np.pi * f * pitch * tt) * env_exp(d, tau)
              for f, a, tau in [(1180, 0.55, 0.020), (2360, 0.35, 0.012), (640, 0.30, 0.030)])
    return norm(tr * 0.9 + res) * v


def snick(pitch=1.0, v=1.0):
    """Cuchilla: ruido muy corto y agudo."""
    d = 0.07
    x = hp(rng(2).standard_normal(len(t_(d))), 4200) * env_exp(d, 0.006)
    return norm(x) * v


def thump(f=64.0, v=1.0, d=0.34):
    tt = t_(d)
    x = np.sin(2 * np.pi * f * tt * (1 - 0.12 * tt / d)) * np.exp(-tt / 0.09)
    x += 0.25 * np.sin(2 * np.pi * f * 2 * tt) * np.exp(-tt / 0.05)
    return norm(x) * v


def tick(v=1.0):
    d = 0.03
    x = hp(rng(3).standard_normal(len(t_(d))), 6000) * env_exp(d, 0.003)
    return norm(x) * v


def note(f, dur=0.55, v=1.0, kind="marimba"):
    tt = t_(dur)
    if kind == "marimba":
        x = (np.sin(2 * np.pi * f * tt) * np.exp(-tt / 0.16)
             + 0.35 * np.sin(2 * np.pi * f * 4.0 * tt) * np.exp(-tt / 0.045)
             + 0.12 * np.sin(2 * np.pi * f * 9.2 * tt) * np.exp(-tt / 0.02))
    else:
        x = np.sin(2 * np.pi * f * tt) * np.exp(-tt / 0.35)
    return norm(x) * v


def pad(freqs, dur, v=1.0):
    tt = t_(dur)
    x = np.zeros_like(tt)
    for f in freqs:
        det = 1 + 0.0015 * np.sin(2 * np.pi * 0.13 * tt + f)
        x += np.sin(2 * np.pi * f * det * tt) / len(freqs)
    a = np.minimum(1, tt / 1.4) * np.minimum(1, (dur - tt) / 1.6)
    return norm(x * a) * v


# ─────────────────────────────────────────── mezcla
class Bus:
    def __init__(self, dur):
        self.n = int(dur * SR) + SR // 2
        self.buf = np.zeros((2, self.n), np.float32)

    def add(self, x, at, gain=1.0, pan=0.0):
        i = int(at * SR)
        if i >= self.n:
            return
        n = min(len(x), self.n - i)
        if n <= 0:
            return
        l = gain * (1 - max(0, pan))
        r = gain * (1 + min(0, pan))
        self.buf[0, i:i + n] += x[:n] * l
        self.buf[1, i:i + n] += x[:n] * r

    def write(self, path):
        x = np.clip(self.buf, -1, 1).T
        pcm = (x * 32767).astype("<i2")
        with wave.open(path, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm.tobytes())


def read_mp3(path):
    """Decodifica a float32 mono a 48 kHz usando ffmpeg."""
    import subprocess
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    raw = subprocess.run([ff, "-v", "quiet", "-i", path, "-f", "f32le", "-ac", "1",
                          "-ar", str(SR), "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def main():
    os.makedirs(OUT, exist_ok=True)
    DUR = scenes.DUR
    voice = Bus(DUR)
    music = Bus(DUR)
    fx = Bus(DUR)
    cues = []

    # ── voz
    for sc in scenes.SCENES:
        p = os.path.join(HERE, "vo", sc["id"] + ".mp3")
        if not os.path.exists(p):
            print("sin voz:", sc["id"])
            continue
        x = read_mp3(p)
        voice.add(x, sc["vstart"], 1.0)
        cues.append(dict(id=sc["id"], t0=round(sc["vstart"], 3),
                         t1=round(sc["vstart"] + len(x) / SR, 3),
                         dur=round(len(x) / SR, 3)))

    # ── pulso y arpegio (96 bpm: negra 0.625 s, corchea 0.3125)
    bpm = 96.0
    beat = 60.0 / bpm
    bar = beat * 4
    t = 0.0
    scale = [146.83, 174.61, 220.00, 293.66, 349.23]  # re menor abierta: D3 F3 A3 D4 F4
    i = 0
    while t < DUR - 1.0:
        k = t / DUR
        if 0.03 < k < 0.97:
            if i % 4 == 0:
                music.add(thump(58, 0.5), t, 0.55)
            music.add(note(scale[(i * 3) % len(scale)] * 2, 0.5, 0.20), t, 0.20, pan=0.2 if i % 2 else -0.2)
        t += beat / 2
        i += 1
    # colchón armónico por actos
    acts = {}
    for sc in scenes.SCENES:
        acts.setdefault(sc["act"], []).append(sc)
    for a, lst in acts.items():
        t0 = lst[0]["t0"]
        t1 = lst[-1]["t1"]
        ch = {"A": [73.42, 110.0, 146.83], "B": [87.31, 130.81, 174.61],
              "C": [65.41, 98.0, 130.81], "D": [73.42, 116.54, 146.83],
              "E": [82.41, 123.47, 164.81], "F": [73.42, 110.0, 146.83]}[a]
        music.add(pad(ch, t1 - t0 + 1.2, 0.30), t0 - 0.3, 0.30)

    # ── foley: cada dato entra con un clac; los cortes, con cuchilla
    for sc in scenes.SCENES:
        fx.add(clack(1.0 + 0.12 * (sc["idx"] % 3), 0.55), sc["t0"] + 0.12, 0.35)
        fx.add(thump(72, 0.35), sc["t0"], 0.16)
        fx.add(snick(1.0, 0.25), sc["t0"] + 0.55, 0.18)
        if sc.get("stamp"):
            fx.add(clack(0.72, 0.9), sc["t0"] + 2.1, 0.5)
    # intro y cierre
    fx.add(thump(52, 0.9, 0.9), 0.2, 0.5)
    fx.add(snick(0.9, 0.5), 0.55, 0.35)
    for i in range(12):
        fx.add(tick(0.35), 0.9 + i * 0.062, 0.12, pan=-0.6 + i * 0.1)
    fx.add(thump(48, 0.9, 1.2), DUR - scenes.OUTRO + 0.1, 0.45)

    # ── mezcla: voz 6 dB sobre música, música ducked bajo la voz
    v = voice.buf
    duck = np.ones(voice.n, np.float32)
    env = np.abs(v[0]) + np.abs(v[1])
    win = int(0.12 * SR)
    k = np.ones(win, np.float32) / win
    envs = np.convolve(env, k, mode="same")
    thr = envs.mean() * 1.1
    duck = np.clip(1.0 - 0.55 * np.clip((envs - thr) / (thr + 1e-6), 0, 1), 0.35, 1.0)
    m = music.buf * duck
    mix = v * 0.92 + m * 0.34 + fx.buf * 0.5
    # normaliza a −14 LUFS aproximados (medido con ffmpeg después)
    peak = np.abs(mix).max()
    if peak > 0:
        mix = mix / peak * 0.89
    out = os.path.join(OUT, "mix_raw.wav")
    pcm = (np.clip(mix, -1, 1).T * 32767).astype("<i2")
    with wave.open(out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    json.dump(dict(dur=round(DUR, 3), cues=cues), open(os.path.join(OUT, "cues.json"), "w"), indent=1)
    print("mix:", out, round(len(mix[0]) / SR, 2), "s ·", len(cues), "líneas de voz")


if __name__ == "__main__":
    main()
