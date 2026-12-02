#!/usr/bin/env python3
"""
CEUTA v5 — motor 2D. Todo se dibuja: no entra ni una foto.

Gramática tomada del estilo "Swiss Motion Graphics" de lemo-opuscar:
retícula de 12 columnas, una sola familia tipográfica, un solo color señal,
entradas por barrido (nunca por fundido), movimiento con dos curvas y nada
que rebote. La diferencia es el contenido: esto es un documental.

Contrato de página, versión Python:
    DUR                  duración en segundos
    render(t) -> Image   fotograma t (determinista)
"""
import json
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1920, 1080

# ── retícula (12 columnas, márgenes 96, gutters 24)
MARGIN = 96
COLS = 12
GUTTER = 24
COLW = (W - 2 * MARGIN - (COLS - 1) * GUTTER) / COLS   # ≈ 126


def colx(i):
    return MARGIN + i * (COLW + GUTTER)


def colw(n):
    return n * COLW + (n - 1) * GUTTER


# ── paleta: papel, tinta, grises y UN color señal
PAGE = (234, 233, 229)
PAPER = (255, 255, 255)
INK = (17, 17, 17)
INK2 = (72, 72, 70)
GREY = (150, 150, 146)
GREY2 = (196, 196, 191)
SIGNAL = (200, 52, 42)
SIGNAL_D = (150, 34, 28)
WHITE = (255, 255, 255)

# ── tipografía: una familia (Archivo, OFL), varios pesos
_FONTS = {}


def F(size, weight="regular", track=0):
    key = (int(size), weight)
    if key not in _FONTS:
        name = {"black": "Archivo-Black.otf", "xbold": "Archivo-ExtraBold.otf",
                "bold": "Archivo-Bold.otf", "medium": "Archivo-Medium.otf",
                "regular": "Archivo-Regular.otf",
                "cond": "ArchivoCondensed-Bold.otf",
                "semicond": "ArchivoSemiCondensed-Bold.otf"}[weight]
        _FONTS[key] = ImageFont.truetype(os.path.join(HERE, "fonts", name), int(size))
    f = _FONTS[key]
    if track:
        try:
            f.set_variation_by_axes([track])
        except Exception:
            pass
    return f


# ── curvas: dos, y sólo dos
def cbez(t, x1=0.7, x2=0.2):
    """cubic-bezier(.7,0,.2,1) aproximada: la curva de los 'snaps'."""
    t = max(0.0, min(1.0, t))
    return 3 * (1 - t) ** 2 * t * 0 + 3 * (1 - t) * t ** 2 * 1 + t ** 3  # placeholder suave


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in_out(t):
    t = max(0.0, min(1.0, t))
    return 3 * t * t - 2 * t * t * t


def snap(t, t0, dur=0.42):
    """Entrada que 'aterriza': empieza un poco antes y llega al tiempo exacto."""
    return ease_out((t - t0) / dur)


def seg(t, a, b):
    if b <= a:
        return 1.0 if t >= b else 0.0
    return max(0.0, min(1.0, (t - a) / (b - a)))


def lerp(a, b, k):
    return a + (b - a) * k


# ── primitivas
def tw(d, s, f, track=0.0):
    if not s:
        return 0.0
    return f.getlength(s) + track * max(0, len(s) - 1)


def advance(s, f, track, i):
    """Posición del carácter i: prefijo medido (kerning incluido) + tracking."""
    return (f.getlength(s[:i]) if i else 0.0) + track * i


def text(d, x, y, s, f, fill=INK, track=0.0, anchor="ls"):
    """Texto con tracking opcional (PIL no lo trae). anchor ls = línea base izquierda."""
    if not s:
        return 0.0
    if track == 0:
        d.text((x, y), s, font=f, fill=fill, anchor=anchor)
        return d.textlength(s, font=f)
    w = f.getlength(s) + track * (len(s) - 1)
    if anchor != "ls":
        if anchor[0] == "r":
            x -= w
        elif anchor[0] == "m":
            x -= w / 2
    cx = x
    for i, ch in enumerate(s):
        d.text((cx, y), ch, font=f, fill=fill, anchor="ls")
        nxt = advance(s, f, track, i + 1)
        cx = x + nxt
    return w


