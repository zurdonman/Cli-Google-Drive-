#!/usr/bin/env python3
"""
CEUTA: EL EXPEDIENTE — renderizador 3D nativo (estilo white-model / Projection-Mapped Model).

Por qué en Python y no en la página `render(t)` de la librería: aquí no hay GPU ni navegador
headless, así que se implementa el mismo lenguaje visual (maqueta blanca + datos proyectados
como luz) con voxel-splatting en numpy. La página three.js portada va en index.html.

Contrato equivalente al de la librería:
    DUR                 duración en segundos
    render(t) -> frame  frame RGB 1920x1080 determinista (basta el tiempo t)
"""
import json, os, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 24
W, H = 1920, 1080            # lienzo final
W3, H3 = 960, 540            # lienzo 3D interno (se reescala: macro con foco corto)

# ---------------------------------------------------------------- utilidades
def load_dur():
    d = json.load(open(os.path.join(HERE, "dur.json"), encoding="utf-8"))
    return {x["id"]: x for x in d}

DUR_JSON = load_dur()
DUR = round(DUR_JSON["l9"]["t1"] + 9.0, 2)          # ~77.3 s: cola para el cierre


def ease(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def seg(t, a, b):
    if b <= a:
        return 1.0 if t >= b else 0.0
    return float(np.clip((t - a) / (b - a), 0.0, 1.0))


def hash01(*args):
    h = 2166136261
    for a in args:
        h = (h ^ int(a * 7919) & 0xFFFFFFFF) * 16777619 & 0xFFFFFFFF
    return (h % 10000) / 10000.0


# ---------------------------------------------------------------- el mundo
def build_world(N=192, seed=11):
    """Maqueta ESQUEMÁTICA declarada: península, istmo, puerto y espigón del Tarajal.
    No reproduce la geometría real de Ceuta (el film lo dice en pantalla)."""
    rng = np.random.default_rng(seed)
    from PIL import ImageDraw

    # silueta aproximada: península al norte, cuerpo central, istmo al suroeste
    poly = [(0.62, 0.08), (0.71, 0.15), (0.68, 0.25), (0.60, 0.30), (0.53, 0.34),
            (0.47, 0.30), (0.41, 0.35), (0.35, 0.44), (0.27, 0.52), (0.19, 0.60),
            (0.13, 0.66), (0.09, 0.73), (0.16, 0.79), (0.27, 0.75), (0.36, 0.69),
            (0.46, 0.63), (0.57, 0.57), (0.67, 0.53), (0.75, 0.45), (0.79, 0.34),
            (0.75, 0.23), (0.68, 0.16)]
    m = Image.new("L", (N, N), 0)
    dm = ImageDraw.Draw(m)
    dm.polygon([(x * (N - 1), z * (N - 1)) for x, z in poly], fill=255)
    land = np.asarray(m) > 127

    X, Z = np.meshgrid(np.arange(N, dtype=np.float64), np.arange(N, dtype=np.float64), indexing="ij")

    # manzanas: rejilla con calles de 1 celda
    block = ((X.astype(int) % 4) < 3) & ((Z.astype(int) % 4) < 3)
    build = land & block
    n1 = rng.random((N, N))
    h = np.zeros((N, N), np.float64)
    base = 1 + np.floor(n1 * 3)                     # manzanas: 1-3 plantas
    core = (np.hypot((X / N) - 0.45, (Z / N) - 0.45) < 0.20) & land
    h = np.where(land, 1.0, 0.0)                    # losa urbana continua
    h = np.where(build, 1 + base, h)
    h = np.where(build & core, 3 + np.floor(n1 * 5), h)      # centro denso
    towers = build & core & (rng.random((N, N)) > 0.975)
    h = np.where(towers, 11 + np.floor(n1 * 9), h)

    # espigón del Tarajal: línea baja que entra en el agua desde el istmo
    bw = np.zeros((N, N), bool)
    for i in range(int(N * 0.10), int(N * 0.26)):
        j = int(N * 0.86 + 5 * math.sin(i * 0.5))
        if 0 <= j < N - 1:
            bw[i, j] = True
            bw[i, j + 1] = True
    h = np.where(bw, 1.0, h)

    old = ((X / N) < 0.30) & ((Z / N) > 0.52) & land          # casco antiguo
    port = ((X / N) > 0.52) & ((Z / N) > 0.42) & ((Z / N) < 0.60) & land
    near_bw = np.zeros((N, N), bool)
    ii, jj = np.nonzero(bw)
    for a_, b_ in zip(ii, jj):
        near_bw[max(0, a_ - 4):a_ + 5, max(0, b_ - 4):b_ + 5] = True

    # peana: losa blanca bajo todo el modelo
    slab = np.zeros((N, N), bool)
    ys, xs = np.nonzero(land | bw)
    y0, y1, x0, x1 = ys.min() - 5, ys.max() + 5, xs.min() - 5, xs.max() + 5
    slab[max(0, y0):min(N, y1), max(0, x0):min(N, x1)] = True

    return dict(N=N, X=X, Z=Z, land=land, h=h, bw=bw, old=old, port=port,
                near_bw=near_bw, slab=slab, cell=1.0, rng=rng)


WORLD = build_world()

# ---------------------------------------------------------------- cámara por secuencia
# (t0, t1, azimut, elevación, escala, objetivo x, z)  — azimut en radianes
SHOTS = [
    (0.0, 6.0, -0.35, 0.95, 3.10, 0.0, 0.0),
    (6.0, 14.0, -0.15, 0.88, 2.95, -2.0, 2.0),
    (14.0, 21.5, -0.55, 0.80, 4.20, 8.0, 16.0),
    (21.5, 31.0, -0.25, 1.05, 3.30, 0.0, 0.0),
    (31.0, 40.5, -0.05, 0.92, 3.15, 0.0, 0.0),
    (40.5, 45.5, -0.45, 1.10, 4.40, 10.0, 20.0),
    (45.5, 54.0, -0.20, 0.98, 3.05, -1.0, 1.0),
    (54.0, 63.5, -0.50, 0.85, 3.20, 0.0, 0.0),
    (63.5, DUR, -0.30, 0.96, 2.95, 0.0, 0.0),
]


def camera(t):
    for i, (a, b, az, el, sc, tx, tz) in enumerate(SHOTS):
        if a <= t < b or i == len(SHOTS) - 1:
            p = seg(t, a, b)
            e = ease(p)
            # deriva lenta dentro del plano
            az2 = az + 0.10 * e
            el2 = el - 0.05 * e
            sc2 = sc * (1.0 + 0.07 * e)
            if i + 1 < len(SHOTS):
                na = SHOTS[i + 1]
                k = ease(seg(t, b - 0.9, b))          # empalme suave con el siguiente
                az2 = az2 + k * (na[2] - az2) * 0.55
                el2 = el2 + k * (na[3] - el2) * 0.55
                sc2 = sc2 + k * (na[4] - sc2) * 0.55
            return az2, el2, sc2, tx, tz
    return SHOTS[-1][2], SHOTS[-1][3], SHOTS[-1][4], SHOTS[-1][5], SHOTS[-1][6]


# ---------------------------------------------------------------- capa de datos (luz)
LAYERS = [
    ("01", "GEOGRAFÍA", "AZ", 0.0),
    ("02", "EL DÍA", "AZ", 6.0),
    ("03", "LA SENTENCIA", "AZ", 14.0),
    ("04", "LOS RELATOS", "AZ", 21.5),
    ("05", "LAS HIPÓTESIS", "AZ", 31.0),
    ("06", "LA PRUEBA", "AZ", 40.5),
    ("07", "A QUIÉN CONVIENE", "AZ", 45.5),
    ("08", "EL DESPUÉS", "AZ", 54.0),
    ("09", "CIERRE", "AZ", 63.5),
]

C_AMBER = np.array([1.00, 0.62, 0.18], np.float32)
C_COOL = np.array([0.35, 0.62, 1.00], np.float32)
C_WHITE = np.array([0.95, 0.96, 1.00], np.float32)
C_RED = np.array([1.00, 0.34, 0.28], np.float32)
C_VIOLET = np.array([0.62, 0.45, 1.00], np.float32)
C_TEAL = np.array([0.20, 0.85, 0.78], np.float32)


def layer_light(t):
    """Devuelve (colors NxNx3, intensity NxN, projector pos) para el instante t."""
    Wd = WORLD
    N = Wd["N"]
    X, Z, h = Wd["X"], Wd["Z"], Wd["h"]
    col = np.zeros((N, N, 3), np.float32)
    inten = np.zeros((N, N), np.float32)
    proj = np.array([-0.9, 2.2, -0.7], np.float32)   # posición del proyector (normalizada)

    # --- 01 geografía: apenas un contorno frío
    if t < 6.5:
        k = ease(seg(t, 0.6, 4.0)) * (1.0 - 0.55 * ease(seg(t, 5.2, 6.5)))
        col += C_COOL * (0.9)
        inten += np.where(Wd["land"], 0.16 * k, 0.05 * k)

    # --- 02 el día: una marea cálida que sube por el modelo
    if 5.5 <= t < 15.0:
        k = seg(t, 5.8, 7.2) * (1 - seg(t, 13.6, 14.6))
        level = 0.25 + 0.75 * ease(seg(t, 6.4, 12.6))
        flood = np.clip((level * 22.0 - h) / 6.0, 0.0, 1.0)
        wave = 0.55 + 0.45 * np.sin(np.hypot(X - (N / 2 - 4), Z - (N / 2 + 6)) * 0.55 - t * 2.6)
        col += C_AMBER
        inten += k * flood * (0.55 + 0.45 * wave) * 1.25

    # --- 03 la sentencia: haz fino que barre el espigón
    if 14.5 <= t < 22.4:
        k = seg(t, 14.7, 15.6) * (1 - seg(t, 21.2, 22.2))
        sweep = ease(seg(t, 15.4, 20.4))
        m = Wd["near_bw"].astype(np.float32)
        beam = np.clip(1.0 - np.abs((X / N) - sweep * 1.1) * 6.0, 0, 1)
        col += C_WHITE
        inten += k * (m * 0.35 + m * beam * 1.5)
        col += C_COOL * 0.35
        inten += k * 0.10 * Wd["land"]

    # --- 04 los relatos: tres haces que se cruzan
    if 21.6 <= t < 31.4:
        k = seg(t, 21.8, 23.2) * (1 - seg(t, 30.2, 31.2))
        s1 = 1 - seg(t, 23.4, 24.2); s2 = seg(t, 23.4, 24.2) * (1 - seg(t, 26.6, 27.4)); s3 = seg(t, 26.6, 27.4)
        gov = Wd["old"].astype(np.float32)
        cni = np.clip(1 - np.abs(h - 2) / 3.0, 0, 1)
        pol = Wd["port"].astype(np.float32)
        col += C_RED * (gov[..., None] * (0.30 + 0.7 * s1)) \
             + C_COOL * (cni[..., None] * (0.25 + 0.7 * s2)) \
             + C_AMBER * (pol[..., None] * (0.25 + 0.8 * s3))
        inten += k * (gov * (0.35 + 0.9 * s1) + cni * 0.55 * (0.3 + s2) + pol * (0.3 + 0.9 * s3))

    # --- 05 las hipótesis: una explicación a la vez, el mismo modelo, otra luz
    if 31.0 <= t < 41.6:
        k = seg(t, 31.2, 32.4) * (1 - seg(t, 40.6, 41.4))
        cols = [C_AMBER, C_TEAL, C_VIOLET, C_COOL, C_RED]
        ph = (t - 31.6) / 1.75
        i = int(np.clip(np.floor(ph), 0, 4))
        local = ph - i
        fade = 1.0 - 0.55 * abs(2 * local - 1)          # respira entre hipótesis
        amp = 0.55 + 0.45 * fade
        if i == 2:                                      # H3 (Israel): intermitente
            flick = 0.5 + 0.5 * math.sin(t * 19.0) * math.sin(t * 6.1)
            amp *= 0.25 + 0.95 * max(0.0, flick)
        c = cols[i]
        col += c * 0.95
        inten += k * amp * (0.30 + 0.55 * Wd["land"].astype(np.float32) + 0.35 * Wd["h"] / 14.0)

    # --- 06 la prueba que no hay: casi todo apagado
    if 40.6 <= t < 46.4:
        k = seg(t, 40.8, 41.8) * (1 - seg(t, 45.4, 46.2))
        spot = Wd["bw"].astype(np.float32)
        col += C_WHITE * 0.5
        inten += k * (0.05 * Wd["land"] + spot * 0.55)

    # --- 07 intereses: luz neutra y funcional
    if 45.6 <= t < 54.6:
        k = seg(t, 45.8, 46.8) * (1 - seg(t, 53.6, 54.4))
        col += C_WHITE * 0.85
        inten += k * (0.12 * Wd["land"] + 0.5 * Wd["core"] if False else k * (0.13 * Wd["land"]))
        col += C_COOL * 0.25

    # --- 08 el después: una luz nueva, fría y direccional
    if 53.8 <= t < 64.6:
        k = seg(t, 54.0, 55.0) * (1 - seg(t, 63.6, 64.4))
        sweep = ease(seg(t, 55.0, 60.0))
        band = np.clip(1.0 - np.abs((Z / N) - (0.15 + 0.8 * sweep)) * 4.0, 0, 1)
        col += C_COOL
        inten += k * (0.10 * Wd["land"] + band * 0.9 * Wd["land"])

    # --- 09 cierre: amanecer lento
    if t >= 63.4:
        k = ease(seg(t, 63.6, 68.0)) * (1.0 - 0.55 * ease(seg(t, 68.2, 70.5)))
        col += C_WHITE
        inten += k * (0.30 * Wd["land"] + 0.22 * Wd["h"] / 20.0)

    return col, inten, proj


# ---------------------------------------------------------------- splatting
def scene_center(t):
    """x del centro del modelo en el lienzo 3D (0-1): deja sitio al panel cuando lo hay."""
    if 45.5 <= t < 63.6:
        return 0.34
    if t >= 63.6:
        return 0.50
    return 0.60


def render_3d(t):
    Wd = WORLD
    N = Wd["N"]
    X, Z, hh, land = Wd["X"], Wd["Z"], Wd["h"], Wd["land"]
    az, el, scale, tx, tz = camera(t)

    # mundo centrado, en celdas
    Px = (X - N / 2.0) - tx
    Pz = (Z - N / 2.0) - tz

    # base de cámara: mira al origen desde az/el
    camdir = np.array([math.sin(az) * math.cos(el), math.sin(el), math.cos(az) * math.cos(el)])
    fwd = -camdir
    right = np.cross(np.array([0.0, 1.0, 0.0]), fwd); right /= np.linalg.norm(right) + 1e-9
    up = np.cross(fwd, right)

    u = Px * right[0] + Pz * right[2]
    v0 = Px * up[0] + Pz * up[2]
    d0 = Px * camdir[0] + Pz * camdir[2]

    step_h = 0.62
    col, inten, proj = layer_light(t)
    inten = np.clip(inten, 0, 1.0) * 0.52

    scr_h = np.full((H3, W3), -1e9, np.float32)
    scr_depth = np.full((H3, W3), -1e9, np.float32)
    scr_col = np.zeros((H3, W3, 3), np.float32)
    scr_int = np.zeros((H3, W3), np.float32)
    scr_land = np.zeros((H3, W3), bool)
    scr_top = np.zeros((H3, W3), bool)

    # peana (k = -1): losa blanca
    slab = Wd["slab"]
    hmax = int(hh.max())
    UR, VR = u.ravel(), v0.ravel()
    DR, LR = d0.ravel(), land.ravel()
    CR, IR = col.reshape(-1, 3), inten.ravel()

    for k in range(-1, hmax + 1):
        if k < 0:
            mask = slab.ravel()
        else:
            mask = (hh >= k).ravel()
        idx = np.flatnonzero(mask)
        if idx.size == 0:
            continue
        vx = UR[idx] * scale + W3 * scene_center(t)
        vy = -(VR[idx] + k * step_h * up[1]) * scale + H3 / 2.0
        ix = np.round(vx).astype(np.int32)
        iy = np.round(vy).astype(np.int32)
        ok = (ix > 1) & (ix < W3 - 2) & (iy > 1) & (iy < H3 - 2)
        idx, ix, iy = idx[ok], ix[ok], iy[ok]
        if idx.size == 0:
            continue
        d = (DR[idx] + k * 0.02).astype(np.float32)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                px, py = ix + dx, iy + dy
                sel = d >= scr_depth[py, px]
                if not sel.any():
                    continue
                pys, pxs, ds = py[sel], px[sel], d[sel]
                si = idx[sel]
                scr_depth[pys, pxs] = ds
                scr_h[pys, pxs] = k * step_h
                if k < 0:
                    scr_col[pys, pxs] = (0.55, 0.56, 0.60)
                    scr_int[pys, pxs] = 0.0
                else:
                    scr_col[pys, pxs] = CR[si]
                    scr_int[pys, pxs] = IR[si]
                scr_land[pys, pxs] = LR[si]
                scr_top[pys, pxs] = (k == 0) | (hh.ravel()[si] == k)

    filled = scr_depth > -1e8
    yh = scr_h.copy(); yh[~filled] = 0.0
    onslab = np.abs(yh) < 1e-6     # puntos a ras de peana

    # peana: una losa oscura bajo el modelo
    yy, xx = np.mgrid[0:H3, 0:W3].astype(np.float32)

    gy, gx = np.gradient(yh.astype(np.float32))
    nrm = np.stack([-gx * 1.1, -gy * 1.1, np.ones_like(gx)], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True) + 1e-6

    key = np.array([-0.40, 0.86, -0.32], np.float32); key /= np.linalg.norm(key)
    lam = np.clip((nrm * key).sum(-1), 0, 1)

    is_land = scr_land & filled
    is_water = filled & ~scr_land
    albedo = np.zeros((H3, W3, 3), np.float32)
    albedo[is_land] = (0.97, 0.97, 0.95)
    albedo[is_water] = (0.055, 0.065, 0.085)

    house = 0.52 + 0.60 * lam
    toproj = np.array([proj[0], proj[1], proj[2]], np.float32)
    toproj /= np.linalg.norm(toproj)
    pterm = np.clip((nrm * toproj).sum(-1), 0, 1)

    # fondo: sala oscura con un halo de proyector
    bg = np.zeros((H3, W3, 3), np.float32)
    bg[:] = (0.020, 0.023, 0.030)
    bg += (np.exp(-(((xx - W3 * .34) ** 2 + (yy - H3 * .22) ** 2) / (W3 * H3 * .09)))[..., None]
           * np.array([0.10, 0.105, 0.125], np.float32))

    img = np.where(filled[..., None], 0, bg)
    shade = house[..., None] * albedo
    lit = shade + scr_col * (0.38 + 0.62 * pterm)[..., None] * scr_int[..., None] * albedo * 1.55
    img = np.where(filled[..., None], lit, img)

    # degradado de peana bajo el modelo (sombra de contacto)
    contact = np.clip((yh.max() - yh) * 0.0, 0, 1)
    img *= (1.0 - 0.35 * (1.0 - filled))[..., None] * 0 + img

    img = np.clip(img, 0, 8.0)

    # profundidad -> desenfoque (foco corto)
    d = scr_depth.copy()
    dmin, dmax = d[filled].min(), d[filled].max()
    far = (d - dmin) / (dmax - dmin + 1e-6)
    far[~filled] = 1.0
    small = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    blur = np.asarray(small.filter(ImageFilter.GaussianBlur(1.9)), np.float32) / 255.0
    sharp = np.clip(img, 0, 1)
    blurmix = np.clip(1.0 - far, 0, 1) ** 1.4
    out = sharp * (1 - blurmix[..., None] * 0.72) + blur * (blurmix[..., None] * 0.72)

    # bloom
    b = np.clip(out - 0.62, 0, None)
    bimg = Image.fromarray((np.clip(b, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(7))
    out = np.clip(out + np.asarray(bimg, np.float32) / 255.0 * 1.0, 0, 1)

    # viñeta + grano
    r = np.sqrt(((xx - W3 / 2) / (W3 / 2)) ** 2 + ((yy - H3 / 2) / (H3 / 2)) ** 2)
    out *= (1.0 - 0.50 * np.clip(r - 0.34, 0, 3) ** 1.4)[..., None]
    out *= 1.22
    rng = np.random.default_rng(int(t * 977) % 99991)
    out += (rng.random((H3, W3, 1), dtype=np.float32) - 0.5) * 0.030
    return np.clip(out, 0, 1)


# ---------------------------------------------------------------- tipografía
_FONTS = {}


def font(size, kind="sans"):
    key = (size, kind)
    if key in _FONTS:
        return _FONTS[key]
    paths = {
        "sans": "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "bold": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "mono": "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "serif": "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    }
    f = ImageFont.truetype(paths.get(kind, paths["sans"]), size)
    _FONTS[key] = f
    return f


F_BIG = font(96, "sans")
F_MID = font(34, "sans")
F_SM = font(22, "sans")
F_MONO = font(20, "mono")
F_MONO_S = font(17, "mono")
F_SUB = font(40, "sans")
F_TITLE = font(64, "sans")
F_LAB = font(26, "sans")

# textos de la capa: (índice, nombre, cifra, etiqueta, fuente)
READOUT = [
    ("01", "GEOGRAFÍA", "20 km²", "Frontera terrestre de la UE en África", "Ceuta y Melilla · 85.000 hab."),
    ("02", "EL DÍA", "70–80 mil", "personas cruzadas · 30-31 jul 2026", "Interior / Senado / RTVE"),
    ("03", "LA SENTENCIA", "STS 814/2026", "devoluciones en caliente · 29 jun", "Publicada el 8 jul · aviso de la GC"),
    ("04", "LOS RELATOS", "18", "funcionarios marroquíes identificados", "CNI: sin evidencia · Policía: 18"),
    ("05", "LAS HIPÓTESIS", "5", "explicaciones · 1 con prueba", "H3 (Israel): NO PROBADO"),
    ("06", "LA PRUEBA", "EVIDENCIA 0", "ningún servicio señala a Israel", "CNI · UE · AP / ABC"),
    ("07", "A QUIÉN CONVIENE", "+", "móvil ≠ prueba", "intereses, no intenciones"),
    ("08", "EL DESPUÉS", "184", "escaños PP+Vox · 30N dimisión", "Sánchez pierde el aforamiento"),
    ("09", "CIERRE", "?", "qué se puede probar", "fuentes en pantalla final"),
]


def layer_index(t):
    for i, (_, _, _, t0) in enumerate(LAYERS):
        pass
    starts = [x[3] for x in LAYERS]
    idx = 0
    for i, s in enumerate(starts):
        if t >= s:
            idx = i
    return idx


_SCRIMS = {}


def scrim(img, box, alpha=170, feather=60):
    key = (box, alpha, feather)
    if key not in _SCRIMS:
        x0, y0, x1, y1 = box
        lay = Image.new("L", (W, H), 0)
        ImageDraw.Draw(lay).rectangle([x0, y0, x1, y1], fill=alpha)
        _SCRIMS[key] = lay.filter(ImageFilter.GaussianBlur(feather))
    dark = Image.new("RGBA", (W, H), (3, 4, 6, 255))
    img.paste(dark, (0, 0), _SCRIMS[key])
    return img


def scrim_old(img, box, alpha=170, feather=60):
    """Velo oscuro suave para que el texto no compita con la maqueta."""
    x0, y0, x1, y1 = box
    lay = Image.new("L", (W, H), 0)
    ImageDraw.Draw(lay).rectangle([x0, y0, x1, y1], fill=alpha)
    lay = lay.filter(ImageFilter.GaussianBlur(feather))
    dark = Image.new("RGBA", (W, H), (3, 4, 6, 255))
    img.paste(dark, (0, 0), lay)


_GRAD = None


def _grad_layer():
    global _GRAD
    if _GRAD is not None:
        return _GRAD
    g = Image.new("L", (1, 240))
    for i in range(240):
        g.putpixel((0, i), int(150 * (i / 239) ** 1.6))
    g = g.resize((W, 240))
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    lay.paste(Image.new("RGBA", (W, 240), (4, 5, 8, 255)), (0, H - 240), g)
    _GRAD = lay
    return _GRAD


def draw_overlay(t):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    img.alpha_composite(_grad_layer())
    d = ImageDraw.Draw(img)

    # degradado inferior para los subtítulos
    grad = Image.new("L", (1, 240))
    for i in range(240):
        grad.putpixel((0, i), int(150 * (i / 239) ** 1.6))
    grad = grad.resize((W, 240))
    dark = Image.new("RGBA", (W, 240), (4, 5, 8, 255))
    img.paste(dark, (0, H - 240), grad)
    d = ImageDraw.Draw(img)

    # etiqueta de identidad
    d.text((64, 52), "CEUTA", font=font(26, "bold"), fill=(235, 236, 240, 210))
    d.text((64, 86), "maqueta esquemática · 1:1.500 · datos: ver créditos", font=F_MONO_S, fill=(150, 155, 168, 190))

    idx = layer_index(t)
    code, name, fig, lab, src = READOUT[idx]
    x0, y0 = 64, 300
    d.text((x0, y0), f"{code}  {name}", font=F_MID, fill=(210, 214, 224, 235))
    d.text((x0, y0 + 108), fig, font=F_BIG, fill=(248, 249, 252, 245))
    d.text((x0, y0 + 214), lab, font=F_SM, fill=(190, 195, 208, 225))
    d.text((x0, y0 + 246), src, font=F_MONO_S, fill=(130, 136, 150, 200))
    # barra de leyenda
    d.rectangle([x0, y0 + 288, x0 + 190, y0 + 292], fill=(150, 156, 170, 120))
    d.rectangle([x0, y0 + 288, x0 + 60 + 40 * (idx % 3), y0 + 292],
                fill=(232, 180, 90, 220))

    # etiquetas de honestidad
    if t >= 68.2:
        tag = "FUENTES"
    else:
        tag = ["HECHO", "INTERPRETACIÓN", "NO PROBADO"][0 if idx in (0, 1, 2, 7) else (1 if idx in (3, 6) else 2)]
    tw = d.textlength(tag, font=F_MONO_S)
    d.rectangle([W - 64 - tw - 26, 54, W - 64, 84], outline=(180, 186, 200, 110))
    d.text((W - 64 - tw - 13, 60), tag, font=F_MONO_S, fill=(200, 205, 216, 230))

    # subtítulo (ajustado al ancho, máximo dos líneas)
    key = f"l{idx + 1}"
    if key in DUR_JSON:
        t0, t1 = DUR_JSON[key]["t0"], DUR_JSON[key]["t1"]
        a_ = seg(t, t0 - 0.15, t0 + 0.15) * (1 - seg(t, t1 + 0.05, t1 + 0.30))
        if a_ > 0.02:
            txt = SUBTITLES[idx]
            maxw = W - 260
            size = 37
            while size > 26:
                fnt = font(size, "sans")
                if d.textlength(txt, font=fnt) <= maxw:
                    break
                size -= 1
            fnt = font(size, "sans")
            words, lines, cur = txt.split(" "), [], ""
            if d.textlength(txt, font=fnt) > maxw:
                for w in words:
                    cand = (cur + " " + w).strip()
                    if d.textlength(cand, font=fnt) <= maxw:
                        cur = cand
                    else:
                        lines.append(cur); cur = w
                lines.append(cur)
            else:
                lines = [txt]
            fill = (250, 250, 252, int(252 * a_))
            y = H - 108 - (len(lines) - 1) * (size + 8)
            for ln in lines:
                tw = d.textlength(ln, font=fnt)
                d.text(((W - tw) / 2, y), ln, font=fnt, fill=fill)
                y += size + 10

    # velos para los paneles de la derecha
    if 45.6 <= t < 54.6:
        scrim(img, (1080, 240, W, 620), 150, 90)
    if 54.0 <= t < 63.6:
        scrim(img, (1130, 170, W, 600), 165, 90)
    if t >= 68.2:
        scrim(img, (0, 170, W, 460), 120, 110)
        scrim(img, (0, H - 360, W, H - 200), 120, 80)

    # gráfico de intereses (07): quién gana qué, sin cruzar el titular
    if 45.6 <= t < 54.6:
        a_ = seg(t, 46.2, 47.6)
        d.text((1230, 210), "QUIÉN GANA QUÉ", font=F_MONO_S, fill=(160, 166, 180, int(215 * a_)))
        rows = [
            ("MARRUECOS", "presión sobre Ceuta y el Sáhara"),
            ("ISRAEL", "un Gobierno español menos hostil"),
            ("PP · VOX", "el tema que les dio la mayoría"),
            ("RABAT", "un interlocutor más blando en Madrid"),
        ]
        y = 268
        for k, v in rows:
            d.text((1230, y), k, font=font(24, "bold"), fill=(228, 232, 242, int(235 * a_)))
            d.text((1230, y + 30), v, font=font(23, "sans"), fill=(180, 187, 202, int(220 * a_)))
            y += 88
        d.text((1230, y + 10), "ninguno de los cuatro necesitó ordenar nada",
               font=F_MONO_S, fill=(150, 156, 170, int(200 * a_)))

    # contradicciones de PP/Vox (08)
    if 54.0 <= t < 63.6:
        a = seg(t, 55.0, 56.4)
        rows = [("PP", "más militares en Ceuta, Melilla y Canarias"),
                ("VOX", "militarizar la frontera · sancionar a Rabat"),
                ("ART. 6 OTAN", "no cubre Ceuta ni Melilla"),
                ("¿QUÉ CAMBIA?", "la frontera se abrió cuando Rabat quiso")]
        y = 250
        d.text((1180, y - 46), "PROGRAMA 29N", font=F_MONO_S, fill=(160, 166, 180, int(210 * a)))
        for k, v in rows:
            d.text((1180, y), k, font=font(22, "bold"), fill=(225, 230, 240, int(230 * a)))
            d.text((1180, y + 26), v, font=font(22, "sans"), fill=(178, 185, 200, int(215 * a)))
            y += 74

    # tarjeta de cierre
    if t >= 68.6:
        a = seg(t, 68.8, 70.2)
        big = "La pregunta no es quién ganó."
        big2 = "Es qué se puede probar."
        w1 = d.textlength(big, font=F_TITLE)
        w2 = d.textlength(big2, font=F_TITLE)
        d.text(((W - w1) / 2, 252), big, font=F_TITLE, fill=(240, 242, 248, int(240 * a)))
        d.text(((W - w2) / 2, 332), big2, font=F_TITLE, fill=(240, 242, 248, int(240 * a)))
        src_lines = [
            "Fuentes: RTVE · El País · El Mundo · El Confidencial · La Sexta · infodefensa · ABC · EFE · AP",
            "Informes citados: CNI (11 nov 2026) y Policía Nacional (13 nov 2026) · STS 814/2026 · REUSE: ver CREDITS",
            "Maqueta esquemática declarada: no reproduce la geometría real de Ceuta.",
        ]
        yy = H - 322
        for s in src_lines:
            w = d.textlength(s, font=F_MONO_S)
            d.text(((W - w) / 2, yy), s, font=F_MONO_S, fill=(150, 156, 170, int(210 * a)))
            yy += 30

    return img


SUBTITLES = [
    "Dos ciudades de ochenta mil habitantes, en la orilla equivocada del mapa.",
    "El 30 de julio de 2026, 70.000 personas cruzaron el Tarajal en 48 horas.",
    "Un tribunal había cambiado las devoluciones en caliente. Alguien convirtió esa sentencia en un bulo.",
    "El Gobierno culpó a las mafias. El CNI no vio mano marroquí. La Policía identificó a 18 funcionarios de Rabat.",
    "Sánchez habló de redes prorrusas e israelíes. Israel y Marruecos anunciaron embajadas seis semanas después.",
    "Móvil hay. Prueba, no. Y un móvil no es una prueba.",
    "¿Le conviene a Israel un Gobierno de PP y Vox? Probablemente. ¿Es eso una orden? No consta.",
    "Sánchez dimitió por la derrota. Y al renunciar al escaño perdió el aforamiento. Huyendo del juez, no parece.",
    "La pregunta no es quién ganó. Es qué se puede probar.",
]


def render_frame(t):
    pic = render_3d(t)
    pic = Image.fromarray((pic * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
    frame = pic.convert("RGBA")
    frame.alpha_composite(draw_overlay(t))
    return frame.convert("RGB")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "stills":
        ts = [float(x) for x in sys.argv[2:]]
        os.makedirs(os.path.join(HERE, "stills"), exist_ok=True)
        for t in ts:
            render_frame(t).save(os.path.join(HERE, "stills", f"t{t:05.2f}.jpg"), quality=92)
            print("still", t)
    else:
        print("DUR", DUR)
