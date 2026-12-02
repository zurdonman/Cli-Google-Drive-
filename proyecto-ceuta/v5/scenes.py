#!/usr/bin/env python3
"""
CEUTA v5 — los planos. Todo vectorial, sobre una retícula de 12 columnas.

Reglas que no se rompen:
  · una sola familia tipográfica (Archivo), un solo color señal (rojo)
  · todo entra por barrido o por corte, nunca por fundido
  · ninguna persona dibujada: masas, puntos, papeles, puertas y mar
  · lo no probado lleva tampón; lo probado lleva fuente a pie de plano
"""
import json
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import film as A
from film import (W, H, MARGIN, COLS, GUTTER, COLW, colx, colw, F, tw, text, clip_text,
                  wipe_rect, knife, snap, seg, ease_out, ease_in_out, lerp,
                  PAGE, PAPER, INK, INK2, GREY, GREY2, SIGNAL, SIGNAL_D, WHITE,
                  head_foot, source_line, stamp, bars, dotfield, number_count, N_visible)

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = json.load(open(os.path.join(HERE, "script.json"), encoding="utf-8"))

# tiempos: cada línea empieza donde acaba la anterior más un respiro
LEAD = 0.9        # aire antes de que empiece a hablar
TAIL = 1.15       # aire después
INTRO = 5.2       # tarjeta de título
OUTRO = 7.2       # cierre

ACT_NAMES = {"A": "LA ESCALA", "B": "EL DETONANTE", "C": "LAS CIFRAS",
             "D": "LA TEORÍA", "E": "LA POLÍTICA", "F": "CIERRE"}


def build_timeline(durs):
    t = INTRO
    out = []
    for i, ln in enumerate(SCRIPT["lines"]):
        d = durs.get(ln["id"])
        if d is None:
            words = len(ln["text"].split())
            d = max(3.0, words * 0.36 + 0.4)
        out.append(dict(ln, idx=i, t0=t, t1=t + LEAD + d + TAIL, vdur=d, vstart=t + LEAD))
        t += LEAD + d + TAIL
    return out, t + OUTRO


SCENES, DUR = build_timeline(json.load(open(os.path.join(HERE, "vo_dur.json"))))


# ─────────────────────────────────────────── piezas comunes
def bg(d, paper=False):
    d.rectangle([0, 0, W, H], fill=(PAPER if paper else PAGE))


def grid_lines(d, k=1.0, col=(214, 214, 209)):
    """La retícula se ve mientras se construye: es parte del idioma."""
    if k <= 0:
        return
    for i in range(COLS + 1):
        x = MARGIN + i * (COLW + GUTTER) - (GUTTER / 2 if 0 < i < COLS else 0)
        y1 = 96 + (H - 200) * min(1.0, k)
        d.line([x, 96, x, y1], fill=col, width=1)


def big_count(d, x, y, value, k, size=340, fmt="{:,.0f}", suffix="", col=INK):
    k = max(0.0, min(1.0, k))
    if k <= 0.001:
        return
    v = value * k
    if value >= 1 and k > 0.03:
        v = max(v, 1.0)
    if isinstance(value, int):
        s = fmt.format(int(round(v)))
    else:
        s = fmt.format(v)
    s = s.replace(",", ".")
    # numeral ópticamente alineado a la izquierda
    f = F(size, "black")
    bb = d.textbbox((0, 0), s.split(".")[0] or s, font=f)
    text(d, x - bb[0], y, s + suffix, f, col, -size * 0.028)


def eyebrow(d, x, y, s, k=1.0, col=SIGNAL):
    if k <= 0.01:
        return
    text(d, x, y, s.upper(), F(17, "bold"), col, 3.2)


def headline(d, x, y, s, k, size=84, weight="bold", col=INK, track=-1.6):
    if k <= 0.001:
        return
    clip_text(d, x, y, s, F(size, weight), k, col, track)


def rule(d, x, y, w, k=1.0, col=INK, th=2):
    if k <= 0.001:
        return
    d.rectangle([x, y, x + w * min(1, k), y + th - 1], fill=col)


def note(d, x, y, s, size=17, col=INK2, w=None, k=1.0):
    if k <= 0.01:
        return
    lines = wrap(d, s, F(size), w or (W - 2 * MARGIN))
    for i, ln in enumerate(lines):
        text(d, x, y + i * (size * 1.42), ln, F(size), col, 0.15)


def wrap(d, s, f, w):
    words, lines, cur = s.split(), [], ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if d.textlength(t, font=f) <= w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


