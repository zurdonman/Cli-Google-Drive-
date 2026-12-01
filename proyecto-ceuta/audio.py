#!/usr/bin/env python3
"""
Banda sonora del film: colchón sintetizado + campanas por capa + foley procedural,
mezclado con la narración. Todo generado con numpy: cero material de terceros.

Salida: mix.wav (48 kHz, estéreo, float32→PCM16), listo para loudnorm en ffmpeg.
"""
import json, os, math
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 48000
DUR_JSON = {x["id"]: x for x in json.load(open(os.path.join(HERE, "dur.json"), encoding="utf-8"))}
DUR = DUR_JSON["l9"]["t1"] + 9.0
N = int((DUR + 1.0) * SR)


def t_axis():
    return np.arange(N) / SR


def env_adsr(n, a=0.01, d=0.1, s=0.7, r=0.3, hold=0.5):
    t = np.linspace(0, 1, n, endpoint=False)
    e = np.ones(n)
    na, nd, nr = int(a * n), int(d * n), int(r * n)
    e[:na] = np.linspace(0, 1, na)
    e[-nr:] = np.linspace(1, 0, nr)
    e[na:na + nd] = 1 - (1 - s) * np.linspace(0, 1, nd)[:len(e[na:na + nd])]
    return e


def add(buf, sig, at, gain=1.0, pan=0.0):
    i = int(at * SR)
    n = len(sig)
    if i >= buf.shape[0]:
        return
    n = min(n, buf.shape[0] - i)
    l = gain * math.sqrt((1 - pan) / 2)
    r = gain * math.sqrt((1 + pan) / 2)
    buf[i:i + n, 0] += sig[:n] * l
    buf[i:i + n, 1] += sig[:n] * r


def bell(freq, dur=2.6, amp=1.0):
    t = np.arange(int(dur * SR)) / SR
    sig = np.zeros_like(t)
    for k, (mul, g) in enumerate([(1.0, 1.0), (2.01, 0.42), (3.03, 0.20), (4.98, 0.10)]):
        sig += g * np.sin(2 * math.pi * freq * mul * t + k)
    sig *= np.exp(-t * 2.1)
    return 0.25 * amp * sig


def click(amp=1.0):
    t = np.arange(int(0.05 * SR)) / SR
    n = np.random.default_rng(3).normal(0, 1, len(t)) * np.exp(-t * 90)
    n = np.convolve(n, np.ones(4) / 4, mode="same")
    return 0.18 * amp * n


def thump(amp=1.0):
    t = np.arange(int(0.35 * SR)) / SR
    f = 62 * np.exp(-t * 6) + 38
    return 0.22 * amp * np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-t * 9)


def pad(dur, freq, amp=1.0):
    t = np.arange(int(dur * SR)) / SR
    v = (np.sin(2 * math.pi * freq * t)
         + 0.5 * np.sin(2 * math.pi * freq * 1.5 * t + 0.7)
         + 0.25 * np.sin(2 * math.pi * freq * 2.0 * t + 1.3))
    lfo = 0.85 + 0.15 * np.sin(2 * math.pi * 0.11 * t)
    fade = np.minimum(t / 3.0, 1.0) * np.minimum((dur - t) / 3.0, 1.0)
    return 0.09 * amp * v * lfo * np.clip(fade, 0, 1)


def main():
    buf = np.zeros((N, 2), np.float64)

    # --- colchón: re menor grave, en dos capas que respiran
    add(buf, pad(DUR, 55.0, 1.0), 0.0)
    add(buf, pad(DUR, 82.4, 0.55), 2.0)
    add(buf, pad(DUR, 110.0, 0.35), 14.0)

    # --- una campana por capa (escala de re menor natural)
    starts = [0.0, 6.0, 14.0, 21.5, 31.0, 40.5, 45.5, 54.0, 63.5]
    notes = [220.0, 233.1, 261.6, 293.7, 311.1, 349.2, 392.0, 415.3, 440.0]
    for i, (st, f) in enumerate(zip(starts, notes)):
        if i > 0:
            add(buf, click(0.7), st - 0.03, 0.7, pan=-0.25)
        add(buf, bell(f, 3.0, 0.9), st + 0.02, 0.85, pan=0.15 * (1 if i % 2 else -1))

    # --- escena 02: pulsos que aceleran con la marea (cada 10.000 personas)
    t0 = 6.4
    for k in range(14):
        at = t0 + 0.34 * k ** 1.28
        if at < 13.4:
            add(buf, thump(0.8), at, 0.55 + 0.03 * k, pan=0.1)

    # --- escena 05: la hipótesis israelí parpadea también en el sonido
    for k in range(9):
        at = 34.9 + 0.13 * k
        add(buf, click(0.25), at, 0.35, pan=0.4)

    # --- cierre: silencio antes de la frase final, luego sólo el colchón
    sil_a, sil_b = DUR_JSON["l9"]["t0"] - 0.85, DUR_JSON["l9"]["t0"]
    i0, i1 = int(sil_a * SR), int(sil_b * SR)
    fade_n = int(0.25 * SR)
    ramp = np.linspace(1, 0, fade_n)[:, None]
    buf[i0:i0 + fade_n] *= ramp
    buf[i1 - fade_n:i1] *= np.linspace(0, 1, fade_n)[:, None]

    # --- narración
    import wave
    with wave.open(os.path.join(HERE, "narracion-completa.wav")) as w:
        vsr = w.getframerate()
        raw = w.readframes(w.getnframes())
        sw, ch = w.getsampwidth(), w.getnchannels()
        assert sw == 2
        voice = np.frombuffer(raw, np.int16).astype(np.float64) / 32768.0
        if vsr != SR:                      # 24 kHz -> 48 kHz (interpolación lineal)
            x_old = np.arange(len(voice)) / vsr
            x_new = np.arange(int(len(voice) * SR / vsr)) / SR
            voice = np.interp(x_new, x_old, voice)
        if ch == 1:
            voice = np.stack([voice, voice], 1)
        else:
            voice = voice.reshape(-1, 2)
    # compresión suave de la voz (pico/alto ratio) antes de mezclar
    v = voice.copy()
    v = np.tanh(v * 1.8) / 1.8 * 1.55
    peak = np.abs(v).max() + 1e-9
    v *= 0.52 / peak
    n = min(len(v), N)
    buf[:n] += v[:n] * 1.0

    # --- normalización a -20 dBFS RMS aprox (ffmpeg hará loudnorm a -14 LUFS)
    rms = np.sqrt((buf ** 2).mean())
    buf *= (10 ** (-20 / 20)) / (rms + 1e-9)
    buf = np.tanh(buf * 1.05) * 0.95

    import wave
    pcm = (np.clip(buf, -1, 1) * 32767).astype(np.int16)
    with wave.open(os.path.join(HERE, "mix.wav"), "wb") as o:
        o.setnchannels(2)
        o.setsampwidth(2)
        o.setframerate(SR)
        o.writeframes(pcm.tobytes())
    print(f"OK mix.wav  {len(pcm)/SR:.1f}s  rms tras normalizar: {np.sqrt((buf**2).mean()):.4f}")


if __name__ == "__main__":
    main()
