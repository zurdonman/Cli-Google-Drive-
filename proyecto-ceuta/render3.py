#!/usr/bin/env python3
"""
CEUTA — EL EXPEDIENTE · v3 (8–10 min, con capítulos)

Contrato: build_scenes() devuelve (SCENES, CHAPTERS, DUR).
Cada escena: dict(id, t0, t1, cam0, cam1, draw(t, d, a), chapter, slug)

Reglas que no se tocan:
  · El mapa es una maqueta declarada. No es un plano.
  · Ninguna persona real ilustrada. Figuras de arcilla genéricas, por oficio.
  · Toda hipótesis lleva nota y etiqueta. Se cuenta entera y luego se pesa.
"""
import json, math, os
import numpy as np
from PIL import Image, ImageDraw

import engine as E
from engine import (W, H, RW, RH, font, seg, ease, ramp, wrap, scrim, clay, character,
                    project, counter, bar_chart, card, chip, grade_badge, splat)

HERE = os.path.dirname(os.path.abspath(__file__))


# ═══════════════════════════════════════════════════ guion
# Cada capítulo: (título, subtítulo, narración)
CHAPTERS = [
    ("01", "LA GEOGRAFÍA", "Veinte kilómetros cuadrados y una puerta que no es tuya", "c1"),
    ("02", "LA SENTENCIA", "STS 814/2026 y el sobre que se convirtió en marea", "c2"),
    ("03", "EL DÍA", "30 y 31 de julio: cuántos, cuánto y cuántos no volvieron", "c3"),
    ("04", "EL PROGRAMA", "Lo que PP y Vox prometieron antes de los informes", "c4"),
    ("05", "LA TEORÍA", "La versión que circula: Marruecos, Israel y el premio", "c5"),
    ("06", "LOS INDICIOS", "Barak MX, Ofek 13, el calendario y la tesis china", "c6"),
    ("07", "LA PRUEBA", "Un móvil no es una prueba: seis hipótesis con nota", "c7"),
    ("08", "LAS URNAS", "29N: quién ganó, con cuántos votos y quién se quedó fuera", "c8"),
    ("09", "LOS NÚMEROS", "184 escaños, 79,5 % y el desplome de Sumar", "c9"),
    ("10", "EL DESPUÉS", "La dimisión, el aforamiento y lo que sí encaja", "c10"),
]

# voces de la v3, con sus duraciones medidas
VO_DUR = {}


def load_vo():
    p = os.path.join(HERE, "v3", "vo_dur.json")
    if os.path.exists(p):
        VO_DUR.update(json.load(open(p, encoding="utf-8")))
    return VO_DUR


load_vo()


# ═══════════════════════════════════════════════════ cámaras
# az≈π mira desde el sur: norte arriba, este a la derecha.
WIDE = dict(az=3.06, el=0.60, scale=3.50, tx=0.0, tz=0.0, cx=0.38, cy=0.58)
TOP = dict(az=3.06, el=1.12, scale=2.90, tx=0.0, tz=0.0, cx=0.34, cy=0.60)
TARAJAL = dict(az=3.16, el=0.52, scale=4.60, tx=-52.0, tz=-46.0, cx=0.30, cy=0.58)
HACHO = dict(az=2.86, el=0.50, scale=4.80, tx=54.0, tz=54.0, cx=0.34, cy=0.52)
SEA = dict(az=3.40, el=0.30, scale=3.30, tx=-20.0, tz=-30.0, cx=0.40, cy=0.50)
CITY = dict(az=3.02, el=0.50, scale=4.40, tx=-14.0, tz=-30.0, cx=0.36, cy=0.56)
BORDER = dict(az=3.10, el=0.46, scale=5.00, tx=-64.0, tz=-40.0, cx=0.28, cy=0.58)
PULL = dict(az=3.06, el=0.78, scale=1.10, tx=0.0, tz=0.0, cx=0.50, cy=0.52)
DARK = dict(az=3.06, el=0.72, scale=1.30, tx=0.0, tz=0.0, cx=0.50, cy=0.52)


def lerp_cam(a, b, k):
    k = ease(k)
    return {key: a[key] + (b[key] - a[key]) * k for key in a}


def zoom(cam, f, cx=None, tx=None, tz=None):
    c = dict(cam)
    c["scale"] = cam["scale"] * f
    if cx is not None:
        c["cx"] = cx
    if tx is not None:
        c["tx"] = tx
    if tz is not None:
        c["tz"] = tz
    return c


# ═══════════════════════════════════════════════════ helpers de composición
def title_card(d, t, t0, t1, code, title, sub, big=False):
    a = seg(t, t0, t0 + 0.5) * (1 - seg(t, t1 - 0.45, t1))
    if a <= 0.01:
        return
    y = 250 if big else 286
    d.text((96, y - 74 if big else y - 56), code, font=font(20 if not big else 24, "mono"),
           fill=(232, 180, 90, int(230 * a)))
    fs = 92 if big else 66
    d.text((96, y), title, font=font(fs, "condb"), fill=(248, 249, 252, int(246 * a)))
    tw = d.textlength(title, font=font(fs, "condb"))
    d.rectangle([96, y + fs + 14, 96 + min(tw, 420), y + fs + 19], fill=(232, 180, 90, int(220 * a)))
    d.text((96, y + fs + 34), sub, font=font(25), fill=(186, 192, 206, int(228 * a)))


def card_bg(d, x, y, w, h, a, col=(9, 11, 16), rad=16):
    """Placa opaca: el texto de datos no debe mezclarse con la maqueta."""
    if a <= 0.01:
        return
    d.rounded_rectangle([x, y, x + w, y + h], radius=rad,
                        fill=col + (int(205 * a),), outline=(58, 64, 80, int(150 * a)))


