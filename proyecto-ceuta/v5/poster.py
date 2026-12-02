#!/usr/bin/env python3
"""Carteles: 16:9 y vertical, con el mismo idioma gráfico que el film."""
import os

from PIL import Image, ImageDraw

import film as A
import scenes
from film import (W, H, MARGIN, colx, colw, F, text, clip_text, snap,
                  PAGE, PAPER, INK, INK2, GREY, GREY2, SIGNAL, WHITE, wipe_rect)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")


def hi():
    img = Image.new("RGB", (W, H), PAGE)
    d = ImageDraw.Draw(img)
    for i in range(13):
        x = MARGIN + i * (colw(1) + 24) - 12
        d.line([x, 96, x, H - 150], fill=(216, 216, 211), width=1)
    wipe_rect(d, 0, 560, W, 566, 1, SIGNAL)
    text(d, MARGIN, 70, "CEUTA · EL EXPEDIENTE", F(19, "bold"), INK, 2.4)
    text(d, W - MARGIN, 70, "CORTO DOCUMENTAL · 2:30", F(16, "medium"), INK2, 1.6, anchor="rs")
    clip_text(d, MARGIN, 300, "EL DÍA QUE", F(140, "black"), 1, INK, -3)
    clip_text(d, MARGIN, 430, "LA VALLA", F(140, "black"), 1, INK, -3)
    clip_text(d, MARGIN, 560, "NO ESTABA", F(135, "black"), 1, SIGNAL, -3)
    text(d, MARGIN, 650, "80.000 personas en 48 horas · una sentencia · 34 cuerpos · cero pruebas de autoría",
         F(26, "medium"), INK, 0.2)
    text(d, MARGIN, 706, "11 datos, 11 fuentes. Ninguna imagen de archivo: todo dibujado en código.",
         F(20), INK2, 0.2)
    text(d, MARGIN, H - 90, "v5 · 2D", F(16, "bold"), SIGNAL, 2.2)
    text(d, W - MARGIN, H - 90, "ARCHIVO (OFL)", F(14, "medium"), GREY, 1.6, anchor="rs")
    img.save(os.path.join(OUT, "cartel-v5-16x9.jpg"), quality=94)
    return img


def vertical():
    w, h = 1080, 1350
    img = Image.new("RGB", (w, h), PAGE)
    d = ImageDraw.Draw(img)
    M = 80
    for i in range(6):
        d.line([M + i * 170, 80, M + i * 170, h - 160], fill=(216, 216, 211), width=1)
    text(d, M, 70, "CEUTA", F(26, "bold"), INK, 3.0)
    text(d, M, 108, "EL EXPEDIENTE", F(15, "medium"), INK2, 3.4)
    d.rectangle([M, 430, w - M, 438], fill=SIGNAL)
    for i, (word, col) in enumerate([("EL DÍA", INK), ("QUE LA", INK), ("VALLA NO", INK), ("ESTABA", SIGNAL)]):
        clip_text(d, M, 570 + i * 118, word, F(118, "black"), 1, col, -3)
    text(d, M, 1070, "80.000 en 48 horas.", F(28), INK2, 0.2)
    text(d, M, 1110, "Y ninguna prueba de quién", F(28), INK2, 0.2)
    text(d, M, 1150, "lo ordenó.", F(28), INK2, 0.2)
    text(d, M, h - 120, "CORTO DOCUMENTAL · 2:30 · 2D", F(17, "bold"), SIGNAL, 2.0)
    img.save(os.path.join(OUT, "cartel-v5-vertical.jpg"), quality=94)
    return img


if __name__ == "__main__":
    hi()
    vertical()
    print("carteles en", OUT)