# ─────────────────────────────────────────── intro / outro
def scene_intro(t, k):
    img = Image.new("RGB", (W, H), PAGE)
    d = ImageDraw.Draw(img)
    # el filete rojo cruza y de la retícula crecen las columnas
    wipe_rect(d, 0, 470, W, 474, snap(t, 0.15, 0.55), SIGNAL)
    grid_lines(d, seg(t, 0.6, 1.5))
    headline(d, MARGIN, 300, "EL DÍA QUE", snap(t, 0.7, 0.45), 132, "black")
    headline(d, MARGIN, 408, "LA VALLA NO ESTABA", snap(t, 0.95, 0.45), 132, "black")
    text(d, MARGIN, 570, "Ceuta · 30 y 31 de julio de 2026", F(34, "medium"), INK2, 0.2)
    rule(d, MARGIN, 630, colw(8), snap(t, 1.5, 0.5), INK, 2)
    note(d, MARGIN, 668, "Un documental sobre lo que se puede probar y lo que no. "
                         "Sin imágenes de archivo: todo lo que se ve está dibujado.", 20, INK2, colw(8))
    text(d, MARGIN, H - 120, "11 DATOS · 11 FUENTES", F(16, "bold"), SIGNAL, 1.4)
    text(d, W - MARGIN, H - 120, f"{int(DUR // 60)}:{int(DUR % 60):02d}", F(16, "medium"), GREY, 1.0, anchor="rs")
    return img


def scene_outro(t, k):
    """Cierre sin voz: el resultado y la pregunta, rotulados."""
    img = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(img)
    grid_lines(d, 0.5 * min(1, k * 2), (38, 38, 40))
    eyebrow(d, MARGIN, 150, "29N · 30N", snap(t, 0.15))
    # el resultado, en cifras
    for i, (v, lab) in enumerate([("79,5 %", "participación"), ("184", "escaños PP + Vox"),
                                  ("30 NOV", "dimisión y renuncia al acta")]):
        kk = snap(t, 0.3 + i * 0.16)
        x = MARGIN + i * colw(4)
        clip_text(d, x, 340, v, F(72, "black"), kk, WHITE, -1.4)
        text(d, x, 380, lab, F(20), (170, 170, 166), 0.2)
    d.line([MARGIN, 470, W - MARGIN, 470], fill=(70, 70, 72), width=2)
    clip_text(d, MARGIN, 620, "¿EN QUÉ", F(120, "black"), snap(t, 0.9), WHITE, -3)
    clip_text(d, MARGIN, 740, "ME EQUIVOCO?", F(120, "black"), snap(t, 1.05), SIGNAL, -3)
    note(d, MARGIN, 830, "Correcciones con fuente, en comentarios. Las que se sostienen van al siguiente corte.",
         22, (200, 200, 196), colw(9), snap(t, 1.3))
    text(d, MARGIN, H - 120, "ARCHIVO (OFL) · GUIÓN: FACTS.MD · 11 DATOS, 11 FUENTES · TODO DIBUJADO EN CÓDIGO",
         F(13, "medium"), (130, 130, 126), 1.6)
    return img


# ─────────────────────────────────────────── planos
def s_a1(t, k, ln):
    """80.000 puntos: cada punto, mil personas."""
    img = Image.new("RGB", (W, H), PAGE)
    d = ImageDraw.Draw(img)
    eyebrow(d, MARGIN, 150, ln["kicker"], snap(k, 0.02))
    rule(d, MARGIN, 170, colw(12), snap(k, 0.06), INK, 2)
    # campo de puntos: 80 puntos, 10 columnas x 8 filas
    dotfield(d, MARGIN, 260, colw(7), 520, 80, snap(k, 0.18, 0.55), cols=10, dot=30, gap=76, col=INK, sig=SIGNAL, sig_n=34)
    text(d, MARGIN, 812, "1 PUNTO = 1.000 PERSONAS", F(15, "bold"), INK2, 2.6)
    text(d, MARGIN, 840, "en rojo: los 34 cuerpos recuperados", F(15, "regular"), SIGNAL, 0.2)
    # número que cuenta
    big_count(d, colx(8), 480, 80000, snap(k, 0.10, 0.40), 168, "{:,d}")
    text(d, colx(8), 520, "personas en 48 horas", F(24, "medium"), INK2, 0.2)
    rule(d, colx(8), 552, colw(4), snap(k, 0.55), GREY2, 1)
    text(d, colx(8), 600, "83.595", F(60, "bold"), INK, -0.6)
    text(d, colx(8), 636, "habitantes tenía Ceuta", F(20), INK2, 0.2)
    text(d, colx(8), 700, "≈ el 96 % de la ciudad", F(24, "bold"), SIGNAL, 0.2)
    source_line(d, ln["src"])
    head_foot(d, t, DUR, ACT_NAMES["A"], ln["idx"] + 1, len(SCENES))
    return img


def s_a2(t, k, ln):
    """Mapa esquemático: 19 km², 8 km de valla."""
    img = Image.new("RGB", (W, H), PAGE)
    d = ImageDraw.Draw(img)
    eyebrow(d, MARGIN, 150, ln["kicker"], snap(k, 0.02))
    rule(d, MARGIN, 170, colw(12), snap(k, 0.06), INK, 2)
    map_w = colw(7)
    mh = A_map(d, MARGIN, 230, map_w, snap(k, 0.12, 0.7))
    text(d, MARGIN, 230 + mh + 34, "MAPA ESQUEMÁTICO: NO ES UN PLANO REAL", F(13, "bold"), GREY, 2.4)
    # dos cifras
    y = 300
    for i, (v, u, lab) in enumerate([("19", "km²", "de término municipal"),
                                     ("8", "km", "de frontera terrestre")]):
        kk = snap(k, 0.35 + i * 0.16)
        text(d, colx(8), y + i * 210, v, F(150, "black"), INK, -3)
        text(d, colx(8) + 150, y + i * 210 - 100, u, F(40, "bold"), SIGNAL, 0)
        text(d, colx(8), y + i * 210 + 34, lab, F(22), INK2, 0.2)
    text(d, colx(8), 760, "Todo lo demás es agua.", F(30, "medium"), INK, 0.2)
    source_line(d, ln["src"])
    head_foot(d, t, DUR, ACT_NAMES["A"], ln["idx"] + 1, len(SCENES))
    return img