def clip_text(d, x, y, s, f, k, fill=INK, track=0.0, rise=None):
    """Revelado por barrido horizontal, no por fundido: el texto sale de una ventana."""
    if k <= 0.001 or not s:
        return
    img = d._image
    size = f.size
    full = tw(d, s, f, track)
    kk = min(1.0, k)
    wclip = max(1.0, full * (1 - (1 - kk) ** 3.4) + 3)
    bx0 = int(max(0, x - 8))
    by0 = int(max(0, y - size * 1.28))
    bx1 = int(min(img.size[0], x + wclip + 8))
    by1 = int(min(img.size[1], y + size * 0.38))
    if bx1 - bx0 < 3 or by1 - by0 < 3:
        return
    layer = Image.new("RGBA", (bx1 - bx0, by1 - by0), (0, 0, 0, 0))
    dl = ImageDraw.Draw(layer)
    cx = x - bx0
    if track == 0:
        dl.text((cx, y - by0), s, font=f, fill=fill, anchor="ls")
    else:
        for i, ch in enumerate(s):
            dl.text((cx, y - by0), ch, font=f, fill=fill, anchor="ls")
            cx = x - bx0 + advance(s, f, track, i + 1)
    mask = Image.new("L", layer.size, 0)
    ImageDraw.Draw(mask).rectangle([0, 0, int(wclip) + 2, layer.size[1]], fill=255)
    layer.putalpha(Image.composite(layer.split()[3], Image.new("L", layer.size, 0), mask))
    img.paste(layer, (bx0, by0), layer)


def wipe_rect(d, x0, y0, x1, y1, k, fill=INK):
    if k <= 0.001:
        return
    x1k = x0 + (x1 - x0) * min(1.0, k)
    d.rectangle([x0, y0, x1k, y1], fill=fill)


def knife(d, x0, y0, x1, y1, k, col=INK, w=3):
    if k <= 0.001:
        return
    d.line([x0, y0, x0 + (x1 - x0) * min(1, k), y0 + (y1 - y0) * min(1, k)], fill=col, width=w)


# ── cabecera / pie de página fijos del film
def head_foot(d, t, dur, section, num, total):
    # filete superior y cabecera mínima, como una página de programa
    d.line([MARGIN, 78, W - MARGIN, 78], fill=INK, width=1)
    text(d, MARGIN, 56, "CEUTA · EL EXPEDIENTE", F(15, "bold"), INK, 2.6)
    text(d, MARGIN + 300, 56, "un documental sobre lo que se puede probar", F(15, "regular"), INK2, 0.4)
    text(d, W - MARGIN, 56, f"{int(t // 60):02d}:{int(t % 60):02d} / {int(dur // 60):02d}:{int(dur % 60):02d}",
         F(15, "regular"), INK2, 0.6, anchor="rs")
    # pie: sección y número de plano
    d.line([MARGIN, H - 74, W - MARGIN, H - 74], fill=GREY2, width=1)
    text(d, MARGIN, H - 50, section.upper(), F(13, "medium"), INK2, 2.2)
    text(d, W - MARGIN, H - 50, f"PLANO {num:02d} / {total:02d}", F(13, "medium"), INK2, 2.2, anchor="rs")


def source_line(d, s, k=1.0):
    if not s or k <= 0.01:
        return
    y = H - 100
    wl = text(d, MARGIN, y, "FUENTE", F(11, "black"), GREY, 1.1)
    text(d, MARGIN + wl + 14, y, s, F(12, "regular"), INK2, 0.1)


def stamp(d, txt, x, y, k, col=SIGNAL):
    """Tampón: el único elemento que no va a la retícula cuando está torcido."""
    if k <= 0.01:
        return
    f = F(58, "black")
    w = tw(d, txt, f, 3)
    img = d._image
    layer = Image.new("RGBA", (int(w + 80), 130), (0, 0, 0, 0))
    dd = ImageDraw.Draw(layer)
    dd.rectangle([4, 4, w + 74, 122], outline=col + (255,), width=5)
    dd.text((36, 96), txt, font=f, fill=col + (255,), anchor="ls")
    layer = layer.rotate(4.5, expand=True, resample=Image.BICUBIC)
    a = int(255 * min(1.0, k))
    if a < 255:
        al = layer.split()[3].point(lambda v: int(v * a / 255))
        layer.putalpha(al)
    img.paste(layer, (int(x), int(y)), layer)


