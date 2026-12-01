#!/usr/bin/env python3
"""
Banda sonora de la v3: colchón armónico por capítulo, pulso, y foley en cada corte.
Todo sintetizado con numpy; la narración viene de v3/vo/*.mp3.

Salida: v3/mix3.wav (48 kHz, estéreo, PCM16).
"""
import json, math, os, subprocess
import numpy as np

import render3 as R

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 48000
DUR = R.DUR
N = int((DUR + 2) * SR)
buf = np.zeros((N, 2), np.float64)


def add(sig, at, gain=1.0, pan=0.0):
    i = int(at * SR)
    if i >= N or i < 0:
        return
    n = min(len(sig), N - i)
    if n <= 0:
        return
    l = gain * math.sqrt(max(0.0, (1 - pan) / 2))
    r = gain * math.sqrt(max(0.0, (1 + pan) / 2))
    buf[i:i + n, 0] += sig[:n] * l
    buf[i:i + n, 1] += sig[:n] * r


def env(n, a=0.02, r=0.2, hold=1.0):
    e = np.full(n, hold, np.float64)
    na, nr = max(1, int(a * SR)), max(1, int(r * SR))
    na = min(na, n)
    nr = min(nr, n)
    e[:na] *= np.linspace(0, 1, na) ** 1.5
    e[n - nr:] *= np.linspace(1, 0, nr) ** 1.2
    return e


def tone(freq, dur, kind="sine", detune=0.0, harm=0.0):
    t = np.arange(int(dur * SR)) / SR
    s = np.sin(2 * np.pi * freq * t)
    if harm:
        s += harm * np.sin(2 * np.pi * freq * 2 * t + 0.7)
    if detune:
        s += 0.6 * np.sin(2 * np.pi * freq * (1 + detune) * t + 1.3)
    return s


def noise(dur, lo=0.2, hi=0.6):
    n = int(dur * SR)
    x = np.random.default_rng(3).standard_normal(n)
    # paso bajo barato: media móvil
    k = max(1, int(SR * 0.004))
    x = np.convolve(x, np.ones(k) / k, mode="same")
    return x


# ─────────────────────────────────── narración
VO = {}
for i in range(1, 11):
    p = os.path.join(HERE, "v3", "vo", f"c{i}.mp3")
    if os.path.exists(p):
        VO[f"c{i}"] = p

PLACE = []
for row in R.CH_INFO:
    if row[6] in VO:
        PLACE.append((row[4] + 3.4, VO[row[6]]))

vo_mix = os.path.join(HERE, "v3", "vo_all.wav")
if PLACE:
    ff = None
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        ff = "ffmpeg"
    args = [ff, "-y", "-hide_banner", "-loglevel", "error"]
    filt = []
    for at, p in PLACE:
        args += ["-i", p]
    for i, (at, p) in enumerate(PLACE):
        ms = int(at * 1000)
        filt.append(f"[{i}:a]adelay={ms}|{ms},aresample={SR},aformat=channel_layouts=stereo[v{i}]")
    mixin = "".join(f"[v{i}]" for i in range(len(PLACE)))
    filt.append(f"{mixin}amix=inputs={len(PLACE)}:normalize=0:dropout_transition=0[vout]")
    args += ["-filter_complex", ";".join(filt), "-map", "[vout]", "-ar", str(SR), "-ac", "2", vo_mix]
    subprocess.run(args, check=True)

# ─────────────────────────────────── colchón armónico
# una tríada por capítulo, con la tónica bajando: tensión que se resuelve al final
CHORDS = [(0, 8.0, 110.0), (8, 41.0, 98.0), (41.9, 88.5, 110.0), (89.4, 143.9, 92.5),
          (144.8, 201.1, 103.8), (202.0, 253.4, 87.3), (254.3, 310.0, 98.0),
          (310.9, 363.8, 116.5), (364.7, 415.3, 92.5), (416.2, 466.8, 103.8),
          (467.7, 523.3, 98.0), (524.2, DUR, 110.0)]
for (t0, t1, root) in CHORDS:
    dur = t1 - t0
    seg = np.zeros(int(dur * SR))
    for mult, g in ((1.0, 0.16), (1.5, 0.10), (2.0, 0.055), (2.997, 0.03)):
        seg += tone(root * mult, dur, detune=0.0025) * g
    # sub grave
    seg += tone(root / 2, dur) * 0.10
    seg *= env(len(seg), a=1.2, r=1.6) * 0.55
    add(seg, t0, 0.55, pan=0.0)

# pulso: un latido por segundo, más fuerte al entrar cada capítulo
for row in R.CH_INFO[:10]:
    t = row[4]
    for k in range(6):
        s = tone(52, 0.16) * env(int(0.16 * SR), a=0.004, r=0.12)
        add(s, t + k * 0.5, 0.30 - k * 0.03, pan=-0.15)

# ─────────────────────────────────── foley en cada corte de cámara
rng = np.random.default_rng(11)
for sc in R.SCENES:
    if sc["id"].startswith("c") or sc["id"] == "close":
        n = noise(0.22)
        n *= env(len(n), a=0.003, r=0.20) * 0.5
        add(n, sc["t0"], 0.10, pan=float(rng.uniform(-0.5, 0.5)))
        # pequeño "tick" del proyector
        tk = tone(1400, 0.035) * env(int(0.035 * SR), a=0.001, r=0.03)
        add(tk, sc["t0"], 0.05, pan=0.0)

# campanas suaves al empezar cada capítulo
for i, row in enumerate(R.CH_INFO[:10]):
    for m, g in ((1.0, 0.06), (2.02, 0.03), (3.01, 0.015)):
        c = tone(392.0 * m * (1 + 0.03 * i), 2.2) * env(int(2.2 * SR), a=0.01, r=2.0)
        add(c, row[4] + 0.2, g, pan=0.25 if i % 2 else -0.25)

# ─────────────────────────────────── mezcla final
music = buf.copy()
music /= max(1e-6, np.abs(music).max())
music *= 0.34

vo = np.zeros((N, 2))
try:
    ff = None
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    raw = subprocess.run([ff, "-v", "error", "-i", vo_mix, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    arr = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).astype(np.float64)
    m = min(N, len(arr))
    vo[:m] = arr[:m]
except Exception as e:
    print("aviso: sin narración", e)

vo /= max(1e-6, np.abs(vo).max())
vo *= 0.92

mix = vo + music * (0.9 - 0.5 * np.clip(np.abs(vo).max(axis=1)[:, None] * 8, 0, 1))
mix += np.random.default_rng(5).standard_normal((N, 2)) * 0.0015   # aire
mix = np.tanh(mix * 1.08) * 0.97

out = os.path.join(HERE, "v3", "mix3.wav")
import wave
with wave.open(out, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((np.clip(mix, -1, 1) * 32767).astype("<i2").tobytes())
print("escrito", out, round(DUR, 1), "s")