def chapter_bug(d, t, ch, a=1.0):
    """Esquinita con el número de capítulo, siempre visible."""
    if a <= 0.01:
        return
    code, name = ch[0], ch[1]
    d.text((64, 52), "CEUTA · EL EXPEDIENTE", font=font(19, "mono"),
           fill=(150, 156, 172, int(200 * a)))
    d.text((64, 76), f"{code}  {name}", font=font(30, "condb"), fill=(230, 234, 244, int(232 * a)))
    row = chapter_at(TIME[0])
    sub = row[3] if len(row) > 3 and row[3] else ""
    if sub:
        d.text((64, 118), sub, font=font(18), fill=(168, 174, 190, int(215 * a)))


def source_line(d, t, txt, y=None, a=1.0):
    if a <= 0.01:
        return
    y = y if y is not None else H - 46
    d.text((64, y), txt, font=font(16, "mono"), fill=(126, 132, 148, int(210 * a)))


def tag(d, t, kind):
    col = {"HECHO": (140, 200, 160), "INTERPRETACIÓN": (232, 180, 90), "NO PROBADO": (226, 120, 110)}[kind]
    txt = kind
    w = d.textlength(txt, font=font(17, "mono"))
    d.rectangle([W - 64 - w - 26, 52, W - 64, 84], outline=col + (140,))
    d.text((W - 64 - w - 13, 58), txt, font=font(17, "mono"), fill=col + (235,))


def subtitle(d, t, txt, a_all=1.0, size=34):
    """Subtítulo quemado, con banda, para que se lea sobre la maqueta."""
    if a_all <= 0.02:
        return
    size = min(size, 34)
    lines = wrap(d, txt, size, W - 300)
    y = H - 92 - (len(lines) - 1) * (size + 8)
    bw = max(d.textlength(ln, font=font(size)) for ln in lines)
    d.rectangle([(W - bw) / 2 - 26, y - 14, (W + bw) / 2 + 26, y + len(lines) * (size + 8)],
                fill=(5, 6, 10, int(130 * a_all)))
    for ln in lines:
        tw = d.textlength(ln, font=font(size))
        d.text(((W - tw) / 2, y), ln, font=font(size), fill=(250, 250, 252, int(250 * a_all)))
        y += size + 8


# ═══════════════════════════════════════════════════ capítulos
CAST = {
    1: ("portavoz", "20 km²: todo cabe en un plano", 300, 792, 200),
    2: ("jueza", "un fallo del Supremo, un sobre, una marea", 300, 792, 200),
    3: ("pick", "el que nada no llega", 300, 800, 208),
    4: ("portavoz", "prometer la valla y depender del vecino", 320, 806, 190),
    5: ("censor", "el bulo: un sobre que se convierte en marea", 250, 806, 190),
    6: ("poli", "430 millones y ni un papel firmado", 1180, 470, 150),
    7: ("puppet", "hilos hay; titiritero, no consta", 1440, 800, 170),
    8: ("mayor", "las urnas no leen informes", 300, 800, 200),
    9: ("portavoz", "462.618 votos, cero escaños", 300, 806, 190),
    10: ("jueza", "renunciar al fuero no es buscar refugio", 470, 792, 196),
}
CARD_X = 1082



TIMELINE = [
    ("8 jul", "STS 814/2026, publicada"),
    ("30-31 jul", "70-80 mil personas cruzan"),
    ("6 ago", "la tesis china, en El Mundo"),
    ("16-17 sep", "Israel y Marruecos, embajadas"),
    ("30 sep", "el Senado: 145 a 108"),
    ("11 nov", "el CNI: sin mano marroquí"),
    ("13 nov", "la Policía: 18 funcionarios"),
    ("29 nov", "PP y Vox ganan"),
    ("30 nov", "Sánchez dimite"),
]


def draw_timeline(d, x, y, w, t, t0, upto=None, fs=17):
    a = seg(t, t0, t0 + 0.6)
    if a <= 0.01:
        return
    d.text((x, y - 30), "CRONOLOGÍA", font=font(17, "mono"), fill=(160, 166, 182, int(215 * a)))
    d.line([x + 4, y, x + 4, y + len(TIMELINE) * 30], fill=(70, 76, 92, int(180 * a)), width=2)
    for i, (date, txt) in enumerate(TIMELINE):
        aa = seg(t, t0 + i * 0.12, t0 + i * 0.12 + 0.4)
        yy = y + i * 30
        d.ellipse([x, yy + 4, x + 9, yy + 13], fill=(232, 180, 90, int(230 * aa)))
        d.text((x + 22, yy), date, font=font(fs, "mono"), fill=(232, 180, 90, int(228 * aa)))
        d.text((x + 140, yy), txt, font=font(fs), fill=(206, 212, 226, int(226 * aa)))


def ch1(t, d, a):   # geografía
    local = t - a
    cam = CUR_CAM[0]
    P = E.WORLD["poi"]
    if seg(local, 7.0, 7.6) > 0.01:
        px, py = project(cam, P["tarajal"][0], P["tarajal"][1], 0.6)
        chip(d, px + 18, py - 10, "EL TARAJAL", local, 7.0, 14.0, col=(226, 120, 110))
    if seg(local, 13.0, 13.6) > 0.01:
        px, py = project(cam, P["hacho"][0], P["hacho"][1], 2.6)
        chip(d, px + 16, py - 10, "MONTE HACHO", local, 13.0, 20.0, col=(176, 196, 224))
    if seg(local, 19.0, 19.6) > 0.01:
        px, py = project(cam, 0.50, 0.345, 0.4)
        chip(d, px + 10, py + 16, "PUERTO", local, 19.0, 25.0, col=(170, 190, 210))
    counter(d, 96, 300, 20, local, 4.0, 7.5, size=88, suffix=" km²")
    counter(d, 96, 398, 83595, local, 9.0, 12.5, size=52, suffix=" hab.")
    card(d, CARD_X, 210, 700, 200, "ÚNICA FRONTERA TERRESTRE DE LA UE EN ÁFRICA",
         ["Ceuta y Melilla son el único borde terrestre de la Unión en África.",
          "Marruecos las reclama desde 1956: «presidios ocupados»."],
         local, 11.0, 30.0)
    card(d, CARD_X, 440, 700, 190, "UNA PUERTA QUE NO ES TUYA",
         ["El Tarajal es un paso de 300 metros. Al otro lado manda Rabat.",
          "La ciudad no controla cuánta gente entra: controla qué hace con ella."],
         local, 22.0, 38.0, accent=(226, 120, 110))
    tag(d, local, "HECHO")
    source_line(d, local, "Fuentes: padrón de Ceuta · Senado · Moncloa · El País")