def A_map(d, x, y, w, k):
    h = w * 0.60
    S = lambda u, v: (x + u * w, y + v * h)
    land = [(0.02, 0.40), (0.07, 0.22), (0.20, 0.13), (0.33, 0.11), (0.44, 0.17),
            (0.50, 0.27), (0.57, 0.29), (0.64, 0.24), (0.74, 0.18), (0.88, 0.14),
            (0.98, 0.22), (0.97, 0.40), (0.90, 0.47), (0.80, 0.48), (0.74, 0.42),
            (0.66, 0.36), (0.58, 0.35), (0.54, 0.40), (0.47, 0.38), (0.43, 0.32),
            (0.38, 0.36), (0.31, 0.44), (0.22, 0.47), (0.12, 0.46)]
    kk = max(0.0, min(1.0, k))
    d.polygon([S(u, v) for u, v in land], fill=INK)
    afr = [(0.02, 0.60), (0.16, 0.535), (0.30, 0.525), (0.42, 0.565), (0.52, 0.545),
           (0.64, 0.585), (0.80, 0.565), (0.92, 0.61), (0.98, 0.70), (0.98, 0.99), (0.02, 0.99)]
    d.polygon([S(u, v) for u, v in afr], fill=INK)
    if kk > 0.5:
        cx, cy = S(0.665, 0.505)
        r = 7 + 4 * ease_out(min(1, (kk - 0.5) * 4))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=SIGNAL)
        text(d, cx + 18, cy + 6, "CEUTA", F(18, "black"), SIGNAL, 2.0)
        text(d, S(0.22, 0.22)[0], S(0.22, 0.22)[1], "ESPAÑA", F(16, "bold"), PAGE, 2.6)
        text(d, S(0.24, 0.90)[0], S(0.24, 0.90)[1], "MARRUECOS", F(16, "bold"), PAGE, 2.6)
        text(d, S(0.46, 0.535)[0], S(0.46, 0.535)[1], "ESTRECHO", F(12, "medium"), SIGNAL, 2.2)
        # la valla: 8 km de línea que no es costa
        p0, p1 = S(0.625, 0.47), S(0.712, 0.478)
        d.line([p0, p1], fill=PAGE, width=3)
    return h


def s_a3(t, k, ln):
    """Artículo 6: la regla que nadie cita."""
    img = Image.new("RGB", (W, H), PAGE)
    d = ImageDraw.Draw(img)
    eyebrow(d, MARGIN, 150, ln["kicker"], snap(k, 0.02))
    rule(d, MARGIN, 170, colw(12), snap(k, 0.06), INK, 2)
    text(d, MARGIN, 470, "ART.", F(250, "black"), INK, -6)
    text(d, MARGIN + 470, 470, "6", F(250, "black"), SIGNAL, -6)
    note(d, MARGIN, 520, "Tratado de Washington: el artículo 5 solo se activa si el ataque "
                         "cae dentro del territorio cubierto por el artículo 6.", 24, INK, colw(6))
    # dos territorios, uno cubierto y otro no
    y = 640
    for i, (lab, val, col, idx) in enumerate([("TERRITORIO OTAN", "cubierto", INK, 0),
                                              ("CEUTA Y MELILLA", "fuera", SIGNAL, 1)]):
        kk = snap(k, 0.3 + i * 0.22)
        x = colx(7)
        wipe_rect(d, x, y + i * 96, x + colw(5) - 8, y + i * 96 + 74, kk, col)
        if kk > 0.90:
            text(d, x + 18, y + i * 96 + 48, lab, F(20, "bold"), WHITE, 2.2)
            text(d, x + colw(5) - 30, y + i * 96 + 48, val, F(20, "medium"), WHITE, 0.2, anchor="rs")
        else:
            text(d, x + 18, y + i * 96 + 48, lab, F(20, "bold"), col, 2.2)
    knife(d, colx(7) - 10, y + 96 + 8, colx(12) + 4, y + 96 + 100, snap(k, 0.55, 0.4), SIGNAL, 4)
    text(d, colx(7), y + 230, "Si alguien ataca la ciudad, la OTAN no tiene por qué responder.", F(22, "medium"), INK, 0.2)
    source_line(d, ln["src"])
    head_foot(d, t, DUR, ACT_NAMES["A"], ln["idx"] + 1, len(SCENES))
    return img


