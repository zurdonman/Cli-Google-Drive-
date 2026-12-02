#!/usr/bin/env python3
"""Subtítulos .srt desde los tiempos de voz y las frases del guion (troceadas por comas)."""
import json
import os
import re

import scenes

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")


def chunks(txt, maxc=88):
    txt = re.sub(r"\s+", " ", txt).strip()
    parts = re.split(r"(?<=[\.\?\!\:])\s+", txt)
    out = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        while len(p) > maxc:
            cut = p.rfind(",", 0, maxc)
            if cut < 40:
                cut = p.rfind(" ", 0, maxc)
            out.append(p[:cut + 1].strip())
            p = p[cut + 1:].strip()
        if p:
            if out and len(out[-1]) < 30 and len(out[-1]) + len(p) <= maxc:
                out[-1] += " " + p
            else:
                out.append(p)
    return out


def ts(t):
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", ",")


def main():
    cues = []
    for sc in scenes.SCENES:
        parts = chunks(sc["text"])
        if not parts:
            continue
        total = sc["vdur"]
        weights = [max(8, len(p)) for p in parts]
        tot = sum(weights)
        t = sc["vstart"]
        for p, w in zip(parts, weights):
            d = total * w / tot
            cues.append((t, t + d, p))
            t += d
    path = os.path.join(OUT, "ceuta-v5.srt")
    with open(path, "w", encoding="utf-8") as f:
        for i, (a, b, txt) in enumerate(cues, 1):
            f.write(f"{i}\n{ts(a)} --> {ts(b)}\n{txt}\n\n")
    print("srt:", path, len(cues), "entradas")


if __name__ == "__main__":
    main()
