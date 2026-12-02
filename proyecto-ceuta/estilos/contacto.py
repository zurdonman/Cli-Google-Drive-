#!/usr/bin/env python3
# Contacto de los estilos candidatos: una hoja para mirar, con nombre y motivo.
# Los fotogramas vienen de las películas de demostración incluidas en la herramienta.
import json, os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "..", "v5", "fonts")
IMG = os.path.join(HERE, "img")

PAGE = (234, 233, 229)
INK = (17, 17, 17)
INK2 = (72, 72, 70)
GREY = (150, 150, 146)
SIGNAL = (200, 52, 42)

def font(weight, size):
    name = {"black": "Archivo-Black.otf", "xbold": "Archivo-ExtraBold.otf",
            "bold": "Archivo-Bold.otf", "medium": "Archivo-Medium.otf",
            "regular": "Archivo-Regular.otf"}[weight]
    return ImageFont.truetype(os.path.join(FONTS, name), size)

# (slug, número, nombre, por qué sube la chicha)
PICKS = [
    ("swiss-motion", 36, "Gráfica suiza", "EL QUE YA TIENES · limpio, frío, cero sobresalto"),
    ("halftone-dossier", 29, "Dosier de trama", "SELLOS que golpean y titulares con sombra"),
    ("kino-montage", 6, "Montaje constructivista", "diagonales, números que cuentan, 120 BPM"),
    ("text-flash-cuts", 42, "Cartelas que cortan", "tarjetas de 2 a 9 fotogramas a pantalla completa"),
    ("visual-investigation", 5, "Investigación visual", "un reloj único; lo probado y lo no, separados"),
    ("dark-documentary", 92, "Documental de radar", "negro hasta que el barrido toca: eco y olvido"),
    ("security-xray", 91, "Rayos X de seguridad", "cada material con su color; contorno por grosor"),
    ("transit-map", 97, "Plano de metro", "el Estrecho como esquema: ocho direcciones"),
    ("dataviz", 94, "Datos que cuentan", "el gráfico ES la película, con notas a lápiz"),
    ("game-show", 61, "Concurso de ritmo", "cada dato, una ronda con veredicto"),
    ("microgame", 60, "Microjuego", "ráfagas de cinco segundos para redes"),
    ("pixel-rpg", 58, "RPG de píxeles", "320×180, cajas de texto que teclean"),
    ("comic-history", 56, "Cómic de historia", "los países como marionetas de papel"),
    ("oscilloscope-math", 76, "Osciloscopio", "fósforo verde y lecturas de instrumento"),
]

TW, TH = 368, 207          # imagen 16:9
CAP = 96                   # pie
COLS = 5
PAD = 26
HEADER = 202
FOOT = 54

rows = (len(PICKS) + COLS - 1) // COLS
W = PAD + COLS * (TW + PAD)
H = HEADER + rows * (TH + CAP + PAD) + FOOT
sheet = Image.new("RGB", (W, H), PAGE)
d = ImageDraw.Draw(sheet)

# cabecera
d.text((PAD, 44), "CEUTA · LA HERRAMIENTA", font=font("bold", 20), fill=SIGNAL)
d.text((PAD, 74), "99 estilos, 14 candidatos", font=font("black", 64), fill=INK)
d.text((PAD, 148), "Cada recuadro es un fotograma real de la película de demostración de ese estilo, no una ilustración.",
       font=font("regular", 19), fill=INK2)
d.line([(PAD, 190), (W - PAD, 190)], fill=INK, width=2)

for i, (slug, num, name, why) in enumerate(PICKS):
    r, c = divmod(i, COLS)
    x = PAD + c * (TW + PAD)
    y = HEADER + r * (TH + CAP + PAD)
    p = os.path.join(IMG, slug + ".jpg")
    im = Image.open(p).convert("RGB").resize((TW, TH), Image.LANCZOS)
    sheet.paste(im, (x, y))
    # marca del que ya está usado
    if slug == "swiss-motion":
        d.rectangle([x, y, x + TW - 1, y + TH - 1], outline=SIGNAL, width=3)
    d.text((x, y + TH + 10), f"{num:02d}  {name}", font=font("xbold", 21), fill=INK)
    # motivo, a dos líneas como mucho
    words, line, lines = why.split(), "", []
    for w in words:
        t = (line + " " + w).strip()
        if d.textlength(t, font=font("regular", 16)) > TW:
            lines.append(line); line = w
        else:
            line = t
    lines.append(line)
    for j, ln in enumerate(lines[:2]):
        d.text((x, y + TH + 38 + j * 21), ln, font=font("regular", 16), fill=INK2)

d.line([(PAD, H - FOOT + 8), (W - PAD, H - FOOT + 8)], fill=(196, 196, 191), width=1)
d.text((PAD, H - FOOT + 18), "Fotogramas de los demos de la herramienta (documentación CC BY-NC 4.0 · demos CC BY 4.0). "
                             "Solo como referencia de lectura: el corto entregado no usa material ajeno.",
       font=font("regular", 14), fill=GREY)

out = os.path.join(HERE, "contacto-estilos.jpg")
sheet.save(out, quality=86, optimize=True)
print(out, sheet.size, round(os.path.getsize(out) / 1e6, 2), "MB")