def s_b1(t, k, ln):
    """La sentencia: una valla sí, nadando no."""
    img = Image.new("RGB", (W, H), PAGE)
    d = ImageDraw.Draw(img)
    eyebrow(d, MARGIN, 150, ln["kicker"], snap(k, 0.02))
    rule(d, MARGIN, 170, colw(12), snap(k, 0.06), INK, 2)
    # el papel de la sentencia
    px, py, pw = MARGIN, 240, colw(5)
    rise = 40 * (1 - snap(k, 0.10, 0.5))
    d.rectangle([px, py + rise, px + pw, py + rise + 560], fill=PAPER, outline=INK, width=2)
    text(d, px + 26, py + rise + 54, "STS", F(15, "bold"), GREY, 2.6)
    text(d, px + 26, py + rise + 100, "814/2026", F(56, "bold"), INK, -1.2)
    text(d, px + 26, py + rise + 148, "Sala Cuarta · 8 de julio de 2026", F(15), INK2, 0.2)
    rule(d, px + 26, py + rise + 176, pw - 52, snap(k, 0.35), GREY2, 1)
    note(d, px + 26, py + rise + 210,
         "La devolución en caliente exige que la persona haya superado un elemento "
         "de contención fronterizo.", 19, INK, pw - 60)
    # regla aplicada: dos casos
    x = colx(6)
    text(d, x, 300, "¿HABÍA VALLA?", F(17, "bold"), GREY, 2.6)
    casos = [("SALTÓ LA VALLA", "devolución válida", INK, 0),
             ("LLEGÓ NADANDO", "no cabe devolución", SIGNAL, 1)]
    for i, (lab, sub, col, idx) in enumerate(casos):
        kk = snap(k, 0.45 + i * 0.18)
        yy = 340 + i * 170
        wipe_rect(d, x, yy, x + colw(6), yy + 4, kk, col)
        text(d, x, yy + 46, lab, F(44, "bold"), col, -0.8)
        text(d, x, yy + 76, sub, F(20), INK2, 0.2)
    # el corte: la valla que ya no protege
    knife(d, MARGIN, 860, W - MARGIN, 860, snap(k, 0.72, 0.45), INK, 3)
    text(d, MARGIN, 900, "Lo que el Supremo prohibió, el 30 de julio ocurrió a nado.", F(22, "medium"), INK, 0.2)
    source_line(d, ln["src"])
    head_foot(d, t, DUR, ACT_NAMES["B"], ln["idx"] + 1, len(SCENES))
    return img


def s_b2(t, k, ln):
    """22 días entre el aviso y la marea: la línea de tiempo, sin choques."""
    img = Image.new("RGB", (W, H), PAGE)
    d = ImageDraw.Draw(img)
    eyebrow(d, MARGIN, 150, ln["kicker"], snap(k, 0.02))
    rule(d, MARGIN, 170, colw(12), snap(k, 0.06), INK, 2)
    y = 330
    x0, x1 = MARGIN, W - MARGIN
    d.rectangle([x0, y, x1, y + 5], fill=GREY2)
    d.rectangle([x0, y, x0 + (x1 - x0) * snap(k, 0.05, 1.1), y + 5], fill=INK)
    marks = [(0.0, "8 JUL", "SENTENCIA", -1, "ls"), (0.055, "9 JUL", "AVISO POR ESCRITO", 1, "ls"),
             (1.0, "30 JUL", "LA MAREA", -1, "rs")]
    for i, (u, date, lab, side, an) in enumerate(marks):
        xx = x0 + (x1 - x0) * u
        d.ellipse([xx - 10, y - 8, xx + 10, y + 13], fill=SIGNAL if i == 2 else INK)
        ty = y - 34 if side < 0 else y + 62
        text(d, xx, ty, date, F(30, "black"), SIGNAL if i == 2 else INK, 0.6, anchor=an)
        text(d, xx, ty + (28 if side > 0 else -26), lab, F(14, "bold"), INK2, 1.8, anchor=an)
    # la cifra, debajo y a la derecha: no pisa la línea
    big_count(d, colx(6), 470, 22, snap(k, 0.12, 0.28), 210, "{:d}")
    text(d, colx(6), 520, "días entre el aviso y la marea", F(24, "medium"), INK2, 0.2)
    rule(d, colx(6), 560, colw(5), snap(k, 0.6), GREY2, 1)
    note(d, colx(6), 596, "La Guardia Civil advirtió por escrito de que la sentencia podía "
                          "generar un efecto llamada. El aviso está desclasificado.", 19, INK, colw(5))
    note(d, MARGIN, 620, "Y veintidós días después, al otro lado de la valla\nno había nadie conteniendo.",
         26, INK, colw(5))
    source_line(d, ln["src"])
    head_foot(d, t, DUR, ACT_NAMES["B"], ln["idx"] + 1, len(SCENES))
    return img


