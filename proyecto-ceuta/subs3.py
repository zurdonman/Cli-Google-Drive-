#!/usr/bin/env python3
"""Genera v3/ceuta-v3.srt a partir de la narración y los tiempos de capítulo."""
import os, re
import render3 as R

HERE = os.path.dirname(os.path.abspath(__file__))
LEAD = 3.4


def wrap2(s, w=54):
    if len(s) <= w:
        return s
    ws = s.split()
    best, line = None, ""
    for k in range(1, len(ws)):
        cand = " ".join(ws[:k])
        if len(cand) <= w:
            best = k
        else:
            break
    if not best:
        return s
    return " ".join(ws[:best]) + "\n" + " ".join(ws[best:])


def chunks(txt, maxc=88, minc=26):
    """Corta en frases y cláusulas; une trozos cortos para no dejar líneas huérfanas."""
    txt = re.sub(r"\s+", " ", txt).strip()
    parts = re.split(r"(?<=[\.\?\!])\s+(?=[A-ZÁÉÍÓÚÑ¿¡])", txt)
    out = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        if out and len(out[-1]) + 1 + len(p) <= maxc:
            out[-1] = out[-1] + " " + p
            continue
        if len(p) <= maxc:
            out.append(p)
            continue
        # frase larga: se parte por comas
        cur = ""
        for cl in re.split(r"(?<=,)\s+", p):
            if cur and len(cur) + 1 + len(cl) > maxc:
                out.append(cur)
                cur = cl
            else:
                cur = (cur + " " + cl).strip()
        if cur:
            out.append(cur)
    # fusiones de cola
    merged = []
    for c in out:
        if merged and (len(c) < minc or len(merged[-1]) < minc) and len(merged[-1]) + 1 + len(c) <= maxc:
            merged[-1] = merged[-1] + " " + c
        else:
            merged.append(c)
    return merged


def ts(t):
    h = int(t // 3600); m = int((t % 3600) // 60); s = t % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", ",")


rows, idx = [], 1
for (n, code, title, sub, t0, t1, vokey) in R.CH_INFO:
    p = os.path.join(HERE, "v3", "vo", f"{vokey}.txt")
    if not os.path.exists(p):
        continue
    txt = open(p, encoding="utf-8").read()
    cs = chunks(txt)
    total = sum(len(c) for c in cs) or 1
    dur = R.VO_DUR[vokey]
    t = t0 + LEAD
    for c in cs:
        d = max(1.0, dur * len(c) / total)
        rows.append((idx, t, min(t + d, t0 + dur + LEAD + 2.0), c))
        t += d
        idx += 1

out = os.path.join(HERE, "v3", "ceuta-v3.srt")
with open(out, "w", encoding="utf-8") as f:
    for i, a, b, txt in rows:
        f.write(f"{i}\n{ts(a)} --> {ts(b)}\n{wrap2(txt)}\n\n")
print(out, len(rows), "subtítulos")