# ── piezas de datos, dibujadas como formas gráficas (no como gráfico de oficina)
def bars(d, x, y, w, rows, k, row_h=72, fs=26, col=INK, sig_col=SIGNAL, vmax=None, unit=""):
    vmax = vmax or max(r[1] for r in rows) or 1
    for i, (lab, val, note) in enumerate(rows):
        kk = snap(k, i * 0.18 + 0.10, 0.5)
        if kk <= 0:
            continue
        yy = y + i * row_h
        text(d, x, yy + fs, lab, F(fs, "medium"), INK, 0.3)
        bw = (w - 470) * (val / vmax) * kk
        d.rectangle([x + 300, yy + 4, x + 300 + max(2, bw), yy + fs + 10], fill=col)
        text(d, x + 320 + bw, yy + fs, f"{val}", F(fs, "bold"), col, 0.6)
        if note:
            text(d, x, yy + fs + 22, note, F(15, "regular"), INK2, 0.2)


def dotfield(d, x, y, w, h, n, k, cols=None, dot=3.1, gap=8.4, col=INK, sig=None, sig_n=0):
    """Cada punto, mil personas. Se ve el volumen sin dibujar a nadie."""
    cols = cols or int(w // gap)
    rows = int(h // gap)
    total = cols * rows
    n = min(n, total)
    for i in range(N_visible(n, k)):
        c = i % cols
        r = i // cols
        fill = col
        if sig and i >= n - sig_n:
            fill = sig
        d.ellipse([x + c * gap, y + r * gap, x + c * gap + dot, y + r * gap + dot], fill=fill)


def N_visible(n, k):
    return int(round(n * max(0.0, min(1.0, k))))


def number_count(d, x, y, value, k, fmt="{:,.0f}", size=300, weight="black", col=INK, suffix=""):
    v = value * max(0.0, min(1.0, k))
    if k > 0.03 and int(v) == 0 and value >= 1:
        v = 1
    if abs(value - round(value)) < 1e-9 and isinstance(value, int):
        v = int(round(v))
    s = fmt.format(v) + suffix
    s = s.replace(",", ".")
    text(d, x, y, s, F(size, weight), col, -size * 0.02)


def spain_map(d, x, y, w, k, labels=True, col=INK, sea=None, route_from=None, route_to=None):
    """
    Península + Estrecho + Ceuta, esquemático y declarado como tal.
    Coordenadas normalizadas en un lienzo 0..1 que se escala a w.
    """
    h = w * 0.62
    S = lambda u, v: (x + u * w, y + v * h)
    land = [(0.02, 0.36), (0.06, 0.20), (0.18, 0.12), (0.30, 0.10), (0.40, 0.14),
            (0.46, 0.24), (0.52, 0.26), (0.58, 0.22), (0.70, 0.16), (0.86, 0.12),
            (0.97, 0.18), (0.96, 0.36), (0.90, 0.44), (0.82, 0.46), (0.78, 0.40),
            (0.70, 0.34), (0.62, 0.33), (0.58, 0.38), (0.52, 0.36), (0.48, 0.30),
            (0.44, 0.34), (0.38, 0.42), (0.30, 0.44), (0.20, 0.42), (0.10, 0.44)]
    poly = [S(u, v) for u, v in land]
    kk = max(0.0, min(1.0, k))
    if kk < 1:
        cut = int(len(poly) * kk)
        poly = poly[:max(2, cut)]
    d.polygon(poly, fill=col)
    # África: al otro lado del estrecho
    afr = [(0.02, 0.62), (0.14, 0.55), (0.28, 0.54), (0.40, 0.58), (0.50, 0.56),
           (0.62, 0.60), (0.78, 0.58), (0.90, 0.62), (0.97, 0.70), (0.97, 0.99),
           (0.02, 0.99)]
    d.polygon([S(u, v) for u, v in afr], fill=(col if kk > 0.6 else (col[0], col[1], col[2])))
    # Ceuta: punto señal
    cx, cy = S(0.635, 0.505)
    r = 5 + 3 * ease_out(k)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(SIGNAL if sea is None else sea))
    if labels and kk > 0.75:
        text(d, cx + 14, cy + 5, "CEUTA", F(15, "bold"), SIGNAL if sea is None else sea, 1.6)
        text(d, S(0.30, 0.22)[0], S(0.30, 0.22)[1], "ESPAÑA", F(15, "bold"), PAGE, 2.2)
        text(d, S(0.20, 0.86)[0], S(0.20, 0.86)[1], "MARRUECOS", F(15, "bold"), PAGE, 2.2)
    if route_from and route_to and kk > 0.9:
        p0, p1 = S(*route_from), S(*route_to)
        d.line([p0, p1], fill=SIGNAL, width=3)
    return h