def s_b3(t, k, ln):
    """El bulo: un sobre que también empujó."""
    img = Image.new("RGB", (W, H), PAGE)
    d = ImageDraw.Draw(img)
    eyebrow(d, MARGIN, 150, ln["kicker"], snap(k, 0.02))
    rule(d, MARGIN, 170, colw(12), snap(k, 0.06), INK, 2)
    # sobre dibujado: se abre y deja salir la frase falsa
    x, y, w, h = MARGIN, 300, colw(6), 380
    op = snap(k, 0.12, 0.5)
    d.rectangle([x, y, x + w, y + h * op], fill=PAPER, outline=INK, width=3)
    if op > 0.99:
        d.line([x, y, x + w / 2, y + h * 0.52], fill=INK, width=3)
        d.line([x + w, y, x + w / 2, y + h * 0.52], fill=INK, width=3)
        d.line([x, y + h, x + w / 2, y + h * 0.52], fill=GREY2, width=2)
        d.line([x + w, y + h, x + w / 2, y + h * 0.52], fill=GREY2, width=2)
    # dentro del sobre: un recorte de la sentencia, no el fallo entero
    for i in range(9):
        ww = (w - 90) * (0.55 + 0.42 * ((i * 7) % 5) / 5) * snap(k, 0.2 + i * 0.03, 0.3)
        d.rectangle([x + 46, y + 70 + i * 26, x + 46 + max(4, ww), y + 78 + i * 26], fill=GREY2)
    d.rectangle([x + 46, y + 70, x + 46 + 120 * snap(k, 0.25), y + 104], fill=SIGNAL)
    text(d, x + 54, y + 98, "814/2026", F(20, "black"), WHITE, 0.4)
    text(d, x + 24, y + h + 40, "Un pantallazo de la sentencia, sin la sentencia.", F(19), INK2, 0.2)
    # la frase que circuló
    kk = snap(k, 0.14, 0.5)
    if kk > 0:
        wipe_rect(d, colx(7), 340, colx(12), 344, kk, SIGNAL)
        clip_text(d, colx(7), 400, "«ESPAÑA", F(58, "black"), kk, INK, -1.2)
        clip_text(d, colx(7), 462, "ABRE LA", F(58, "black"), snap(k, 0.34), INK, -1.2)
        clip_text(d, colx(7), 524, "FRONTERA»", F(58, "black"), snap(k, 0.46), SIGNAL, -1.2)
        rule(d, colx(7), 560, colw(5), snap(k, 0.56), GREY2, 1)
        note(d, colx(7), 592, "Falso: la sentencia no abre nada. Prohíbe devolver a quien llega nadando.", 20, INK, colw(5), snap(k, 0.6))
    stamp(d, "FALSO", colx(6) + 40, 780, snap(k, 0.72, 0.35))
    source_line(d, ln["src"])
    head_foot(d, t, DUR, ACT_NAMES["B"], ln["idx"] + 1, len(SCENES))
    return img


def s_c1(t, k, ln):
    """Las cifras que no cuadran: 37.500 vueltos, 34 cuerpos, 88 muertes."""
    img = Image.new("RGB", (W, H), PAGE)
    d = ImageDraw.Draw(img)
    eyebrow(d, MARGIN, 150, ln["kicker"], snap(k, 0.02))
    rule(d, MARGIN, 170, colw(12), snap(k, 0.06), INK, 2)
    # barra de retornos
    bw = colw(11)
    kk = snap(k, 0.15, 0.9)
    d.rectangle([MARGIN, 250, MARGIN + bw * kk, 300], fill=INK)
    text(d, MARGIN + 16, 288, "37.500", F(46, "black"), PAGE, -1)
    text(d, MARGIN + 20, 340, "volvieron a Marruecos a las 15:30 del viernes", F(20), INK2, 0.2)
    # dos cifras de muerte, sin dramatizar: negro y rojo
    for i, (v, lab, col, sub) in enumerate([("34", "cuerpos recuperados", INK, "fuentes policiales, 31 jul"),
                                            ("88", "muertes atribuidas", SIGNAL, "recuentos posteriores")]):
        kk2 = snap(k, 0.4 + i * 0.2, 0.7)
        x = colx(0) + i * colw(6)
        big_count(d, x, 520, int(v), snap(k, 0.18 + i * 0.14, 0.40), 240, "{:d}", "", col)
        text(d, x, 560, lab, F(26, "bold"), col, 0.2)
        text(d, x, 592, sub, F(16), INK2, 0.2)
    knife(d, MARGIN, 660, W - MARGIN, 660, snap(k, 0.7, 0.4), GREY2, 2)
    note(d, MARGIN, 700, "El film no elige recuento: los dos están en pantalla, y la diferencia "
                         "también es un dato.", 21, INK, colw(9))
    source_line(d, ln["src"])
    head_foot(d, t, DUR, ACT_NAMES["C"], ln["idx"] + 1, len(SCENES))
    return img