def ch2(t, d, a):   # la sentencia
    local = t - a
    _sts = int(240 * seg(local, 4.4, 5.0))
    d.text((96, 210), "STS", font=font(58, "condb"), fill=(248, 249, 252, _sts))
    d.text((96, 272), "814/2026", font=font(58, "condb"), fill=(248, 249, 252, _sts))
    card(d, CARD_X, 200, 720, 210, "QUÉ DICE EL FALLO",
         ["La devolución en caliente solo cabe si se ha superado un «elemento de contención fronterizo».",
          "Quien llega nadando no lo ha superado: no se le puede devolver sin expediente."],
         local, 5.0, 20.0)
    card(d, CARD_X, 440, 720, 190, "EL AVISO",
         ["La Guardia Civil advirtió por nota de despacho a Interior: podía generar «un efecto llamada hacia las entradas a nado»."],
         local, 18.0, 28.0, accent=(226, 120, 110))
    card(d, CARD_X, 660, 720, 200, "EL SOBRE",
         ["Dos semanas después circuló en redes una versión que no era el fallo: «España ha abierto la frontera».",
          "Ese sobre convertido en marea es el primer actor de esta historia."],
         local, 27.0, 42.0, accent=(232, 180, 90))
    tag(d, local, "HECHO")
    source_line(d, local, "Fuentes: El País (30 sep 2026), desclasificación de la nota; STS 814/2026")


def ch3(t, d, a):   # el día
    local = t - a
    counter(d, 96, 250, 70000, local, 4.0, 13.0, size=150, suffix="")
    d.text((100, 410), "personas en 48 horas", font=font(30),
           fill=(200, 206, 220, int(230 * seg(local, 4.2, 5.2))))
    d.text((100, 452), "Ceuta tiene 83.595 habitantes", font=font(24, "mono"),
           fill=(150, 156, 172, int(220 * seg(local, 6.0, 7.0))))
    card_bg(d, 84, 496, 730, 208, seg(local, 12.4, 13.4))
    bar_chart(d, 96, 520, 700, 220, [
        ("Interior", 50000, (120, 160, 210), "cifra oficial mínima"),
        ("Vivas", 60000, (150, 190, 160), "presidente de la Ciudad"),
        ("Senado·RTVE", 80000, (230, 180, 110), "rango usado en el exterior"),
    ], local, 13.0, 24.0, fs=19)
    card(d, CARD_X, 200, 720, 160, "Y VOLVIERON",
         ["37.500 personas habían vuelto a Marruecos a las 15:30 del viernes 31."],
         local, 24.0, 31.0, accent=(150, 190, 210))
    card(d, CARD_X, 400, 720, 180, "LO QUE NO ADMITE RANGO",
         ["34 cuerpos recuperados (fuentes policiales, EFE).",
          "Recuentos posteriores: 88 muertes en el conjunto del episodio."],
         local, 30.0, 40.0, accent=(226, 120, 110))
    card(d, CARD_X, 620, 720, 240, "TRES VERSIONES DE LA AUTORÍA",
         ["Gobierno: mafias que trafican con personas.",
          "CNI (11 nov): sin evidencias de acción marroquí.",
          "Policía (13 nov): 18 funcionarios de Rabat identificados."],
         local, 38.0, 50.0, accent=(232, 180, 90))
    tag(d, local, "HECHO")
    source_line(d, local, "Fuentes: Interior · RTVE · Senado · EFE · CNI (11 nov) · Policía (13 nov)")


def ch4(t, d, a):   # el programa
    local = t - a
    a_t = seg(local, 3.0, 6.0)
    if a_t > 0.01:
        card_bg(d, 84, 300, 700, 420, a_t)
    draw_timeline(d, 96, 330, 640, local, 3.0)
    card(d, CARD_X, 176, 740, 268, "PP · 29N",
         ["Más militares en Ceuta, Melilla y Canarias.",
          "Las Fuerzas Armadas en la frontera «cuando lo exija la seguridad nacional».",
          "Reforma de Extranjería: el rechazo en frontera cubriría también las entradas a nado.",
          "Vallas, espigones, sensores, térmicas y drones."],
         local, 4.0, 38.0, accent=(120, 160, 210))
    card(d, CARD_X, 464, 740, 240, "VOX · 29N",
         ["Militarizar la frontera: vigilancia terrestre, marítima y aérea.",
          "Sanciones a Rabat y suspensión de acuerdos.",
          "Procesar a Sánchez «por traición». No menciona la OTAN."],
         local, 20.0, 40.0, accent=(150, 190, 160))
    a6 = seg(local, 41.0, 41.8)
    if a6 > 0.01:
        d.rounded_rectangle([96, 664, 1080, 830], radius=14, fill=(10, 12, 18, int(220 * a6)),
                            outline=(226, 120, 110, int(190 * a6)))
        d.text((128, 684), "EL HUECO", font=font(19, "mono"), fill=(226, 120, 110, int(230 * a6)))
        for i, ln in enumerate(["El artículo 6 del Tratado de Washington obliga a consultar",
                                "si atacan a un aliado. No cubre Ceuta ni Melilla.",
                                "Contra la ciudad no hay artículo 5."]):
            d.text((128, 720 + i * 36), ln, font=font(25),
                   fill=(236, 240, 248, int(240 * a6)))
    tag(d, local, "HECHO")
    source_line(d, local, "Fuentes: ABC · Heraldo (programas 29N) · escudodigital (art. 6 OTAN)")


