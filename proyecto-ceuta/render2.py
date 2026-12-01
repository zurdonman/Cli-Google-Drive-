#!/usr/bin/env python3
"""
CEUTA: EL EXPEDIENTE — v2, con personajes.

Mismo lenguaje visual que v1 (maqueta blanca + datos proyectados como luz), más un reparto de
personajes de arcilla que actúan las tesis del informe: el Censor, el Carterista, el Titiritero,
el Polígrafo y el Ciudadano.

Reglas de esta versión (en pantalla, no en un cajón):
  · Los personajes son GENÉRICOS: nadie real, ninguna bandera, ninguna caricatura étnica.
    Se distinguen por su oficio, no por su país o su físico.
  · Donde el informe dice "no probado", el personaje actúa una HIPÓTESIS y la etiqueta lo dice.
  · No se ilustra a migrantes ni a víctimas: la crisis se cuenta con datos, no con cuerpos.

render(t) -> frame RGB 1920x1080 determinista.
"""
import json, os, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 24
W, H = 1920, 1080
W3, H3 = 960, 540

DUR_JSON = {x["id"]: x for x in json.load(open(os.path.join(HERE, "dur.json"), encoding="utf-8"))}
DUR = round(DUR_JSON["l9"]["t1"] + 9.0, 2)