def s_c2(t, k, ln):
    """Dos informes, dos verdades compatibles."""
    img = Image.new("RGB", (W, H), PAGE)
    d = ImageDraw.Draw(img)
    eyebrow(d, MARGIN, 150, ln["kicker"], snap(k, 0.02))
    rule(d, MARGIN, 170, colw(12), snap(k, 0.06), INK, 2)
    for i, (org, date, num, txt) in enumerate([
            ("CNI", "11 NOV", "0", "indicios de dirección marroquí"),
            ("POLICÍA NACIONAL", "13 NOV", "18", "funcionarios de Rabat identificados")]):
        kk = snap(k, 0.15 + i * 0.2)
        x = colx(0) + i * colw(6)
        wipe_rect(d, x, 230, x + colw(5), 234, kk, INK)
        text(d, x, 268, org, F(22, "bold"), INK, 2.4)
        text(d, x, 296, date, F(15, "bold"), GREY, 2.4)
        big_count(d, x, 470, int(num), snap(k, 0.12 + i * 0.12, 0.38), 160, "{:d}",
                  "", SIGNAL if i else INK)
        note(d, x, 510, txt, 22, INK, colw(5))
        if i == 0 and kk > 0.85:
            text(d, x, 440, "cero", F(20, "medium"), GREY, 2.2)
    knife(d, W / 2, 210, W / 2, 700, snap(k, 0.6, 0.5), GREY2, 2)
    note(d, MARGIN, 760, "No se contradicen: «no hay mano» y «había dieciocho personas allí» "
                         "pueden ser ciertas a la vez.", 21, INK, colw(10))
    source_line(d, ln["src"])
    head_foot(d, t, DUR, ACT_NAMES["C"], ln["idx"] + 1, len(SCENES))
    return img


def s_d1(t, k, ln):
    """La hipótesis entera, en cadena, y el tampón."""
    img = Image.new("RGB", (W, H), PAGE)
    d = ImageDraw.Draw(img)
    eyebrow(d, MARGIN, 150, ln["kicker"], snap(k, 0.02))
    rule(d, MARGIN, 170, colw(12), snap(k, 0.06), INK, 2)
    pasos = ["MARRUECOS ABRE", "PARA CASTIGAR A ESPAÑA", "POR PALESTINA", "EL PREMIO: PP-VOX"]
    for i, p in enumerate(pasos):
        kk = snap(k, 0.02 + i * 0.05, 0.35)
        y = 240 + i * 118
        text(d, MARGIN, y + 34, f"0{i+1}", F(24, "black"), GREY, 2)
        clip_text(d, MARGIN + 76, y + 40, p, F(38, "bold"), kk, INK, -0.4)
        if i < 3:
            d.line([MARGIN + 80, y + 56, MARGIN + 80, y + 118], fill=GREY2, width=2)
    # el matiz: quién dice esto
    note(d, colx(8), 250, "Se cuenta entera para poder pesarla. No porque esté probada.", 20, INK, colw(4))
    rule(d, colx(8), 340, colw(4), snap(k, 0.5), GREY2, 1)
    text(d, colx(8), 390, "QUIÉN LA SOSTIENE", F(15, "bold"), GREY, 2.4)
    note(d, colx(8), 418, "Círculos de inteligencia chinos, un presidente latinoamericano, "
                          "cuentas anónimas. Ninguna investigación oficial.", 18, INK2, colw(4))
    stamp(d, "NO PROBADO", colx(7) - 20, 660, snap(k, 0.7, 0.35))
    source_line(d, ln["src"])
    head_foot(d, t, DUR, ACT_NAMES["D"], ln["idx"] + 1, len(SCENES))
    return img


def s_d2(t, k, ln):
    """Los indicios que sí están documentados."""
    img = Image.new("RGB", (W, H), PAGE)
    d = ImageDraw.Draw(img)
    eyebrow(d, MARGIN, 150, ln["kicker"], snap(k, 0.02))
    rule(d, MARGIN, 170, colw(12), snap(k, 0.06), INK, 2)
    k430 = snap(k, 0.03, 0.20)
    big_count(d, MARGIN, 400, 430, k430, 240, "{:d}", " M€", INK)
    if k430 > 0.85:
        text(d, MARGIN, 442, "sistema antiaéreo israelí Barak MX vendido a Marruecos", F(21), INK2, 0.2)
    filas = [("2", "satélites Ofek 13 encargados a Israel Aerospace"),
             ("16-17 SEP", "Israel y Marruecos abren embajadas en Nueva York"),
             ("48 H", "después de la entrada masiva")]
    for i, (v, lab) in enumerate(filas):
        kk = snap(k, 0.26 + i * 0.12)
        y = 520 + i * 88
        text(d, MARGIN, y, v, F(40, "black"), SIGNAL if i == 2 else INK, -0.6)
        text(d, MARGIN + 268, y, lab, F(23, "medium"), INK, 0.2)
        d.line([MARGIN, y + 24, W - MARGIN, y + 24], fill=GREY2, width=1)
    note(d, MARGIN, 830, "Todo esto es verificable. La conclusión que se le cuelga, no.", 20, INK, colw(9))
    source_line(d, ln["src"])
    head_foot(d, t, DUR, ACT_NAMES["D"], ln["idx"] + 1, len(SCENES))
    return img