def ch5(t, d, a):   # la teoría
    local = t - a
    steps = [("1", "España reconoce Palestina, habla de genocidio, embarga armas y retira a su embajadora."),
             ("2", "Marruecos abre la puerta del Tarajal, con Israel o para Israel."),
             ("3", "España queda en evidencia: ni controla la frontera ni tiene artículo 5."),
             ("4", "El castigo funciona: cae Sánchez y gobiernan PP y Vox.")]
    for i, (n, txt) in enumerate(steps):
        t0 = 6.0 + i * 9.5
        aa = seg(local, t0, t0 + 0.6) * (1 - seg(local, t0 + 8.6, t0 + 9.3))
        if aa <= 0.01:
            continue
        y = 640 + i * 92
        d.rounded_rectangle([520, y - 14, 1740, y + 70], radius=12, fill=(9, 11, 16, int(180 * aa)))
        d.text((548, y), n, font=font(32, "bold"), fill=(232, 180, 90, int(240 * aa)))
        yy = y + 2
        for ln in wrap(d, txt, 27, 1100):
            d.text((600, yy), ln, font=font(27), fill=(240, 242, 248, int(240 * aa)))
            yy += 34
    tag(d, local, "NO PROBADO")
    source_line(d, local, "Esta secuencia reproduce una tesis que circula en redes; el film no la sostiene.")


def ch6(t, d, a):   # los indicios
    local = t - a
    card(d, CARD_X, 176, 740, 190, "16-17 DE SEPTIEMBRE",
         ["Israel y Marruecos elevan sus misiones a embajadas en Nueva York, con EE. UU. de testigo.",
          "Reafirman la soberanía marroquí sobre el Sáhara."],
         local, 4.0, 18.0, accent=(230, 180, 110))
    card(d, CARD_X, 386, 740, 160, "DEFENSA",
         ["Barak MX: 430 M€, desplegado en el Sáhara. Dos satélites Ofek 13."],
         local, 16.0, 29.0, accent=(150, 190, 210))
    card(d, CARD_X, 566, 740, 160, "EL ANÁLISIS",
         ["Ynet: Israel preparaba el terreno para respaldar las tesis marroquíes sobre Ceuta y Melilla."],
         local, 27.0, 38.0, accent=(190, 180, 220))
    a_b = seg(local, 36.0, 36.8)
    if a_b > 0.01:
        x0, y0, w0 = 96, 700, 440
        d.rounded_rectangle([x0, y0, x0 + w0, y0 + 250], radius=14, fill=(10, 12, 18, int(205 * a_b)),
                            outline=(110, 160, 130, int(170 * a_b)))
        d.text((x0 + 24, y0 + 18), "LO QUE HAY", font=font(21, "mono"), fill=(150, 200, 170, int(230 * a_b)))
        for i, ln in enumerate(["Móvil: un Gobierno hostil a Israel.",
                                "Calendario: embajadas en plena crisis.",
                                "Dinero: 430 M€ de defensa."]):
            d.text((x0 + 24, y0 + 60 + i * 34), "· " + ln, font=font(19),
                   fill=(218, 224, 236, int(228 * a_b)))
    a_c = seg(local, 40.0, 40.8)
    if a_c > 0.01:
        x0, y0, w0 = 570, 700, 470
        d.rounded_rectangle([x0, y0, x0 + w0, y0 + 250], radius=14, fill=(10, 12, 18, int(205 * a_c)),
                            outline=(200, 120, 110, int(180 * a_c)))
        d.text((x0 + 24, y0 + 18), "LO QUE FALTA", font=font(21, "mono"), fill=(226, 130, 120, int(235 * a_c)))
        d.text((x0 + 24, y0 + 54), "LA PRUEBA", font=font(64, "condb"), fill=(226, 120, 110, int(235 * a_c)))
        d.text((x0 + 24, y0 + 140), "Ningún informe oficial la sostiene,", font=font(19),
               fill=(218, 224, 236, int(228 * a_c)))
        d.text((x0 + 24, y0 + 168), "ni español, ni europeo, ni aliado.", font=font(19),
               fill=(218, 224, 236, int(228 * a_c)))
        d.text((x0 + 24, y0 + 196), "AP y ABC la llaman teoría conspirativa.", font=font(19),
               fill=(218, 224, 236, int(228 * a_c)))
    tag(d, local, "NO PROBADO")
    source_line(d, local, "Fuentes: El País · El Mundo · RTVE (17 sep 2026) · Ynet · AP · ABC")


def ch7(t, d, a):   # la prueba, seis hipótesis
    local = t - a
    rows = [("H1", "Coerción por omisión: Marruecos permitió, no contuvo", "B+", (150, 200, 170)),
            ("H2", "Pulso por el Sáhara: Argelia y Marruecos miden fuerzas", "B", (150, 190, 210)),
            ("H3", "Eje israelí: móvil y calendario, cero pruebas", "C", (226, 150, 120)),
            ("H4", "Bulo y negligencia: piezas probadas, relato incompleto", "A/C", (190, 200, 150)),
            ("H5", "Mano rusa: aprovechar no es organizar", "C/D", (200, 160, 170)),
            ("H6", "Estado desbordado: la hipótesis sin villano", "B", (190, 190, 210))]
    for i, (code, txt, nota, col) in enumerate(rows):
        t0 = 4.0 + i * 4.2
        aa = seg(local, t0, t0 + 0.5)
        if aa <= 0.01:
            continue
        y = 210 + i * 92
        act = 1.0 - 0.30 * max(0.0, min(1.0, (local - t0 - 11.0) / 3.0))
        d.rounded_rectangle([96, y - 10, 1040, y + 66], radius=12, fill=(9, 11, 16, int(205 * aa * act)))
        d.rectangle([96, y - 10, 102, y + 66], fill=col + (int(230 * aa),))
        d.text((126, y + 3), code, font=font(32, "bold"), fill=col + (int(245 * aa),))
        d.text((198, y + 8), txt, font=font(24), fill=(234, 238, 248, int(240 * aa * act)))
        grade_badge(d, 962, y + 1, nota, col=col, fs=36)
    card(d, CARD_X, 200, 700, 210, "LA SÍNTESIS DEL INFORME",
         ["H1 + H4 + H6 explican el hecho sin necesidad de un titiritero.",
          "H3 explica a quién le sirvió. Son dos preguntas distintas."],
         local, 28.0, 46.0, accent=(232, 180, 90))
    tag(d, local, "INTERPRETACIÓN")
    source_line(d, local, "Graduación propia a partir de ANALISIS.md; no es una escala oficial.")