def ease(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def seg(t, a, b):
    if b <= a:
        return 1.0 if t >= b else 0.0
    return float(np.clip((t - a) / (b - a), 0.0, 1.0))


def cnoise(t, seed=0.0):
    """ruido suave 1D para el 'hervor' de la arcilla."""
    return (math.sin(t * 7.3 + seed) * 0.5 + math.sin(t * 13.7 + seed * 2.1) * 0.3
            + math.sin(t * 23.1 + seed * 3.7) * 0.2)


# ══════════════════════════════════════════════════════════════ el mundo
def build_world(N=192, seed=11):
    from PIL import ImageDraw
    rng = np.random.default_rng(seed)
    poly = [(0.62, 0.08), (0.71, 0.15), (0.68, 0.25), (0.60, 0.30), (0.53, 0.34),
            (0.47, 0.30), (0.41, 0.35), (0.35, 0.44), (0.27, 0.52), (0.19, 0.60),
            (0.13, 0.66), (0.09, 0.73), (0.16, 0.79), (0.27, 0.75), (0.36, 0.69),
            (0.46, 0.63), (0.57, 0.57), (0.67, 0.53), (0.75, 0.45), (0.79, 0.34),
            (0.75, 0.23), (0.68, 0.16)]
    m = Image.new("L", (N, N), 0)
    ImageDraw.Draw(m).polygon([(x * (N - 1), z * (N - 1)) for x, z in poly], fill=255)
    land = np.asarray(m) > 127
    X, Z = np.meshgrid(np.arange(N, dtype=np.float64), np.arange(N, dtype=np.float64), indexing="ij")
    block = ((X.astype(int) % 4) < 3) & ((Z.astype(int) % 4) < 3)
    build = land & block
    n1 = rng.random((N, N))
    core = (np.hypot((X / N) - 0.45, (Z / N) - 0.45) < 0.20) & land
    h = np.where(land, 1.0, 0.0)
    h = np.where(build, 1 + 1 + np.floor(n1 * 3), h)
    h = np.where(build & core, 3 + np.floor(n1 * 5), h)
    h = np.where(build & core & (rng.random((N, N)) > 0.975), 11 + np.floor(n1 * 9), h)
    bw = np.zeros((N, N), bool)
    for i in range(int(N * 0.10), int(N * 0.26)):
        j = int(N * 0.86 + 5 * math.sin(i * 0.5))
        if 0 <= j < N - 1:
            bw[i, j] = True
            bw[i, j + 1] = True
    h = np.where(bw, 1.0, h)
    slab = (land | bw).copy()
    for _ in range(9):                       # dilatación barata (sin scipy)
        sh = slab.copy()
        sh[1:, :] |= slab[:-1, :]; sh[:-1, :] |= slab[1:, :]
        sh[:, 1:] |= slab[:, :-1]; sh[:, :-1] |= slab[:, 1:]
        slab = sh
    return dict(N=N, X=X, Z=Z, land=land, h=h, bw=bw, slab=slab, cell=1.0, rng=rng,
                old=((X / N) < 0.30) & ((Z / N) > 0.52) & land,
                port=((X / N) > 0.52) & ((Z / N) > 0.42) & ((Z / N) < 0.60) & land)


WORLD = build_world()

# ══════════════════════════════════════════════════════════════ cámara
# (t0, t1, az, el, escala, tx, tz, cx)  cx = centro horizontal del modelo (0-1)
SHOTS = [
    (0.0, 6.0, -0.35, 0.95, 2.90, 0.0, 0.0, 0.62),
    (6.0, 14.0, -0.15, 0.88, 2.55, -2.0, 2.0, 0.68),
    (14.0, 21.5, -0.55, 0.80, 3.20, 8.0, 16.0, 0.66),
    (21.5, 31.0, -0.25, 1.05, 2.75, 0.0, 0.0, 0.68),
    (31.0, 40.5, -0.05, 0.92, 2.60, 0.0, 0.0, 0.70),
    (40.5, 45.5, -0.45, 1.10, 3.40, 10.0, 20.0, 0.66),
    (45.5, 54.0, -0.20, 0.98, 2.70, -1.0, 1.0, 0.30),
    (54.0, 63.5, -0.50, 0.85, 2.75, 0.0, 0.0, 0.34),
    (63.5, DUR, -0.30, 0.96, 2.85, 0.0, 0.0, 0.50),
]
# x del escenario de personajes (0-1), y persona visible por secuencia
STAGE = [(0.00, 6.0, 0.74, None), (6.0, 14.0, 0.16, "censor"), (14.0, 21.5, 0.16, "pick"),
         (21.5, 31.0, 0.16, "puppet"), (31.0, 40.5, 0.80, "poli"), (40.5, 45.5, 0.16, "poli"),
         (45.5, 54.0, 0.415, "puppet"), (54.0, 63.5, 0.16, "mayor"), (63.5, DUR + 1, 0.50, None)]


def camera(t):
    for i, (a, b, az, el, sc, tx, tz, cx) in enumerate(SHOTS):
        if a <= t < b or i == len(SHOTS) - 1:
            e = ease(seg(t, a, b))
            az2, el2, sc2 = az + 0.10 * e, el - 0.05 * e, sc * (1.0 + 0.07 * e)
            if i + 1 < len(SHOTS):
                na = SHOTS[i + 1]
                k = ease(seg(t, b - 0.9, b))
                az2 += k * (na[2] - az2) * 0.55
                el2 += k * (na[3] - el2) * 0.55
                sc2 += k * (na[4] - sc2) * 0.55
                cx = cx + k * (na[7] - cx) * 0.55
            return az2, el2, sc2, tx, tz, cx
    s = SHOTS[-1]
    return s[2], s[3], s[4], s[5], s[6], s[7]


# ══════════════════════════════════════════════════════════════ luz
C_AMBER = np.array([1.00, 0.62, 0.18], np.float32)
C_COOL = np.array([0.35, 0.62, 1.00], np.float32)
C_WHITE = np.array([0.95, 0.96, 1.00], np.float32)
C_RED = np.array([1.00, 0.34, 0.28], np.float32)
C_VIOLET = np.array([0.62, 0.45, 1.00], np.float32)
C_TEAL = np.array([0.20, 0.85, 0.78], np.float32)


def layer_light(t):
    Wd = WORLD
    N, X, Z, h = Wd["N"], Wd["X"], Wd["Z"], Wd["h"]
    col = np.zeros((N, N, 3), np.float32)
    inten = np.zeros((N, N), np.float32)
    proj = np.array([-0.9, 2.2, -0.7], np.float32)

    if t < 6.5:
        k = ease(seg(t, 0.6, 4.0)) * (1 - 0.55 * ease(seg(t, 5.2, 6.5)))
        col += C_COOL * 0.9
        inten += np.where(Wd["land"], 0.16 * k, 0.05 * k)

    if 5.5 <= t < 15.0:
        k = seg(t, 5.8, 7.2) * (1 - seg(t, 13.6, 14.6))
        level = 0.25 + 0.75 * ease(seg(t, 6.4, 12.6))
        flood = np.clip((level * 22.0 - h) / 6.0, 0, 1)
        wave = 0.55 + 0.45 * np.sin(np.hypot(X - (N / 2 - 4), Z - (N / 2 + 6)) * 0.55 - t * 2.6)
        col += C_AMBER
        inten += k * flood * (0.55 + 0.45 * wave) * 1.15

    if 14.5 <= t < 22.4:
        k = seg(t, 14.7, 15.6) * (1 - seg(t, 21.2, 22.2))
        sweep = ease(seg(t, 15.4, 20.4))
        beam = np.clip(1.0 - np.abs((X / N) - sweep * 1.1) * 6.0, 0, 1)
        col += C_WHITE + C_COOL * 0.35
        inten += k * (0.35 * Wd["bw"] + 1.5 * beam * Wd["bw"] + 0.10 * Wd["land"])

    if 21.6 <= t < 31.4:
        k = seg(t, 21.8, 23.2) * (1 - seg(t, 30.2, 31.2))
        s1 = 1 - seg(t, 23.4, 24.2)
        s2 = seg(t, 23.4, 24.2) * (1 - seg(t, 26.6, 27.4))
        s3 = seg(t, 26.6, 27.4)
        gov, pol = Wd["old"].astype(np.float32), Wd["port"].astype(np.float32)
        cni = np.clip(1 - np.abs(h - 2) / 3.0, 0, 1)
        col += C_RED * (gov[..., None] * (0.30 + 0.7 * s1)) + C_COOL * (cni[..., None] * (0.25 + 0.7 * s2)) \
            + C_AMBER * (pol[..., None] * (0.25 + 0.8 * s3))
        inten += k * (gov * (0.35 + 0.9 * s1) + cni * 0.55 * (0.3 + s2) + pol * (0.3 + 0.9 * s3))

    if 31.0 <= t < 41.6:
        k = seg(t, 31.2, 32.4) * (1 - seg(t, 40.6, 41.4))
        cols = [C_AMBER, C_TEAL, C_VIOLET, C_COOL, C_RED]
        ph = (t - 31.6) / 1.75
        i = int(np.clip(np.floor(ph), 0, 4))
        local = ph - i
        amp = 0.55 + 0.45 * (1.0 - 0.55 * abs(2 * local - 1))
        if i == 2:
            flick = 0.5 + 0.5 * math.sin(t * 19.0) * math.sin(t * 6.1)
            amp *= 0.25 + 0.95 * max(0.0, flick)
        col += cols[i] * 0.95
        inten += k * amp * (0.30 + 0.55 * Wd["land"].astype(np.float32) + 0.35 * h / 14.0)

    if 40.6 <= t < 46.4:
        k = seg(t, 40.8, 41.8) * (1 - seg(t, 45.4, 46.2))
        col += C_WHITE * 0.5
        inten += k * (0.05 * Wd["land"] + 0.55 * Wd["bw"])

    if 45.6 <= t < 54.6:
        k = seg(t, 45.8, 46.8) * (1 - seg(t, 53.6, 54.4))
        col += C_WHITE * 0.85 + C_COOL * 0.25
        inten += k * 0.13 * Wd["land"]

    if 53.8 <= t < 64.6:
        k = seg(t, 54.0, 55.0) * (1 - seg(t, 63.6, 64.4))
        sweep = ease(seg(t, 55.0, 60.0))
        band = np.clip(1.0 - np.abs((Z / N) - (0.15 + 0.8 * sweep)) * 4.0, 0, 1)
        col += C_COOL
        inten += k * (0.10 * Wd["land"] + band * 0.9 * Wd["land"])

    if t >= 63.4:
        k = ease(seg(t, 63.6, 68.0)) * (1.0 - 0.55 * ease(seg(t, 68.2, 70.5)))
        col += C_WHITE
        inten += k * (0.30 * Wd["land"] + 0.22 * h / 20.0)
    return col, inten, proj


def render_3d(t):
    Wd = WORLD
    N = Wd["N"]
    X, Z, hh, land = Wd["X"], Wd["Z"], Wd["h"], Wd["land"]
    az, el, scale, tx, tz, cx = camera(t)
    Px, Pz = (X - N / 2.0) - tx, (Z - N / 2.0) - tz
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
    scr_plinth = np.zeros((H3, W3), bool)
    UR, VR, DR, LR = u.ravel(), v0.ravel(), d0.ravel(), land.ravel()
    CR, IR = col.reshape(-1, 3), inten.ravel()
    # máscara de borde: la losa se deshilacha en el perímetro (nada de rectángulo duro)
    N0 = Wd["N"]
    edge = np.minimum(np.minimum(Wd["X"], N0 - 1 - Wd["X"]),
                      np.minimum(Wd["Z"], N0 - 1 - Wd["Z"]))
    dith = np.random.default_rng(5).random((N0, N0)) * 7.0
    slab_soft = (edge + dith) > 3.5
    for k in range(0, int(hh.max()) + 1):
        mask = ((hh >= k) & (hh >= 1)).ravel()
        idx = np.flatnonzero(mask)
        if idx.size == 0:
            continue
        vx = UR[idx] * scale + W3 * cx
        vy = -(VR[idx] + k * step_h * up[1]) * scale + H3 / 2.0
        ix = np.round(vx).astype(np.int32); iy = np.round(vy).astype(np.int32)
        ok = (ix > 1) & (ix < W3 - 2) & (iy > 1) & (iy < H3 - 2)
        idx, ix, iy = idx[ok], ix[ok], iy[ok]
        if idx.size == 0:
            continue
        d = (DR[idx] + max(k, 0) * 0.02).astype(np.float32)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                px, py = ix + dx, iy + dy
                sel = d >= scr_depth[py, px]
                if not sel.any():
                    continue
                pys, pxs, ds, si = py[sel], px[sel], d[sel], idx[sel]
                scr_depth[pys, pxs] = ds
                scr_h[pys, pxs] = k * step_h
                if k < 0:
                    scr_col[pys, pxs] = (0.40, 0.41, 0.44)
                    scr_int[pys, pxs] = 0.0
                    scr_plinth[pys, pxs] = True
                else:
                    scr_col[pys, pxs] = CR[si]
                    scr_int[pys, pxs] = IR[si]
                scr_land[pys, pxs] = LR[si]

    filled = scr_depth > -1e8
    yh = np.where(filled, scr_h, 0.0)
    yy, xx = np.mgrid[0:H3, 0:W3].astype(np.float32)
    gy, gx = np.gradient(yh.astype(np.float32))
    nrm = np.stack([-gx * 1.1, -gy * 1.1, np.ones_like(gx)], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True) + 1e-6
    key = np.array([-0.40, 0.86, -0.32], np.float32); key /= np.linalg.norm(key)
    lam = np.clip((nrm * key).sum(-1), 0, 1)
    is_land = scr_land & filled
    albedo = np.zeros((H3, W3, 3), np.float32)
    albedo[is_land] = (0.97, 0.97, 0.95)
    albedo[filled & ~scr_land] = (0.052, 0.058, 0.072)      # agua
    bw_up = filled & ~scr_land & (scr_h >= 0.6)
    albedo[bw_up] = (0.82, 0.83, 0.82)                      # espigón de hormigón
    albedo[scr_plinth] = (0.19, 0.20, 0.225)                # peana: satén oscuro
    house = 0.52 + 0.60 * lam
    toproj = np.array([proj[0], proj[1], proj[2]], np.float32); toproj /= np.linalg.norm(toproj)
    pterm = np.clip((nrm * toproj).sum(-1), 0, 1)
    bg = np.zeros((H3, W3, 3), np.float32); bg[:] = (0.020, 0.023, 0.030)
    bg += (np.exp(-(((xx - W3 * .34) ** 2 + (yy - H3 * .22) ** 2) / (W3 * H3 * .09)))[..., None]
           * np.array([0.10, 0.105, 0.125], np.float32))
    img = np.where(filled[..., None], 0.0, bg)
    lit = house[..., None] * albedo + scr_col * (0.38 + 0.62 * pterm)[..., None] * scr_int[..., None] * albedo * 1.55
    img = np.where(filled[..., None], lit, img)
    if filled.any():
        ys_, xs_ = np.nonzero(filled)
        cx_, cy_ = xs_.mean(), ys_.max()
        rad = max(W3 * 0.30, ys_.max() - ys_.min())
        hal = np.exp(-(((xx - cx_) ** 2) * 0.55 + ((yy - cy_) ** 2) * 2.4) / (rad * rad * 0.30))
        img += (hal * ~filled)[..., None] * np.array([0.055, 0.060, 0.075], np.float32)
    img = np.clip(img, 0, 8.0)
    d = scr_depth.copy()
    dmin, dmax = d[filled].min(), d[filled].max()
    far = (d - dmin) / (dmax - dmin + 1e-6); far[~filled] = 1.0
    small = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    blur = np.asarray(small.filter(ImageFilter.GaussianBlur(1.9)), np.float32) / 255.0
    sharp = np.clip(img, 0, 1)
    bm = np.clip(1.0 - far, 0, 1) ** 1.4
    out = sharp * (1 - bm[..., None] * 0.72) + blur * (bm[..., None] * 0.72)
    b = np.clip(out - 0.62, 0, None)
    bimg = Image.fromarray((np.clip(b, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(7))
    out = np.clip(out + np.asarray(bimg, np.float32) / 255.0, 0, 1)
    r = np.sqrt(((xx - W3 / 2) / (W3 / 2)) ** 2 + ((yy - H3 / 2) / (H3 / 2)) ** 2)
    out *= (1.0 - 0.50 * np.clip(r - 0.34, 0, 3) ** 1.4)[..., None]
    out *= 1.22
    rng = np.random.default_rng(int(t * 977) % 99991)
    out += (rng.random((H3, W3, 1), dtype=np.float32) - 0.5) * 0.030
    return np.clip(out, 0, 1)


# ══════════════════════════════════════════════════════════════ personajes de arcilla
_SUP = {}


def _sphere_sprite(R):
    """Bola de arcilla precalculada: (rgb, alpha). Normales + especular, con un ojo opcional aparte."""
    if R in _SUP:
        return _SUP[R]
    n = R * 2 + 2
    yy, xx = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32)
    d = np.sqrt(xx ** 2 + yy ** 2) / R
    alpha = np.clip((1.0 - d) * R * 1.4, 0, 1) ** 0.7      # borde suave (arcilla)
    z = np.sqrt(np.clip(1 - d ** 2, 0, 1))
    nrm = np.stack([xx / R, yy / R, z], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True) + 1e-6
    L = np.array([-0.45, -0.62, 0.65], np.float32); L /= np.linalg.norm(L)
    lam = np.clip((nrm * L).sum(-1), 0, 1)
    rim = np.clip(1.0 - nrm[..., 2], 0, 1) ** 2.2           # luz de contorno cálida
    shade = 0.34 + 0.80 * lam
    spec = np.clip((nrm * np.array([-0.3, -0.4, 0.86], np.float32)).sum(-1), 0, 1) ** 22
    rgb = np.stack([shade, shade, shade], -1)
    rgb = rgb + (rim * 0.22)[..., None] * np.array([0.55, 0.35, 0.25], np.float32)
    rgb = rgb + spec[..., None] * 0.28
    _SUP[R] = (rgb.astype(np.float32), alpha.astype(np.float32))
    return _SUP[R]


def clay(img, x, y, r, color, alpha=1.0, bob=0.0, squash=1.0):
    """Pega una bola de arcilla del color dado en (x,y) con radio r."""
    if alpha <= 0.01 or r < 1:
        return
    rr = max(3, int(r))
    rgb, a = _sphere_sprite(rr)
    tint = np.array(color, np.float32)
    patch = np.clip(rgb * tint[None, None, :] * 1.22, 0, 2.5)
    a2 = (a * alpha)[..., None]
    x0, y0 = int(x) - rr, int(int(y) + bob * rr * 0.6) - rr
    h, w = patch.shape[:2]
    xa, ya = max(0, x0), max(0, y0)
    xb, yb = min(W, x0 + w), min(H, y0 + h)
    if xb <= xa or yb <= ya:
        return
    sub = patch[ya - y0:yb - y0, xa - x0:xb - x0]
    aa = a2[ya - y0:yb - y0, xa - x0:xb - x0]
    patch_rgba = np.concatenate([np.clip(sub, 0, 1),
                                 np.clip(aa, 0, 1)], axis=-1)
    img.alpha_composite(
        Image.fromarray((patch_rgba * 255).astype(np.uint8), "RGBA"), (xa, ya))


def dot(img, x, y, r, fill, alpha=255):
    ImageDraw.Draw(img).ellipse([int(x - r), int(y - r), int(x + r), int(y + r)],
                                fill=(int(fill[0] * 255), int(fill[1] * 255), int(fill[2] * 255), int(alpha)))


# --- un personaje: cabeza, cuerpo, ojos, y un accesorio por oficio
PAL = {
    "censor": ((0.86, 0.55, 0.42), (0.30, 0.36, 0.52), (0.94, 0.78, 0.32)),    # cartero
    "pick":   ((0.80, 0.52, 0.40), (0.24, 0.28, 0.34), (0.70, 0.70, 0.74)),    # ladrón
    "puppet": ((0.90, 0.66, 0.52), (0.16, 0.16, 0.20), (0.90, 0.88, 0.84)),    # titiritero
    "poli":   ((0.84, 0.60, 0.46), (0.22, 0.34, 0.44), (0.86, 0.90, 0.96)),    # perito
    "mayor":  ((0.88, 0.60, 0.46), (0.42, 0.30, 0.26), (0.92, 0.86, 0.70)),    # ciudadano
}


def cap(img, x0, y0, x1, y1, w, fill, alpha=255):
    """Cápsula de arcilla (brazo, pierna, barra): línea gruesa con extremos redondos."""
    d = ImageDraw.Draw(img)
    col = (int(fill[0] * 255), int(fill[1] * 255), int(fill[2] * 255), int(alpha))
    d.line([x0, y0, x1, y1], fill=col, width=max(2, int(w)))
    r = w / 2.0
    for x, y in ((x0, y0), (x1, y1)):
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)


def character(img, who, cx, cy, size, t, mood="idle", hold=None):
    """Figura de arcilla genérica. cy = centro óptico; size = altura de pies a cabeza."""
    skin, cloth, acc = PAL[who]
    phase = {"censor": 1, "pick": 2, "puppet": 3, "poli": 4, "mayor": 5}[who]
    bob = cnoise(t * 1.1, phase) * 0.5
    if mood == "nod":
        bob -= abs(math.sin(t * 6.0)) * 0.35
    b = bob * size * 0.012

    r_head = size * 0.150
    hip = cy + size * 0.10
    foot = cy + size * 0.44
    sho = cy - size * 0.05
    hy = cy - size * 0.26          # centro de la cabeza
    dark = tuple(c * 0.62 for c in cloth)

    # sombra de contacto
    d0 = ImageDraw.Draw(img)
    d0.ellipse([cx - size * 0.26, foot - size * 0.035, cx + size * 0.26, foot + size * 0.035],
               fill=(6, 7, 10, 90))

    # piernas
    for sx_ in (-1, 1):
        cap(img, cx + sx_ * size * 0.085, hip, cx + sx_ * size * 0.105, foot - size * 0.02,
            size * 0.085, dark)
        cap(img, cx + sx_ * size * 0.105, foot - size * 0.02, cx + sx_ * size * 0.150, foot,
            size * 0.075, (0.10, 0.10, 0.12))

    # cuello (va ANTES del torso: queda por detrás)
    cap(img, cx, hy + r_head * 0.30 - b, cx, sho + size * 0.06 - b, size * 0.075, skin)

    # torso
    tw = size * 0.150
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([cx - tw, sho - b, cx + tw, hip + size * 0.02 - b],
                        radius=int(tw * 0.85), fill=(int(cloth[0] * 255), int(cloth[1] * 255),
                                                     int(cloth[2] * 255), 255))
    clay(img, cx, sho + size * 0.015 - b, tw * 1.02, cloth, 1.0)       # hombros redondeados
    clay(img, cx, (sho + hip) / 2 - b, tw * 1.10, cloth, 1.0)          # panza

    # brazos con mano
    sway = math.sin(t * 2.2) * 0.05
    arms = []
    for s in (-1, 1):
        ax0 = cx + s * tw * 0.92
        ax1 = cx + s * tw * 1.16
        ay1 = hip - size * 0.01 + s * sway * size
        cap(img, ax0, sho + size * 0.02 - b, ax1, ay1, size * 0.070, cloth)
        clay(img, ax1, ay1, size * 0.048, skin, 1.0)                   # mano
        arms.append((ax1, ay1))
    if hold is not None:                                               # objeto en la mano derecha
        clay(img, arms[1][0], arms[1][1] - size * 0.03, size * 0.055, hold, 1.0)

    # cabeza
    clay(img, cx, hy - b, r_head, skin, 1.0)

    # accesorio por oficio (va antes de los ojos: la capucha tapa la frente)
    if who == "censor":       # gorra de cartero + sobres que se multiplican
        d = ImageDraw.Draw(img)
        d.ellipse([cx - r_head * 1.02, hy - r_head * 0.95 - b, cx + r_head * 1.02, hy - r_head * 0.28 - b],
                  fill=(int(acc[0] * 255), int(acc[1] * 255), int(acc[2] * 255), 250))
        d.rectangle([cx - r_head * 0.20, hy - r_head * 0.34 - b, cx + r_head * 1.10, hy - r_head * 0.20 - b],
                    fill=(int(acc[0] * 200), int(acc[1] * 200), int(acc[2] * 200), 250))
        n = 1 + int(6 * ease(seg(t, 6.4, 12.6)))
        w_, h_ = size * 0.125, size * 0.085
        for i in range(n):
            k = i / 6.0
            ex = cx + size * 0.30 + k * size * 0.62
            ey = hip + size * 0.02 - k * size * 0.34 + math.sin(t * 1.3 + i) * size * 0.012
            box = [ex - w_ / 2, ey - h_ / 2, ex + w_ / 2, ey + h_ / 2]
            lay = Image.new("RGBA", (int(w_) + 6, int(h_) + 6), (0, 0, 0, 0))
            dl = ImageDraw.Draw(lay)
            dl.rectangle([3, 3, 3 + w_, 3 + h_], fill=(246, 243, 235, 248),
                         outline=(188, 183, 172, 255))
            dl.line([3, 3, 3 + w_ * 0.5, 3 + h_ * 0.55], fill=(196, 190, 178, 255), width=2)
            dl.line([3 + w_, 3, 3 + w_ * 0.5, 3 + h_ * 0.55], fill=(196, 190, 178, 255), width=2)
            lay = lay.rotate(-14 + (i % 3) * 12, resample=Image.BICUBIC,
                             center=(3 + w_ / 2, 3 + h_ / 2))
            img.alpha_composite(lay, (int(ex - w_ / 2) - 3, int(ey - h_ / 2) - 3))

    elif who == "pick":       # pasamontañas + espigón que se estira y no llega
        clay(img, cx, hy - r_head * 0.16 - b, r_head * 1.06, acc, 1.0)   # capucha
        d = ImageDraw.Draw(img)
        d.rectangle([cx - r_head * 0.72, hy - r_head * 0.42 - b, cx + r_head * 0.72, hy - r_head * 0.10 - b],
                    fill=(int(skin[0] * 235), int(skin[1] * 235), int(skin[2] * 235), 255))
        stretch = ease(seg(t, 15.0, 20.4))
        tip = cx + size * 1.05 + r_head * 2.6 * stretch
        cap(img, cx + size * 0.26, foot + size * 0.01, tip, foot - size * 0.015,
            size * 0.075, (0.86, 0.87, 0.85))                            # espigón
        swim = cx + size * 0.20 + size * 0.30 * ease(seg(t, 15.2, 20.0))
        dot(img, swim, foot + size * 0.02, size * 0.028, (0.85, 0.60, 0.45), 240)   # el que nada
        d = ImageDraw.Draw(img)
        d.arc([swim - size * 0.06, foot - size * 0.02, swim + size * 0.06, foot + size * 0.05],
              200, 340, fill=(120, 150, 165, 190), width=2)

    elif who == "puppet":     # chistera + hilos y marionetas
        d = ImageDraw.Draw(img)
        hw, hh_ = r_head * 0.60, r_head * 1.05
        brim = hy - r_head * 0.88 - b
        dd_top = brim - hh_
        d.rounded_rectangle([cx - hw, dd_top, cx + hw, brim], radius=int(hw * 0.30),
                            fill=(238, 234, 226, 250))
        d.ellipse([cx - hw * 1.55, brim - hw * 0.26, cx + hw * 1.55, brim + hw * 0.26],
                  fill=(226, 222, 214, 250))
        # brazo derecho en alto sujetando la cruz; tres marionetas colgando de ella
        bx_ = cx + tw * 1.32
        by_ = sho - size * 0.215 - b
        cap(img, cx + tw * 0.92, sho + size * 0.02 - b, bx_, by_, size * 0.070, cloth)
        clay(img, bx_, by_, size * 0.048, skin, 1.0)
        d = ImageDraw.Draw(img)
        d.line([bx_ - size * 0.30, by_ + size * 0.004, bx_ + size * 0.30, by_ + size * 0.004],
               fill=(214, 205, 186, 245), width=max(3, int(size * 0.016)))
        ph = size * 0.275
        for i in range(3):
            hx = cx + size * 0.14 + i * size * 0.185
            sw = math.sin(t * 1.5 + i * 1.1) * size * 0.007
            head_y = foot - ph * 0.80
            d.line([hx, by_ + size * 0.004, hx + sw, head_y - ph * 0.16],
                   fill=(218, 214, 236, 150), width=2)
            clay(img, hx + sw, foot - ph * 0.32, ph * 0.30, (0.54, 0.44, 0.84), 0.97)
            dot(img, hx + sw, head_y, ph * 0.185, (0.76, 0.66, 1.0), 248)
            for s in (-1, 1):
                d.line([hx + sw, foot - ph * 0.40, hx + sw + s * ph * 0.30, foot - ph * 0.18],
                       fill=(124, 100, 200, 240), width=2)
            d.line([hx + sw, foot - ph * 0.16, hx + sw, foot], fill=(126, 102, 202, 240), width=2)

    elif who == "poli":       # lupa en la mano derecha
        lx, ly = arms[1][0] + size * 0.085, arms[1][1] - size * 0.105
        d = ImageDraw.Draw(img)
        cap(img, arms[1][0], arms[1][1] - size * 0.02, lx - size * 0.035, ly + size * 0.045,
            size * 0.028, (0.42, 0.36, 0.30))
        clay(img, lx, ly, size * 0.088, (0.72, 0.86, 1.0), 0.30, 0.0)
        d = ImageDraw.Draw(img)
        d.ellipse([lx - size * 0.090, ly - size * 0.090, lx + size * 0.090, ly + size * 0.090],
                  outline=(214, 224, 240, 240), width=max(3, int(size * 0.016)))
        dot(img, lx - size * 0.030, ly - size * 0.036, size * 0.020, (1, 1, 1), 120)

    elif who == "mayor":      # sombrero de fieltro, maletín; se encoge de hombros
        d = ImageDraw.Draw(img)
        brim = hy - r_head * 0.82 - b
        d.ellipse([cx - r_head * 1.18, brim - r_head * 0.16, cx + r_head * 1.18, brim + r_head * 0.18],
                  fill=(58, 44, 40, 245))
        d.rounded_rectangle([cx - r_head * 0.62, brim - r_head * 0.78, cx + r_head * 0.62, brim + r_head * 0.02],
                            radius=int(r_head * 0.22), fill=(74, 56, 50, 245))
        d.rectangle([cx - r_head * 0.62, brim - r_head * 0.22, cx + r_head * 0.62, brim - r_head * 0.10],
                    fill=(126, 96, 72, 245))
        # maletín
        bx, by = arms[0][0] - size * 0.045, arms[0][1] + size * 0.035
        bw_, bh_ = size * 0.175, size * 0.125
        d.rounded_rectangle([bx - bw_ / 2, by - bh_ / 2, bx + bw_ / 2, by + bh_ / 2],
                            radius=int(size * 0.018), fill=(122, 88, 56, 250))
        d.arc([bx - bw_ * 0.20, by - bh_ * 0.82, bx + bw_ * 0.20, by - bh_ * 0.28],
              200, 340, fill=(196, 178, 138, 235), width=max(2, int(size * 0.014)))
        d.rectangle([bx - bw_ * 0.06, by - bh_ * 0.10, bx + bw_ * 0.06, by + bh_ * 0.10],
                    fill=(206, 186, 140, 240))
        # se encoge de hombros: los brazos suben
        shrug = ease(seg(t, 56.6, 59.4))
        if shrug > 0.01:
            for s in (-1, 1):
                ax1, ay1 = arms[0 if s < 0 else 1]
                cap(img, cx + s * tw * 0.92, sho + size * 0.02 - b,
                    ax1 + s * size * 0.045 * shrug, ay1 - size * 0.155 * shrug, size * 0.070, cloth)
                clay(img, ax1 + s * size * 0.045 * shrug, ay1 - size * 0.155 * shrug,
                     size * 0.048, skin, 1.0)

    # ojos (siempre al final: la capucha no los tapa)
    ey = hy - r_head * 0.08 - b
    for s, rr in ((-1, 0.150), (1, 0.150)):
        dot(img, cx + s * r_head * 0.38, ey, r_head * rr, (0.05, 0.04, 0.05))
    dot(img, cx - r_head * 0.30, ey - r_head * 0.09, r_head * 0.052, (1, 1, 1), 235)
    dot(img, cx + r_head * 0.46, ey - r_head * 0.08, r_head * 0.046, (1, 1, 1), 235)
    # boca
    d = ImageDraw.Draw(img)
    d.arc([cx - r_head * 0.26, ey + r_head * 0.24, cx + r_head * 0.26, ey + r_head * 0.62],
          200, 340, fill=(52, 28, 26, 205), width=max(2, int(r_head * 0.085)))


def stage_person(t):
    for a, b, x, who in STAGE:
        if a <= t < b:
            return who, x
    return None, 0.5


# ══════════════════════════════════════════════════════════════ tipografía y capas
_FONTS = {}


def font(size, kind="sans"):
    key = (size, kind)
    if key in _FONTS:
        return _FONTS[key]
    p = {"sans": "DejaVuSans.ttf", "bold": "DejaVuSans-Bold.ttf",
         "mono": "DejaVuSansMono.ttf", "serif": "DejaVuSerif.ttf"}[kind]
    f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/" + p, size)
    _FONTS[key] = f
    return f


LAYERS = [("01", "GEOGRAFÍA", 0.0), ("02", "EL DÍA", 6.0), ("03", "LA SENTENCIA", 14.0),
          ("04", "LOS RELATOS", 21.5), ("05", "LAS HIPÓTESIS", 31.0), ("06", "LA PRUEBA", 40.5),
          ("07", "A QUIÉN CONVIENE", 45.5), ("08", "EL DESPUÉS", 54.0), ("09", "CIERRE", 63.5)]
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
# chiste a pie de personaje, por secuencia (None = sin personaje)
GAG = {
    1: "el bulo: un sobre que se convierte en marea",
    2: "el espigón se estira; el que nada no llega",
    3: "tres relatos, tres hilos, mismo escenario",
    4: "la hipótesis israelí: hilos hay; titiritero, no consta",
    5: "lo que se busca con lupa: 18 sombras, 0 firmas",
    6: "quién gana qué: nadie firma",
    7: "prometer una valla y depender de la puerta del vecino",
}

_GRAD = None


def _grad_layer():
    global _GRAD
    if _GRAD is None:
        g = Image.new("L", (1, 240))
        for i in range(240):
            g.putpixel((0, i), int(150 * (i / 239) ** 1.6))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        lay.paste(Image.new("RGBA", (W, 240), (4, 5, 8, 255)), (0, H - 240), g.resize((W, 240)))
        _GRAD = lay
    return _GRAD


_SCRIMS = {}


def scrim(img, box, alpha=170, feather=60):
    key = (box, alpha, feather)
    if key not in _SCRIMS:
        x0, y0, x1, y1 = box
        lay = Image.new("L", (W, H), 0)
        ImageDraw.Draw(lay).rectangle([x0, y0, x1, y1], fill=alpha)
        _SCRIMS[key] = lay.filter(ImageFilter.GaussianBlur(feather))
    img.paste(Image.new("RGBA", (W, H), (3, 4, 6, 255)), (0, 0), _SCRIMS[key])


def layer_index(t):
    idx = 0
    for i, (_, _, s) in enumerate(LAYERS):
        if t >= s:
            idx = i
    return idx


def draw_overlay(t):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    img.alpha_composite(_grad_layer())
    d = ImageDraw.Draw(img)
    idx = layer_index(t)

    # personajes en su escenario
    who, sx = stage_person(t)
    if who:
        # halo suave: separa la figura de arcilla de la maqueta
        hx, hy_, hr = W * sx, H * 0.70, 300.0
        gl = Image.new("L", (int(hr * 2), int(hr * 2)), 0)
        ImageDraw.Draw(gl).ellipse([0, 0, hr * 2, hr * 2], fill=90)
        gl = gl.filter(ImageFilter.GaussianBlur(hr * 0.42))
        img.paste((5, 6, 9), (int(hx - hr), int(hy_ - hr)), gl)
        a = seg(t, LAYERS[idx][2] + 0.25, LAYERS[idx][2] + 0.9)
        base_y = H * 0.695
        size = 222 * (0.94 + 0.06 * a)
        character(img, who, W * sx, base_y, size, t,
                  mood="nod" if idx in (1, 7) else "idle")
        d = ImageDraw.Draw(img)
        gag = GAG.get(idx)
        if gag:
            ga = seg(t, LAYERS[idx][2] + 1.2, LAYERS[idx][2] + 2.0)
            gs = 17
            gw = d.textlength(gag, font=font(gs, "mono"))
            bx = min(max(W * sx - gw / 2 - 12, 40), W - gw - 60)
            by = min(base_y + size * 0.50, H - 186)
            d.rounded_rectangle([bx, by, bx + gw + 24, by + 32],
                                radius=7, fill=(8, 10, 14, int(190 * ga)))
            d.text((bx + 12, by + 7), gag, font=font(gs, "mono"),
                   fill=(196, 202, 216, int(235 * ga)))

    # etiqueta de identidad
    img2 = img
    d = ImageDraw.Draw(img2)
    d.text((64, 52), "CEUTA", font=font(26, "bold"), fill=(235, 236, 240, 210))
    d.text((64, 86), "maqueta esquemática · personajes de arcilla, genéricos · datos: ver créditos",
           font=font(17, "mono"), fill=(150, 155, 168, 190))

    code, name, fig, lab, src = READOUT[idx]
    x0, y0 = 64, 300
    d.text((x0, y0), f"{code}  {name}", font=font(34), fill=(210, 214, 224, 235))
    d.text((x0, y0 + 108), fig, font=font(96), fill=(248, 249, 252, 245))
    d.text((x0, y0 + 214), lab, font=font(22), fill=(190, 195, 208, 225))
    d.text((x0, y0 + 246), src, font=font(17, "mono"), fill=(130, 136, 150, 200))
    d.rectangle([x0, y0 + 288, x0 + 190, y0 + 292], fill=(150, 156, 170, 120))
    d.rectangle([x0, y0 + 288, x0 + 60 + 40 * (idx % 3), y0 + 292], fill=(232, 180, 90, 220))

    if t >= 68.2:
        tag = "FUENTES · NO PROBADO ≠ FALSO"
    else:
        tag = ["HECHO", "INTERPRETACIÓN", "NO PROBADO"][0 if idx in (0, 1, 2, 7) else (1 if idx in (3, 6) else 2)]
    tw = d.textlength(tag, font=font(17, "mono"))
    d.rectangle([W - 64 - tw - 26, 54, W - 64, 84], outline=(180, 186, 200, 110))
    d.text((W - 64 - tw - 13, 60), tag, font=font(17, "mono"), fill=(200, 205, 216, 230))

    # paneles de las secuencias con dato a la derecha
    if 45.6 <= t < 54.6:
        scrim(img, (1080, 240, W, 620), 150, 90)
        d = ImageDraw.Draw(img)
        a_ = seg(t, 46.2, 47.6)
        d.text((1230, 210), "QUIÉN GANA QUÉ", font=font(17, "mono"), fill=(160, 166, 180, int(215 * a_)))
        for i, (k, v) in enumerate([("MARRUECOS", "presión sobre Ceuta y el Sáhara"),
                                    ("ISRAEL", "un Gobierno español menos hostil"),
                                    ("PP · VOX", "el tema que les dio la mayoría"),
                                    ("RABAT", "un interlocutor más blando en Madrid")]):
            y = 268 + i * 88
            d.text((1230, y), k, font=font(24, "bold"), fill=(228, 232, 242, int(235 * a_)))
            d.text((1230, y + 30), v, font=font(23), fill=(180, 187, 202, int(220 * a_)))
        d.text((1230, 700), "ninguno de los cuatro necesitó ordenar nada",
               font=font(17, "mono"), fill=(150, 156, 170, int(200 * a_)))
    if 54.0 <= t < 63.6:
        scrim(img, (1130, 170, W, 600), 165, 90)
        d = ImageDraw.Draw(img)
        a_ = seg(t, 55.0, 56.4)
        d.text((1180, 204), "PROGRAMA 29N", font=font(17, "mono"), fill=(160, 166, 180, int(210 * a_)))
        for i, (k, v) in enumerate([("PP", "más militares en Ceuta, Melilla y Canarias"),
                                    ("VOX", "militarizar la frontera · sancionar a Rabat"),
                                    ("ART. 6 OTAN", "no cubre Ceuta ni Melilla"),
                                    ("¿QUÉ CAMBIA?", "la frontera se abrió cuando Rabat quiso")]):
            y = 250 + i * 74
            d.text((1180, y), k, font=font(22, "bold"), fill=(225, 230, 240, int(230 * a_)))
            d.text((1180, y + 26), v, font=font(22), fill=(178, 185, 200, int(215 * a_)))
    if t >= 68.2:
        scrim(img, (0, 170, W, 470), 120, 110)
        d = ImageDraw.Draw(img)
        a = seg(t, 68.4, 69.8)
        for i, ln in enumerate(["La pregunta no es quién ganó.", "Es qué se puede probar."]):
            w1 = d.textlength(ln, font=font(64))
            d.text(((W - w1) / 2, 250 + i * 80), ln, font=font(64), fill=(240, 242, 248, int(240 * a)))
        yy = H - 322
        for s in ["Fuentes: RTVE · El País · El Mundo · El Confidencial · La Sexta · infodefensa · ABC · EFE · AP",
                  "Informes citados: CNI (11 nov 2026) y Policía Nacional (13 nov 2026) · STS 814/2026",
                  "Personajes: genéricos y ficticios. Ninguna persona real. Maqueta esquemática declarada."]:
            w = d.textlength(s, font=font(17, "mono"))
            d.text(((W - w) / 2, yy), s, font=font(17, "mono"), fill=(150, 156, 170, int(210 * a)))
            yy += 30

    # subtítulo
    key = f"l{idx + 1}"
    if key in DUR_JSON:
        t0, t1 = DUR_JSON[key]["t0"], DUR_JSON[key]["t1"]
        a = seg(t, t0 - 0.15, t0 + 0.15) * (1 - seg(t, t1 + 0.05, t1 + 0.30))
        if a > 0.02:
            txt = SUBTITLES[idx]
            size = 37
            MAXW = W - 200
            while size > 26 and d.textlength(txt, font=font(size)) > MAXW:
                size -= 1
            fnt = font(size)
            lines, cur = [], ""
            if d.textlength(txt, font=fnt) > MAXW:
                for w in txt.split(" "):
                    cand = (cur + " " + w).strip()
                    if d.textlength(cand, font=fnt) <= MAXW:
                        cur = cand
                    else:
                        lines.append(cur); cur = w
                lines.append(cur)
            else:
                lines = [txt]
            y = H - 92 - (len(lines) - 1) * (size + 8)
            # banda de fondo: legibilidad sobre la maqueta
            bw = max(d.textlength(ln, font=fnt) for ln in lines)
            d.rectangle([(W - bw) / 2 - 26, y - 16, (W + bw) / 2 + 26,
                         y + len(lines) * (size + 8) + 2],
                        fill=(6, 8, 12, int(120 * a)))
            for ln in lines:
                tw = d.textlength(ln, font=fnt)
                d.text(((W - tw) / 2, y), ln, font=fnt, fill=(250, 250, 252, int(252 * a)))
                y += size + 8
    return img


def render_frame(t):
    pic = render_3d(t)
    pic = Image.fromarray((pic * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC).convert("RGBA")
    pic.alpha_composite(draw_overlay(t))
    return pic.convert("RGB")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "stills":
        os.makedirs(os.path.join(HERE, "stills2"), exist_ok=True)
        for a in sys.argv[2:]:
            render_frame(float(a)).save(os.path.join(HERE, "stills2", f"t{float(a):05.2f}.jpg"), quality=93)
            print("still", a)
    else:
        print("DUR", DUR)