def s_d3(t, k, ln):
    """La raya: seis hipótesis con nota."""
    img = Image.new("RGB", (W, H), PAGE)
    d = ImageDraw.Draw(img)
    eyebrow(d, MARGIN, 150, ln["kicker"], snap(k, 0.02))
    rule(d, MARGIN, 170, colw(12), snap(k, 0.06), INK, 2)
    hyps = [("H1", "coerción por omisión", "B+"), ("H2", "pulso por el Sáhara", "B"),
            ("H3", "el eje israelí", "C"), ("H4", "bulo y negligencia", "A/C"),
            ("H5", "mano rusa", "C/D"), ("H6", "Estado desbordado", "B")]
    for i, (c, name, g) in enumerate(hyps):
        kk = snap(k, 0.1 + i * 0.11, 0.45)
        col = colx(0) + (i % 3) * colw(4)
        row = i // 3
        y = 250 + row * 230
        if kk <= 0:
            continue
        d.rectangle([col, y, col + colw(3) + 40, y + 180], fill=PAPER, outline=GREY2, width=1)
        text(d, col + 20, y + 40, c, F(20, "black"), GREY, 2)
        text(d, col + 20, y + 90, name.upper(), F(22, "bold"), INK, -0.2)
        text(d, col + colw(3) + 20, y + 132, g, F(56, "black"), SIGNAL if g.startswith("C") else INK, -1, anchor="rs")
    note(d, MARGIN, 760, "A: documentado · B: plausible · C: débil · D: descartado. "
                         "La hipótesis que más se parece a la verdad no tiene villano.", 20, INK, colw(11))
    source_line(d, ln["src"])
    head_foot(d, t, DUR, ACT_NAMES["D"], ln["idx"] + 1, len(SCENES))
    return img


def s_e1(t, k, ln):
    """Noviembre: el CNI declara, el 29N se vota, Sánchez dimite."""
    img = Image.new("RGB", (W, H), PAGE)
    d = ImageDraw.Draw(img)
    eyebrow(d, MARGIN, 150, ln["kicker"], snap(k, 0.02))
    rule(d, MARGIN, 170, colw(12), snap(k, 0.06), INK, 2)
    x0, y0 = MARGIN, 280
    span = W - 2 * MARGIN
    cell = span / 30.0
    for i in range(30):
        kk = snap(k, 0.04 + i * 0.011, 0.22)
        xx = x0 + i * cell
        d.rectangle([xx + 2, y0, xx + cell - 3, y0 + 96 * kk], fill=(222, 222, 217))
    d.line([x0, y0 + 104, x0 + span, y0 + 104], fill=INK, width=1)
    for i, dday in enumerate([0, 10, 18, 28, 29]):
        xx = x0 + dday * cell + cell / 2
        text(d, xx, y0 + 132, f"{dday+1}", F(13, "medium"), GREY, 0.6, anchor="ms")
    marc = [(10, "11 NOV", "el CNI: sin mano marroquí", INK, "ms"),
            (28, "29 NOV", "elecciones generales", SIGNAL, "rs"),
            (29, "30 NOV", "Sánchez dimite", SIGNAL, "rs")]
    for i, (day, tag, lab, col, an) in enumerate(marc):
        kk = snap(k, 0.35 + i * 0.18)
        xx = x0 + day * cell + cell / 2
        if day >= 28:
            xx = x0 + span - (0 if day == 29 else 230)
        d.rectangle([x0 + day * cell + 2, y0, x0 + day * cell + cell - 3, y0 + 96 * kk], fill=col)
        if day >= 28:
            d.rectangle([xx - 60, y0 + 100, xx + 60, y0 + 103], fill=col)
        text(d, xx, y0 + 190, tag, F(22, "black"), col, 1.0, anchor=an)
        if day == 10:
            text(d, x0 + day * cell + 2, y0 + 220, lab, F(16), INK2, 0.2)
        else:
            text(d, xx, y0 + 220, lab, F(16), INK2, 0.2, anchor=an)
    text(d, MARGIN, 560, "Dieciocho días entre el informe que exculpa a Rabat y las urnas.",
         F(26, "medium"), INK, 0.2)
    text(d, MARGIN, 598, "Y el país vota con la crisis abierta.", F(26, "medium"), INK, 0.2)
    big_count(d, MARGIN, 760, 18, snap(k, 0.28, 0.7), 130, "{:d}")
    text(d, MARGIN + 165, 800, "días", F(24, "medium"), INK2, 0.2)
    source_line(d, ln["src"])
    head_foot(d, t, DUR, ACT_NAMES["E"], ln["idx"] + 1, len(SCENES))
    return img