def ch8(t, d, a):   # las urnas
    local = t - a
    counter(d, 96, 230, 79.52, local, 3.6, 8.0, size=108, fmt="{:.2f}", suffix=" %")
    d.text((100, 360), "participación · récord desde 1982", font=font(23),
           fill=(196, 202, 216, int(232 * seg(local, 4.0, 5.0))))
    card_bg(d, 84, 404, 836, 306, seg(local, 7.4, 8.4))
    bar_chart(d, 96, 430, 760, 270, [
        ("PP", 9203551, (120, 160, 210), "32,53 % · 132 escaños"),
        ("PSOE", 8168941, (210, 120, 120), "28,87 % · 116 escaños"),
        ("VOX", 4555225, (150, 190, 160), "16,10 % · 52 escaños"),
        ("Sumar", 1434767, (190, 160, 210), "5,07 % · 10 escaños"),
        ("SALF", 462618, (200, 180, 140), "1,63 % · 0 escaños"),
    ], local, 8.0, 26.0, fs=21)
    a_s = seg(local, 24.0, 24.6)
    if a_s > 0.01:
        x0, y0 = CARD_X + 20, 260
        d.text((x0, y0 - 40), "CONGRESO · 350 ESCAÑOS", font=font(18, "mono"),
               fill=(160, 166, 182, int(220 * a_s)))
        seats = [(132, (120, 160, 210)), (116, (210, 120, 120)), (52, (150, 190, 160)),
                 (11, (200, 170, 120)), (10, (190, 160, 210)), (7, (140, 200, 190)),
                 (5, (180, 200, 220)), (17, (140, 144, 156))]
        idx = 0
        for n, col in seats:
            for _ in range(int(n * ease(seg(local, 24.0, 29.0)))):
                xx = x0 + (idx % 30) * 21
                yy = y0 + (idx // 30) * 22
                d.ellipse([xx, yy, xx + 15, yy + 15], fill=col + (int(232 * a_s),))
                idx += 1
        d.text((x0, y0 + 22 * 11 + 18), "mayoría absoluta: 176", font=font(21, "mono"),
               fill=(232, 180, 90, int(235 * a_s)))
        d.text((x0, y0 + 22 * 11 + 50), "PP + Vox + UPN = 186", font=font(21, "mono"),
               fill=(150, 200, 170, int(235 * a_s)))
    tag(d, local, "HECHO")
    source_line(d, local, "Fuente: Ministerio del Interior vía RTVE / Europa Press (99,99 % escrutado)")


def ch9(t, d, a):   # los números
    local = t - a
    a1 = seg(local, 3.0, 3.6)
    if a1 > 0.01:
        card_bg(d, 84, 200, 760, 420, seg(local, 3.0, 3.8))
        d.line([620, 272, 620, 272 + 6 * 62 - 6], fill=(76, 82, 98, int(220 * a1)), width=2)
        d.text((96, 230), "VAR. ESCAÑOS VS 23J", font=font(19, "mono"),
               fill=(160, 166, 182, int(220 * a1)))
        rows = [("VOX", 19, (150, 190, 160)), ("ERC", 4, (200, 170, 120)), ("PP", -5, (120, 160, 210)),
                ("PSOE", -5, (210, 120, 120)), ("Junts", -2, (180, 200, 220)), ("Sumar", -21, (190, 160, 210))]
        for i, (n, v, c) in enumerate(rows):
            y = 280 + i * 62
            d.text((96, y), n, font=font(25, "bold"), fill=(230, 234, 244, int(235 * a1)))
            zero = 620
            ln = abs(v) * 12 * ease(seg(local, 3.4 + i * 0.15, 6.0))
            if v >= 0:
                d.rectangle([zero, y + 4, zero + ln, y + 28], fill=c + (int(230 * a1),))
            else:
                d.rectangle([zero - ln, y + 4, zero, y + 28], fill=c + (int(230 * a1),))
            d.text((zero + (ln + 12 if v >= 0 else -ln - 62), y),
                   f"{v:+d}", font=font(23, "mono"), fill=(220, 226, 238, int(240 * a1)))
    card(d, CARD_X, 200, 740, 200, "EL DETALLE QUE CASI NADIE MIRA",
         ["SALF se queda sin escaño con 462.618 votos: más que Junts (428.895) y que Compromís.",
          "De 48 candidaturas, solo 14 obtienen representación."],
         local, 12.0, 28.0, accent=(232, 180, 90))
    card(d, CARD_X, 420, 740, 220, "DE QUÉ SE HABLABA",
         ["184 escaños no salen de la crisis de Ceuta: salen de sumar.",
          "PP pierde 5 escaños y aun así gana: el suelo del PSOE cae más."],
         local, 24.0, 40.0, accent=(150, 190, 210))
    tag(d, local, "HECHO")
    source_line(d, local, "Fuente: Interior vía RTVE · tabla completa de 48 candidaturas")


def ch10(t, d, a):  # el después
    local = t - a
    card(d, CARD_X, 176, 740, 210, "QUÉ HIZO",
         ["Dimite como secretario general del PSOE.",
          "Renuncia a la presidencia de la Internacional Socialista.",
          "No recoge su acta. «Por coherencia»."],
         local, 4.0, 16.0, accent=(210, 120, 120))
    card(d, CARD_X, 406, 740, 250, "QUÉ CONSECUENCIA TIENE",
         ["Sin acta, pierde el aforamiento del artículo 71 CE; al dejar La Moncloa, el del 102.",
          "Salvo el Consejo de Estado, que le devolvería el fuero ante el Supremo.",
          "Pedraz e Ismael Moreno: causas abiertas que lo rozan. En ninguna está imputado."],
         local, 15.0, 31.0, accent=(232, 180, 90))
    a_h = seg(local, 30.0, 30.8)
    if a_h > 0.01:
        x0, y0, w0 = 96, 210, 860
        d.rounded_rectangle([x0, y0, x0 + w0, y0 + 200], radius=14, fill=(10, 12, 18, int(215 * a_h)),
                            outline=(226, 120, 110, int(170 * a_h)))
        d.text((x0 + 26, y0 + 20), "«HUIDA DEL JUEZ»", font=font(21, "mono"), fill=(226, 120, 110, int(235 * a_h)))
        d.text((x0 + 26, y0 + 58), "NO SE SOSTIENE", font=font(52, "condb"), fill=(226, 120, 110, int(242 * a_h)))
        d.text((x0 + 26, y0 + 132), "Renunciar al escaño es lo contrario de buscar refugio.",
               font=font(25), fill=(216, 222, 234, int(230 * a_h)))
    a_i = seg(local, 32.0, 32.8)
    if a_i > 0.01:
        x0, y0, w0 = 96, 442, 860
        d.rounded_rectangle([x0, y0, x0 + w0, y0 + 200], radius=14, fill=(10, 12, 18, int(215 * a_i)),
                            outline=(150, 200, 170, int(180 * a_i)))
        d.text((x0 + 26, y0 + 20), "«NO SER EL LÍDER DE LA OPOSICIÓN»", font=font(21, "mono"),
               fill=(150, 200, 170, int(235 * a_i)))
        d.text((x0 + 26, y0 + 58), "SÍ ENCAJA", font=font(52, "condb"), fill=(150, 200, 170, int(242 * a_i)))
        for i, ln in enumerate(["Peor resultado de su partido en una década.",
                                "Decisión tomada la noche del 29N."]):
            d.text((x0 + 26, y0 + 130 + i * 30), ln, font=font(23),
                   fill=(216, 222, 234, int(230 * a_i)))
    card(d, CARD_X, 690, 740, 190, "LO QUE SIGUE ABIERTO",
         ["Quién dio la orden de no contener: sin respuesta oficial.",
          "El informe del CNI, sin desclasificar. La causa de Pedraz, en instrucción."],
         local, 48.0, 63.0, accent=(150, 190, 210))
    tag(d, local, "INTERPRETACIÓN")
    source_line(d, local, "Fuentes: El Confidencial · La Sexta · El Mundo (30 nov 2026) · arts. 71 y 102 CE")


def ch11(t, d, a):  # cierre
    local = t - a
    d.rectangle([0, 0, W, H], fill=(6, 8, 12, int(150 * seg(local, 0.0, 1.0))))
    a1 = seg(local, 0.5, 1.6)
    d.text((96, 210), "LA PREGUNTA NO ES QUIÉN GANÓ.", font=font(58, "condb"),
           fill=(248, 249, 252, int(248 * a1)))
    a2 = seg(local, 2.2, 3.2)
    d.text((96, 290), "ES QUÉ SE PUEDE PROBAR.", font=font(58, "condb"),
           fill=(232, 180, 90, int(248 * a2)))
    a3 = seg(local, 5.0, 6.2)
    if a3 > 0.01:
        cols = [("HECHO", "Fuente citada en pantalla", (140, 200, 160)),
                ("INTERPRETACIÓN", "Lectura con motivación declarada", (232, 180, 90)),
                ("NO PROBADO", "Dicho como tal, no como cierto", (226, 120, 110))]
        for i, (k, v, c) in enumerate(cols):
            x = 96 + i * 560
            d.rectangle([x, 392, x + 56, 396], fill=c + (int(230 * a3),))
            d.text((x, 406), k, font=font(23, "bold"), fill=c + (int(240 * a3),))
            d.text((x, 438), v, font=font(18), fill=(186, 192, 206, int(225 * a3)))
    a5 = seg(local, 8.4, 9.6)
    if a5 > 0.01:
        d.rectangle([96, 512, 1180, 514], fill=(70, 76, 92, int(150 * a5)))
        d.text((96, 534), "¿PARTE 2?", font=font(32, "condb"), fill=(232, 180, 90, int(245 * a5)))
        d.text((340, 534), "¿EN QUÉ ME EQUIVOCO?", font=font(32, "condb"), fill=(226, 120, 110, int(245 * a5)))
        d.text((860, 534), "¿QUÉ FALTA?", font=font(32, "condb"), fill=(140, 200, 160, int(245 * a5)))
        d.text((96, 592), "Déjalo en los comentarios. Las correcciones con fuente se leen todas, y algunas",
               font=font(22), fill=(206, 212, 226, int(232 * a5)))
        d.text((96, 622), "acaban en el capítulo siguiente.", font=font(22),
               fill=(206, 212, 226, int(232 * a5)))
    a4 = seg(local, 12.6, 13.8)
    if a4 > 0.01:
        for i, ln in enumerate([
                "Fuentes: RTVE · El País · El Mundo · El Confidencial · La Sexta · ABC · EFE · AP · infodefensa",
                "Informes: CNI (11 nov 2026) · Policía Nacional (13 nov 2026) · STS 814/2026 · Interior (29N)",
                "Mapa: maqueta esquemática declarada, no es un plano · Personajes: genéricos y ficticios"]):
            d.text((96, H - 168 + i * 30), ln, font=font(16, "mono"), fill=(132, 138, 154, int(215 * a4)))


DRAW = {1: ch1, 2: ch2, 3: ch3, 4: ch4, 5: ch5, 6: ch6,
        7: ch7, 8: ch8, 9: ch9, 10: ch10, 11: ch11}

# ═══════════════════════════════════════════════════ montaje
# Planos por capítulo: (fracción del capítulo, cámara). Dan el cambio de escena.
# Planos por capítulo: (fracción, az, el, relleno, cx, cy). El encuadre se calcula con autofit.
SHOTS_BY_CH = {
    1: [(0.00, 3.06, 0.62, 0.54, 0.34, 0.52), (0.36, 2.86, 0.50, 0.42, 0.40, 0.50),
        (0.70, 3.06, 0.80, 0.50, 0.36, 0.50)],
    2: [(0.00, 3.06, 1.12, 0.46, 0.34, 0.55), (0.32, 3.02, 0.52, 0.44, 0.36, 0.56),
        (0.68, 3.16, 0.48, 0.40, 0.34, 0.58)],
    3: [(0.00, 3.16, 0.50, 0.44, 0.36, 0.58), (0.30, 3.16, 0.44, 0.36, 0.40, 0.56),
        (0.62, 3.40, 0.34, 0.46, 0.38, 0.52), (0.82, 3.06, 0.62, 0.46, 0.38, 0.54)],
    4: [(0.00, 3.06, 0.78, 0.34, 0.28, 0.55), (0.46, 3.10, 0.46, 0.28, 0.26, 0.56)],
    5: [(0.00, 3.40, 0.32, 0.52, 0.42, 0.34), (0.36, 3.02, 0.52, 0.44, 0.40, 0.36),
        (0.68, 3.02, 0.50, 0.36, 0.44, 0.34)],
    6: [(0.00, 3.06, 0.78, 0.30, 0.30, 0.30), (0.34, 3.10, 0.50, 0.30, 0.32, 0.28),
        (0.64, 3.06, 0.62, 0.26, 0.34, 0.26)],
    7: [(0.00, 3.06, 0.72, 0.26, 0.46, 0.60), (0.36, 3.06, 0.76, 0.24, 0.46, 0.58),
        (0.68, 3.06, 0.68, 0.28, 0.50, 0.62)],
    8: [(0.00, 3.06, 0.72, 0.22, 0.44, 0.62), (0.42, 3.06, 0.74, 0.20, 0.46, 0.62)],
    9: [(0.00, 3.06, 0.72, 0.22, 0.40, 0.62), (0.48, 3.06, 0.70, 0.20, 0.44, 0.60)],
    10: [(0.00, 3.02, 0.50, 0.36, 0.32, 0.50), (0.32, 3.06, 0.62, 0.34, 0.30, 0.48),
         (0.64, 3.06, 0.80, 0.26, 0.28, 0.50)],
    11: [(0.00, 3.06, 0.62, 0.60, 0.50, 0.52)],
}


def shot_cam(az, el, fill, cx, cy):
    return E.autofit(dict(az=az, el=el, scale=1.0, tx=0.0, tz=0.0, cx=cx, cy=cy),
                     fill_w=fill, fill_h=fill * 0.82, cx=cx, cy=cy)


OPEN = 6.0          # cabecera sin voz
GAP = 0.9           # respiro entre capítulos
TAIL_PAD = 2.6      # aire al final de cada capítulo


def build_scenes():
    """Devuelve (SCENES, CH_INFO, DUR). CH_INFO: [(n, code, title, sub, start, end, vo)]"""
    dur = VO_DUR
    t = OPEN
    scenes, info = [], []
    for i, (code, title, sub, vokey) in enumerate(CHAPTERS, start=1):
        d = dur[vokey] + 3.4 + TAIL_PAD
        ch_start, ch_end = t, t + d
        info.append((i, code, title, sub, ch_start, ch_end, vokey))
        shots = SHOTS_BY_CH[i]
        cams = [shot_cam(*s[1:]) for s in shots]
        for j, s in enumerate(shots):
            s0 = ch_start + s[0] * d
            s1 = ch_start + (shots[j + 1][0] * d if j + 1 < len(shots) else d)
            nxt = cams[j + 1] if j + 1 < len(cams) else cams[j]
            scenes.append(dict(id=f"c{i}_{j}", t0=s0, t1=s1, ch=i, ch_start=ch_start,
                               cam0=cams[j], cam1=nxt))
        t = ch_end + GAP
    # cierre
    close_d = 20.0
    c11 = shot_cam(*SHOTS_BY_CH[11][0][1:])
    c11b = dict(c11, az=c11["az"] + 0.12, scale=c11["scale"] * 0.92)
    scenes.append(dict(id="close", t0=t, t1=t + close_d, ch=11, ch_start=t, cam0=c11, cam1=c11b))
    info.append((11, "", "", "", t, t + close_d, "close"))
    t += close_d
    return scenes, info, round(t, 2)


SCENES, CH_INFO, DUR = build_scenes()


def scene_at(t):
    for sc in SCENES:
        if sc["t0"] <= t < sc["t1"]:
            return sc
    return SCENES[-1]


def chapter_at(t):
    for row in CH_INFO:
        if row[4] <= t < row[5]:
            return row
    return CH_INFO[-1]


def _light_for(ch, local):
    """Luz proyectada sobre la maqueta: una franja que barre la costa en el capítulo 3."""
    if ch != 3:
        return None
    Wd = E.WORLD
    N = Wd["N"]
    x0 = 0.10 + 0.75 * ease(seg(local, 4.0, 26.0))
    inten = np.exp(-(((Wd["X"] / N) - x0) ** 2) / 0.006) * (0.55 + 0.45 * np.sin(local * 1.7))
    inten = np.where(Wd["land"], inten, inten * 0.35)
    return (0.85, 0.88, 1.0), inten



def _template(t, local, d):
    """Ficha del capítulo (arriba a la izquierda) y personaje que lo conduce."""
    row = chapter_at(t)
    if row[0] > 10:
        return
    code, title = row[1], row[2]
    col = CAST.get(row[0])
    # (la cabecera del capítulo la pinta 'chapter_bug' en la esquina)
    # personaje + rótulo
    if col:
        who, gag, gx, gy, sz = col
        character(OV, who, gx, gy, sz, t, mood="talk" if row[0] in (5, 6, 7, 10) else "idle")
        gw = d.textlength(gag, font=font(15, "mono"))
        ly = gy + sz * 0.50
        d.rounded_rectangle([gx - gw / 2 - 12, ly, gx + gw / 2 + 12, ly + 28], radius=7,
                            fill=(8, 10, 14, 190))
        d.text((gx - gw / 2, ly + 5), gag, font=font(15, "mono"), fill=(196, 202, 216, 235))
    # etiqueta de honestidad del capítulo
    kind = {1: "HECHO", 2: "HECHO", 3: "HECHO", 4: "HECHO", 5: "NO PROBADO",
            6: "NO PROBADO", 7: "INTERPRETACIÓN", 8: "HECHO", 9: "HECHO", 10: "INTERPRETACIÓN"}[row[0]]
    cc = {"HECHO": (140, 200, 160), "INTERPRETACIÓN": (232, 180, 90), "NO PROBADO": (226, 120, 110)}[kind]
    tw = d.textlength(kind, font=font(16, "mono"))
    d.rectangle([W - 64 - tw - 24, 52, W - 64, 82], outline=cc + (140,))
    d.text((W - 64 - tw - 12, 58), kind, font=font(16, "mono"), fill=cc + (235,))


OV = None


TIME = [0.0]
CUR_CAM = [WIDE]


_SPLAT_CACHE = {}


def _quant(cam):
    """La maqueta se recalcula por pasos de cámara, no por fotograma: 5x más rápido."""
    q = dict(cam)
    q["az"] = round(cam["az"] / 0.005) * 0.005
    q["el"] = round(cam["el"] / 0.005) * 0.005
    q["scale"] = round(cam["scale"] / 0.006) * 0.006
    q["cx"] = round(cam["cx"] / 0.004) * 0.004
    q["cy"] = round(cam["cy"] / 0.004) * 0.004
    return q


def _splat_cached(cam, light_key, light_fn):
    cam = _quant(cam)
    key = (cam["az"], cam["el"], cam["scale"], cam["cx"], cam["cy"], light_key)
    hit = _SPLAT_CACHE.get(key)
    if hit is not None:
        return hit
    rgb, _ = splat(cam, light=light_fn() if light_fn else None)
    if len(_SPLAT_CACHE) > 14:
        _SPLAT_CACHE.clear()
    _SPLAT_CACHE[key] = rgb
    return rgb


def render_frame(t):
    TIME[0] = t
    sc = scene_at(t)
    k = seg(t, sc["t0"], sc["t1"])
    cam = lerp_cam(sc["cam0"], sc["cam1"], k)
    # deriva lenta dentro del plano: la maqueta nunca está quieta
    cam["az"] += math.sin(t * 0.11) * 0.05
    cam["el"] += math.sin(t * 0.09 + 1.0) * 0.012
    CUR_CAM[0] = cam
    lk = (sc["ch"], round((t - sc["ch_start"]) * 2) / 2) if sc["ch"] == 3 else (sc["ch"], 0)
    rgb = _splat_cached(cam, lk, (lambda: _light_for(sc["ch"], t - sc["ch_start"])))
    if sc["ch"] in (7, 8, 9):
        rgb = rgb * 0.62
    pic = Image.fromarray((rgb * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC).convert("RGBA")

    global OV
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    OV = ov
    d = ImageDraw.Draw(ov)
    local = t - sc["ch_start"]
    _template(t, local, d)
    fn = DRAW.get(sc["ch"])
    if fn:
        fn(local, d, 0.0)

    # cabecera con el número de capítulo
    row = chapter_at(t)
    if row[0] <= 10:
        ch_a = seg(t, row[4], row[4] + 0.6) * (1 - 0.0)
        chapter_bug(d, t, (row[1], row[2]), a=ch_a)

    # subtítulo de la narración
    vo = row[6]
    if vo in VO_DUR and vo != "close":
        start = row[4] + 3.4
        end = start + VO_DUR[vo]
        if start - 0.2 <= t <= end + 0.3:
            sa = seg(t, start - 0.2, start + 0.2) * (1 - seg(t, end, end + 0.3))
            txt = open(os.path.join(HERE, "v3", "vo", vo + ".txt"), encoding="utf-8").read().strip()
            segs = _caption_chunks(txt, 8.0)
            rel = (t - start) / max(0.001, end - start)
            idx = min(len(segs) - 1, int(rel * len(segs)))
            subtitle(d, t, segs[idx], a_all=sa)

    pic.alpha_composite(ov)

    # transición: micro-corte al cambiar de plano y flash en el cambio de capítulo
    for sc2 in SCENES:
        if abs(t - sc2["t0"]) < 0.10 and sc2["id"] != SCENES[0]["id"]:
            f = 1 - abs(t - sc2["t0"]) / 0.10
            pic = Image.blend(pic.convert("RGB"), Image.new("RGB", (W, H), (6, 8, 12)), 0.35 * f).convert("RGBA")
    arr = np.asarray(pic.convert("RGB"), np.float32) / 255.0
    rng = np.random.default_rng(int(t * 977) % 99991)
    arr += (rng.random((H, W, 1), dtype=np.float32) - 0.5) * 0.026
    return Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8))


def _caption_chunks(txt, per):
    """Parte la narración en trozos legibles de subtítulo, sin cortar palabras."""
    words = txt.split()
    n = max(4, int(math.ceil(len(words) / max(1, len(words) // per))))
    size = max(1, int(math.ceil(len(words) / n)))
    return [" ".join(words[i:i + size]) for i in range(0, len(words), size)]


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "still":
        for a in sys.argv[2:]:
            tt = float(a)
            render_frame(tt).save(os.path.join(HERE, "v3", f"s{tt:06.1f}.jpg"), quality=92)
            print("still", tt)
    else:
        print("DUR", DUR, "escenas", len(SCENES))
        for row in CH_INFO:
            print(row[1], row[2], round(row[4], 1), round(row[5], 1))
