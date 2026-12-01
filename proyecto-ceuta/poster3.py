#!/usr/bin/env python3
"""Cartel y hoja de contactos de la v3 (a partir del render real, no de plantillas)."""
import os, sys
import render3 as R
from PIL import Image, ImageDraw, ImageFilter
from engine import font

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "v3")
W, H = R.W, R.H

# ── cartel
# placa limpia: sólo la maqueta, sin rótulos (el cartel pone su propia tipografía)
cam = R.shot_cam(3.09, 0.74, 0.62, 0.42, 0.50)
rgb, mask = R.splat(cam, light=R._light_for(1, 9.0))
base = Image.fromarray((rgb * 255).astype("uint8")).resize((W, H), Image.BICUBIC)
base = base.filter(ImageFilter.GaussianBlur(1.2))
# vineta
vin = Image.new("L", (W, H), 0)
vd = ImageDraw.Draw(vin)
vd.ellipse([-W * 0.45, -H * 0.75, W * 1.45, H * 1.75], fill=255)
vin = vin.filter(ImageFilter.GaussianBlur(180))
overlay = Image.new("RGB", (W, H), (5, 7, 11))
poster = Image.composite(base, overlay, vin)
poster = Image.blend(poster, overlay, 0.22)
grad = Image.new("L", (W, 1))
for x in range(W):
    grad.putpixel((x, 0), int(240 * max(0.0, 1.0 - x / (W * 0.85))))
poster = Image.composite(overlay, poster, grad.resize((W, H)))
pd = ImageDraw.Draw(poster)
pd.text((86, 120), "CEUTA · EL EXPEDIENTE", font=font(22, "mono"), fill=(232, 180, 90))
pd.text((80, 168), "EL DÍA QUE", font=font(104, "condb"), fill=(248, 249, 252))
pd.text((80, 268), "ABRIERON", font=font(104, "condb"), fill=(248, 249, 252))
pd.text((80, 368), "LA PUERTA", font=font(104, "condb"), fill=(232, 180, 90))
pd.text((86, 500), "10 capítulos · 9 minutos · hemeroteca, datos y la teoría,", font=font(26), fill=(206, 212, 226))
pd.text((86, 534), "contada entera y desmontada después", font=font(26), fill=(206, 212, 226))
pd.line([86, 590, 470, 590], fill=(232, 180, 90), width=3)
pd.text((86, 606), "HECHO · INTERPRETACIÓN · NO PROBADO", font=font(19, "mono"), fill=(150, 156, 172))
pd.text((86, H - 92), "Maqueta esquemática. Personajes genéricos y ficticios.", font=font(19, "mono"),
        fill=(150, 156, 172))
pd.text((86, H - 62), "Fuentes citadas en pantalla: RTVE · El País · El Mundo · CNI · Policía · Interior · STS 814/2026",
        font=font(17, "mono"), fill=(120, 126, 142))
poster.save(os.path.join(OUT, "poster3.jpg"), quality=92)
print("poster ok")

# ── hoja de contactos
ts = [10, 30, 55, 70, 100, 125, 160, 190, 215, 235, 265, 300, 330, 355, 385, 410,
      440, 465, 490, 520, 545, 558]
cols, rows = 3, 8
tw, th = 426, 240
sheet = Image.new("RGB", (cols * tw + 4 * (cols + 1), rows * th + 4 * (rows + 1)), (10, 12, 16))
sd = ImageDraw.Draw(sheet)
for i, t in enumerate(ts):
    fr = R.render_frame(t).convert("RGB").resize((tw, th))
    x = 4 + (i % cols) * (tw + 4)
    y = 4 + (i // cols) * (th + 4)
    sheet.paste(fr, (x, y))
    lab = f"{int(t // 60)}:{int(t % 60):02d}"
    sd.rectangle([x, y + th - 22, x + 62, y + th], fill=(0, 0, 0))
    sd.text((x + 6, y + th - 20), lab, font=font(15, "mono"), fill=(232, 180, 90))
sheet.save(os.path.join(OUT, "contacto3.jpg"), quality=88)
print("hoja ok")