def s_e2(t, k, ln):
    """El resultado: participación y escaños."""
    img = Image.new("RGB", (W, H), PAGE)
    d = ImageDraw.Draw(img)
    eyebrow(d, MARGIN, 150, ln["kicker"], snap(k, 0.02))
    rule(d, MARGIN, 170, colw(12), snap(k, 0.06), INK, 2)
    # 350 escaños como retícula de puntos
    x0, y0 = MARGIN, 250
    gap = 15.4
    cols = 35
    for i in range(350):
        c, r = i % cols, i // cols
        kk = 1 if i < 350 * snap(k, 0.1, 0.9) else 0
        if not kk:
            continue
        col = GREY2
        if i < 132:
            col = INK
        elif i < 132 + 116:
            col = (110, 110, 108)
        elif i < 132 + 116 + 52:
            col = SIGNAL
        d.rectangle([x0 + c * gap, y0 + r * gap, x0 + c * gap + 11, y0 + r * gap + 11], fill=col)
    text(d, MARGIN, 250 + 10 * gap + 26, "350 escaños · negro PP 132 · gris PSOE 116 · rojo VOX 52",
         F(16, "medium"), INK2, 0.2)
    # la participación, en cifra
    big_count(d, colx(0), 560, 79.5, snap(k, 0.45, 0.8), 150, "{:.1f}", " %")
    text(d, colx(0), 600, "la más alta desde 1982", F(22), INK2, 0.2)
    big_count(d, colx(7), 560, 184, snap(k, 0.6, 0.7), 150, "{:d}")
    text(d, colx(7), 600, "escaños PP + Vox (mayoría: 176)", F(22), INK2, 0.2)
    # Sumar: la caída
    d.rectangle([colx(0), 720, colx(0) + 120, 730], fill=SIGNAL)
    text(d, colx(0), 760, "SUMAR −21", F(34, "black"), SIGNAL, 0.4)
    text(d, colx(4), 760, "462.618 votos · cero escaños (SALF)", F(20), INK2, 0.2)
    source_line(d, ln["src"])
    head_foot(d, t, DUR, ACT_NAMES["E"], ln["idx"] + 1, len(SCENES))
    return img


def s_e3(t, k, ln):
    """30 de noviembre: el aforamiento, contado como una resta."""
    img = Image.new("RGB", (W, H), PAGE)
    d = ImageDraw.Draw(img)
    eyebrow(d, MARGIN, 150, ln["kicker"], snap(k, 0.02))
    rule(d, MARGIN, 170, colw(12), snap(k, 0.06), INK, 2)
    text(d, MARGIN - 4, 322, "30", F(210, "black"), INK, -2)
    text(d, MARGIN + 262, 376, "NOV", F(64, "black"), SIGNAL, 0.4)
    note(d, MARGIN, 404, "Dimite como secretario general, renuncia al acta de diputado "
                         "y deja la presidencia del partido.", 22, INK, colw(7))
    # resta: dos fueros que se caen
    ops = [("Aforamiento parlamentario", "ART. 71 CE", 0.42),
           ("Aforamiento presidencial", "ART. 102 CE", 0.58)]
    for i, (txt, art, kk0) in enumerate(ops):
        kk = snap(k, kk0, 0.45)
        y = 600 + i * 110
        text(d, MARGIN, y, "−", F(56, "black"), SIGNAL if kk > 0.5 else GREY2, 0)
        text(d, MARGIN + 54, y, txt, F(30, "medium"), INK, 0.2)
        text(d, W - MARGIN, y, art, F(22, "bold"), INK2, 1.2, anchor="rs")
        knife(d, MARGIN + 54, y - 14, W - MARGIN, y - 14, kk, SIGNAL, 5)
    note(d, MARGIN, 850, "Renunciar al escaño es lo contrario de buscar refugio.", 24, INK, colw(9))
    source_line(d, ln["src"])
    head_foot(d, t, DUR, ACT_NAMES["E"], ln["idx"] + 1, len(SCENES))
    return img


def s_f1(t, k, ln):
    img = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(img)
    eyebrow(d, colx(0), 300, ln["kicker"], snap(k, 0.05))
    for i, s in enumerate(["ESO ES TODO", "LO QUE SE PUEDE", "SOSTENER"]):
        clip_text(d, MARGIN, 420 + i * 110, s, F(96, "black"), snap(k, 0.2 + i * 0.12), WHITE, -2)
    clip_text(d, MARGIN, 760, "CON PAPELES.", F(96, "black"), snap(k, 0.55), SIGNAL, -2)
    source_line(d, ln["src"], snap(k, 0.8))
    head_foot(d, t, DUR, ACT_NAMES["F"], ln["idx"] + 1, len(SCENES))
    return img


RENDERERS = {"a1": s_a1, "a2": s_a2, "a3": s_a3, "b1": s_b1, "b2": s_b2, "b3": s_b3,
             "c1": s_c1, "c2": s_c2, "d1": s_d1, "d2": s_d2, "d3": s_d3,
             "e1": s_e1, "e2": s_e2, "e3": s_e3, "f1": s_f1}


def render(t):
    """Contrato: fotograma determinista en el segundo t."""
    if t < INTRO:
        return scene_intro(t, t / INTRO)
    for sc in SCENES:
        if sc["t0"] <= t < sc["t1"]:
            k = (t - sc["t0"]) / max(0.001, sc["t1"] - sc["t0"])
            fn = RENDERERS.get(sc["id"])
            if fn is None:
                return Image.new("RGB", (W, H), PAGE)
            img = fn(t, k, sc)
            return img
    return scene_outro(t - (DUR - OUTRO), 1.0)


if __name__ == "__main__":
    print(f"DUR {DUR:.2f}s  planos {len(SCENES)}")
    for s in SCENES:
        print(f"  {s['id']:3} {s['t0']:7.2f}–{s['t1']:7.2f}  vo {s['vdur']:5.2f}  {s['text'][:60]}")
