#!/usr/bin/env python3
"""
CEUTA — motor v3: maqueta 3D con costa reconocible, proyector de etiquetas,
gráficos y personajes de arcilla. Todo determinista: render(t) -> RGB 1920x1080.

Se apoya en la lección de v2:
  · La arcilla se dibuja con sprites esféricos precalculados (rápido y suave).
  · Nada de personas reales: figuras genéricas por oficio.
  · El mapa es una maqueta declarada: geometría esquemática, no un plano.
"""
import json, math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 24
W, H = 1920, 1080
RW, RH = 960, 540            # resolución interna de la maqueta

# ─────────────────────────────────────────────── utilidades numéricas
def ease(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def seg(t, a, b):
    if b <= a:
        return 1.0 if t >= b else 0.0
    return min(max((t - a) / (b - a), 0.0), 1.0)


def ramp(t, keys):
    """Interpolación suave por tramos: keys = [(t0, v0), (t1, v1), ...] con v escalar."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (ta, va), (tb, vb) in zip(keys, keys[1:]):
        if ta <= t <= tb:
            return va + (vb - va) * ease(seg(t, ta, tb))
    return keys[-1][1]


def cnoise(t, seed=0.0):
    return (math.sin(t * 7.3 + seed) * 0.5 + math.sin(t * 13.7 + seed * 2.1) * 0.3
            + math.sin(t * 23.1 + seed * 3.7) * 0.2)


# ─────────────────────────────────────────────── el mundo: Ceuta, mejor
# Coordenadas normalizadas (0..1). x → este, z → sur.
# Norte arriba (z crece hacia el sur), este a la derecha (x crece hacia el este).
# Ceuta: cinta diagonal del suroeste (frontera) al noreste (Almina), con la bahía en el cuello.
CEUTA_POLY = [
    (0.215, 0.700), (0.235, 0.640), (0.270, 0.585), (0.310, 0.530),
    (0.352, 0.482), (0.396, 0.436), (0.440, 0.396),
    (0.472, 0.358), (0.512, 0.328), (0.556, 0.302), (0.602, 0.278),
    (0.650, 0.260), (0.700, 0.248), (0.752, 0.244), (0.802, 0.252),
    (0.846, 0.272), (0.880, 0.302), (0.900, 0.338), (0.886, 0.372),
    (0.854, 0.400), (0.810, 0.418), (0.762, 0.420), (0.714, 0.412),
    (0.670, 0.396), (0.628, 0.370), (0.588, 0.342),
    (0.552, 0.380), (0.514, 0.418), (0.472, 0.452), (0.428, 0.486),
    (0.384, 0.520), (0.340, 0.554), (0.296, 0.590), (0.258, 0.626),
    (0.228, 0.664),
]
MOROCCO_POLY = [
    (0.000, 0.560), (0.062, 0.596), (0.110, 0.638), (0.152, 0.672),
    (0.186, 0.706), (0.206, 0.748), (0.232, 0.786), (0.258, 0.830),
    (0.278, 0.878), (0.296, 0.930), (0.320, 1.000), (0.000, 1.000),
]


def _poly_mask(N, poly):
    m = Image.new("L", (N, N), 0)
    ImageDraw.Draw(m).polygon([(x * (N - 1), z * (N - 1)) for x, z in poly], fill=255)
    return np.asarray(m) > 127


def build_world(N=300, seed=17):
    rng = np.random.default_rng(seed)
    land = _poly_mask(N, CEUTA_POLY)
    mor = _poly_mask(N, MOROCCO_POLY)
    X, Z = np.meshgrid(np.arange(N, dtype=np.float64), np.arange(N, dtype=np.float64), indexing="xy")
    xn, zn = X / N, Z / N

    # colinas: Hacho al este, García Aldave al norte, altura de relleno en el istmo
    def hill(cx, cz, r, h):
        return h * np.exp(-(((xn - cx) ** 2 + (zn - cz) ** 2) / (r * r)))

    terrain = (hill(0.795, 0.310, 0.062, 5.8)      # Monte Hacho
               + hill(0.640, 0.280, 0.080, 3.0)    # García Aldave
               + hill(0.400, 0.520, 0.080, 1.5)    # lomas del suroeste
               + hill(0.120, 0.780, 0.150, 2.6)    # costa marroquí
               + hill(0.040, 0.640, 0.130, 2.2))
    h = np.where(land, 1.0 + terrain, np.where(mor, 1.0 + terrain * 0.8, 0.0))

    # manzanas: rejilla irregular, más densa en el centro urbano
    urban = land & (np.hypot((xn - 0.395) * 1.15, (zn - 0.470) * 1.45) < 0.135)
    urban |= land & (np.hypot((xn - 0.300) * 1.7, (zn - 0.600) * 1.7) < 0.055)
    block = ((X.astype(int) % 4) < 3) & ((Z.astype(int) % 5) < 4)
    build = urban & block
    n1 = rng.random((N, N))
    hb = 1.0 + 1.5 + np.floor(n1 * 2.5)
    hb = np.where(rng.random((N, N)) > 0.93, hb + 2 + np.floor(n1 * 4), hb)  # torres
    mor_build = mor & block & (rng.random((N, N)) < 0.55)
    hb2 = 1.0 + np.floor(rng.random((N, N)) * 2.0)
    h = np.where(mor_build, np.maximum(h, hb2), h)
    h = np.where(build, np.maximum(h, hb), h)
    h = np.where(land & ~build, np.maximum(h, 1.0), h)

    # puerto: dársena al norte del istmo
    port = land & (xn > 0.470) & (xn < 0.560) & (zn > 0.330) & (zn < 0.372)
    h = np.where(port, 1.0, h)

    # espigón del Tarajal: brazo de hormigón en el agua, al sur de la playa
    bw = np.zeros((N, N), bool)
    for i in range(int(N * 0.19), int(N * 0.29)):          # columnas = x
        r = int(N * (0.712 + 0.030 * math.sin(i * 0.30)))  # filas = z
        if 0 <= r < N - 2:
            bw[r, i] = True
            bw[r + 1, i] = True
            bw[r + 2, i] = True
    h = np.where(bw, 1.0, h)

    slab = (land | mor | bw).copy()
    for _ in range(7):
        sh = slab.copy()
        sh[1:, :] |= slab[:-1, :]; sh[:-1, :] |= slab[1:, :]
        sh[:, 1:] |= slab[:, :-1]; sh[:, :-1] |= slab[:, 1:]
        slab = sh

    # el mundo se guarda con z creciendo hacia el NORTE (así la cámara mira desde el sur
    # y el mapa sale con el norte arriba y el este a la derecha)
    land = np.flipud(land); mor = np.flipud(mor); h = np.flipud(h)
    bw = np.flipud(bw); slab = np.flipud(slab); port = np.flipud(port)
    urban = np.flipud(urban); build = np.flipud(build)
    Z = N - 1 - Z
    poi = dict(tarajal=(0.250, 0.660), city=(0.430, 0.470), hacho=(0.790, 0.300),
               port=(0.500, 0.345), border=(0.222, 0.690))
    poi = {k: (x, 1.0 - z) for k, (x, z) in poi.items()}
    return dict(N=N, X=X, Z=Z, land=land, mor=mor, h=h, bw=bw, slab=slab,
                port=port, build=build, urban=urban,
                # puntos de interés en coords normalizadas (x, z, altura)
                poi=poi)


WORLD = build_world()


# ─────────────────────────────────────────────── cámara y proyección
# cam = dict(az, el, scale, tx, tz, cx)  (mismo esquema que v2)
def cam_basis(cam):
    az, el = cam["az"], cam["el"]
    camdir = np.array([math.sin(az) * math.cos(el), math.sin(el), math.cos(az) * math.cos(el)])
    fwd = -camdir
    right = np.cross(np.array([0.0, 1.0, 0.0]), fwd)
    right /= np.linalg.norm(right) + 1e-9
    up = np.cross(fwd, right)
    return camdir, right, up


def project(cam, x, z, hgt=0.0):
    """Punto del mundo (coords normalizadas 0..1) → píxel en la maqueta RWxRH."""
    Wd = WORLD
    N = Wd["N"]
    camdir, right, up = cam_basis(cam)
    # misma transformación que el splat: se usa la rejilla de celdas como espacio
    px = x * (N - 1) - N / 2.0 - cam.get("tx", 0.0)
    pz = z * (N - 1) - N / 2.0 - cam.get("tz", 0.0)
    u = px * right[0] + pz * right[2]
    v = px * up[0] + pz * up[2] + hgt * 0.62 * up[1]
    sx = u * cam["scale"] + RW * cam.get("cx", 0.5)
    sy = -v * cam["scale"] + RH * cam.get("cy", 0.5)
    return sx, sy


# ─────────────────────────────────────────────── splat
def splat(cam, light=None, ground=None):
    """Devuelve (rgb float32 RWxRHx3, máscara de relleno) de la maqueta."""
    Wd = WORLD
    N = Wd["N"]
    X, Z, hh, land, mor = Wd["X"], Wd["Z"], Wd["h"], Wd["land"], Wd["mor"]
    camdir, right, up = cam_basis(cam)
    Px, Pz = (X - N / 2.0) - cam.get("tx", 0.0), (Z - N / 2.0) - cam.get("tz", 0.0)
    u = Px * right[0] + Pz * right[2]
    v0 = Px * up[0] + Pz * up[2]
    d0 = Px * camdir[0] + Pz * camdir[2]
    scale, cx, cy = cam["scale"], cam.get("cx", 0.5), cam.get("cy", 0.5)
    step_h = 0.60

    scr_h = np.full((RH, RW), -1e9, np.float32)
    scr_d = np.full((RH, RW), -1e9, np.float32)
    scr_land = np.zeros((RH, RW), bool)
    scr_mor = np.zeros((RH, RW), bool)
    scr_bw = np.zeros((RH, RW), bool)

    UR, VR, DR = u.ravel(), v0.ravel(), d0.ravel()
    LR, MR, BR = land.ravel(), mor.ravel(), Wd["bw"].ravel()
    maxk = int(hh.max())
    for k in range(0, maxk + 1):
        m = ((hh >= k) & (hh >= 1)).ravel()
        idx = np.flatnonzero(m)
        if idx.size == 0:
            continue
        vx = UR[idx] * scale + RW * cx
        vy = -(VR[idx] + k * step_h * up[1]) * scale + RH * cy
        ix = np.round(vx).astype(np.int32)
        iy = np.round(vy).astype(np.int32)
        rr = max(1, int(round(scale * 0.75)))
        ok = (ix > rr) & (ix < RW - 1 - rr) & (iy > rr) & (iy < RH - 1 - rr)
        idx, ix, iy = idx[ok], ix[ok], iy[ok]
        if idx.size == 0:
            continue
        d = (DR[idx] + k * 0.02).astype(np.float32)
        offs = [(dx, dy) for dx in range(-rr, rr + 1) for dy in range(-rr, rr + 1)
                if dx * dx + dy * dy <= rr * rr + rr]
        for dx, dy in offs:
            px, py = ix + dx, iy + dy
            sel = d >= scr_d[py, px]
            if not sel.any():
                continue
            pys, pxs, ds, si = py[sel], px[sel], d[sel], idx[sel]
            scr_d[pys, pxs] = ds
            scr_h[pys, pxs] = k * step_h
            scr_land[pys, pxs] = LR[si]
            scr_mor[pys, pxs] = MR[si]
            scr_bw[pys, pxs] = BR[si]

    filled = scr_d > -1e8
    yh = np.where(filled, scr_h, 0.0)
    yy, xx = np.mgrid[0:RH, 0:RW].astype(np.float32)
    gy, gx = np.gradient(yh.astype(np.float32))
    nrm = np.stack([-gx * 1.1, -gy * 1.1, np.ones_like(gx)], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True) + 1e-6
    key = np.array([-0.42, 0.86, -0.30], np.float32); key /= np.linalg.norm(key)
    lam = np.clip((nrm * key).sum(-1), 0, 1)

    albedo = np.zeros((RH, RW, 3), np.float32)
    albedo[filled] = (0.052, 0.060, 0.076)                       # agua
    albedo[filled & scr_land] = (0.945, 0.945, 0.930)            # Ceuta
    albedo[filled & scr_mor] = (0.640, 0.625, 0.585)             # costa marroquí, más mate
    albedo[filled & scr_bw] = (0.800, 0.805, 0.800)              # espigón
    if ground is not None:
        albedo = np.where((ground[..., None] > 0.01) & filled[..., None],
                          albedo * (1 - ground[..., None]) + ground[..., None] * np.array([0.9, 0.9, 0.92], np.float32),
                          albedo)

    house = 0.48 + 0.62 * lam
    img = np.where(filled[..., None], house[..., None] * albedo, 0.0)

    if light is not None:
        # la luz nace como campo sobre la rejilla del mundo y se rasteriza con el mismo splat
        lc, li = light
        lw = np.zeros((RH, RW), np.float32)
        LIf = li.ravel().astype(np.float32)
        for k in range(0, maxk + 1):
            m = ((hh >= k) & (hh >= 1)).ravel()
            idx = np.flatnonzero(m)
            if idx.size == 0:
                continue
            vx = UR[idx] * scale + RW * cx
            vy = -(VR[idx] + k * step_h * up[1]) * scale + RH * cy
            ix = np.round(vx).astype(np.int32); iy = np.round(vy).astype(np.int32)
            ok = (ix > 1) & (ix < RW - 2) & (iy > 1) & (iy < RH - 2)
            np.maximum.at(lw, (iy[ok], ix[ok]), LIf[idx[ok]])
        li = lw
        img = img + (np.array(lc, np.float32) * li[..., None]) * albedo * 1.9

    # fondo con halo
    bg = np.zeros((RH, RW, 3), np.float32); bg[:] = (0.019, 0.022, 0.030)
    bg += (np.exp(-(((xx - RW * .38) ** 2 + (yy - RH * .20) ** 2) / (RW * RH * .10)))[..., None]
           * np.array([0.085, 0.090, 0.110], np.float32))
    img = np.where(filled[..., None], img, bg)

    if filled.any():
        ys_, xs_ = np.nonzero(filled)
        cx_, cy_ = xs_.mean(), ys_.max()
        rad = max(RW * 0.32, ys_.max() - ys_.min())
        hal = np.exp(-(((xx - cx_) ** 2) * 0.5 + ((yy - cy_) ** 2) * 2.2) / (rad * rad * 0.26))
        img += (hal * ~filled)[..., None] * np.array([0.050, 0.055, 0.070], np.float32)

    # foco: desenfoque por profundidad + bloom + viñeta
    img = np.clip(img, 0, 8.0)
    dd = scr_d.copy()
    dmin, dmax = dd[filled].min(), dd[filled].max()
    far = (dd - dmin) / (dmax - dmin + 1e-6); far[~filled] = 1.0
    small = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    blur = np.asarray(small.filter(ImageFilter.GaussianBlur(1.7)), np.float32) / 255.0
    sharp = np.clip(img, 0, 1)
    bm = np.clip(1.0 - far, 0, 1) ** 1.4
    out = sharp * (1 - bm[..., None] * 0.70) + blur * (bm[..., None] * 0.70)
    b = np.clip(out - 0.60, 0, None)
    bimg = Image.fromarray((np.clip(b, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(7))
    out = np.clip(out + np.asarray(bimg, np.float32) / 255.0, 0, 1)
    r = np.sqrt(((xx - RW / 2) / (RW / 2)) ** 2 + ((yy - RH / 2) / (RH / 2)) ** 2)
    out *= (1.0 - 0.55 * np.clip(r - 0.30, 0, 3) ** 1.3)[..., None]
    out *= 1.25
    return np.clip(out, 0, 1), filled


# ─────────────────────────────────────────────── personajes de arcilla
_SUP = {}


def _sphere_sprite(R):
    if R in _SUP:
        return _SUP[R]
    yy, xx = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32)
    d = np.sqrt(xx ** 2 + yy ** 2) / R
    alpha = np.clip((1.0 - d) * R * 1.4, 0, 1) ** 0.7
    z = np.sqrt(np.clip(1 - d ** 2, 0, 1))
    nrm = np.stack([xx / R, yy / R, z], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True) + 1e-6
    L = np.array([-0.45, -0.62, 0.65], np.float32); L /= np.linalg.norm(L)
    lam = np.clip((nrm * L).sum(-1), 0, 1)
    rim = np.clip(1.0 - nrm[..., 2], 0, 1) ** 2.2
    shade = 0.36 + 0.82 * lam
    spec = np.clip((nrm * np.array([-0.3, -0.4, 0.86], np.float32)).sum(-1), 0, 1) ** 22
    rgb = np.stack([shade, shade, shade], -1)
    rgb = rgb + (rim * 0.20)[..., None] * np.array([0.55, 0.35, 0.25], np.float32)
    rgb = rgb + spec[..., None] * 0.26
    _SUP[R] = (rgb.astype(np.float32), alpha.astype(np.float32))
    return _SUP[R]


def clay(img, x, y, r, color, alpha=1.0, bob=0.0):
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
    rgba = np.concatenate([np.clip(sub, 0, 1), np.clip(aa, 0, 1)], axis=-1)
    img.alpha_composite(Image.fromarray((rgba * 255).astype(np.uint8), "RGBA"), (xa, ya))


def dot(img, x, y, r, fill, alpha=255):
    ImageDraw.Draw(img).ellipse([int(x - r), int(y - r), int(x + r), int(y + r)],
                                fill=(int(fill[0] * 255), int(fill[1] * 255), int(fill[2] * 255), int(alpha)))


def cap(img, x0, y0, x1, y1, w, fill, alpha=255):
    d = ImageDraw.Draw(img)
    col = (int(fill[0] * 255), int(fill[1] * 255), int(fill[2] * 255), int(alpha))
    d.line([x0, y0, x1, y1], fill=col, width=max(2, int(w)))
    r = w / 2.0
    for x, y in ((x0, y0), (x1, y1)):
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)


PAL = {
    "censor":    ((0.86, 0.55, 0.42), (0.30, 0.36, 0.52), (0.94, 0.78, 0.32)),
    "pick":      ((0.80, 0.52, 0.40), (0.24, 0.28, 0.34), (0.70, 0.70, 0.74)),
    "puppet":    ((0.90, 0.66, 0.52), (0.16, 0.16, 0.20), (0.90, 0.88, 0.84)),
    "poli":      ((0.84, 0.60, 0.46), (0.22, 0.34, 0.44), (0.86, 0.90, 0.96)),
    "mayor":     ((0.88, 0.60, 0.46), (0.42, 0.30, 0.26), (0.92, 0.86, 0.70)),
    "jueza":     ((0.90, 0.66, 0.54), (0.10, 0.10, 0.12), (0.94, 0.94, 0.92)),
    "portavoz":  ((0.82, 0.58, 0.44), (0.28, 0.30, 0.38), (0.88, 0.86, 0.80)),
}


def character(img, who, cx, cy, size, t, mood="idle", prop=None):
    skin, cloth, acc = PAL[who]
    phase = {"censor": 1, "pick": 2, "puppet": 3, "poli": 4, "mayor": 5, "jueza": 6, "portavoz": 7}[who]
    bob = cnoise(t * 1.1, phase) * 0.5
    if mood == "nod":
        bob -= abs(math.sin(t * 6.0)) * 0.35
    if mood == "talk":
        bob -= abs(math.sin(t * 3.4)) * 0.18
    b = bob * size * 0.012
    r_head = size * 0.150
    hip = cy + size * 0.10
    foot = cy + size * 0.44
    sho = cy - size * 0.05
    hy = cy - size * 0.26
    dark = tuple(c * 0.62 for c in cloth)

    ImageDraw.Draw(img).ellipse([cx - size * 0.26, foot - size * 0.035,
                                 cx + size * 0.26, foot + size * 0.035], fill=(6, 7, 10, 90))
    for sx_ in (-1, 1):
        cap(img, cx + sx_ * size * 0.085, hip, cx + sx_ * size * 0.105, foot - size * 0.02,
            size * 0.085, dark)
        cap(img, cx + sx_ * size * 0.105, foot - size * 0.02, cx + sx_ * size * 0.150, foot,
            size * 0.075, (0.10, 0.10, 0.12))

    cap(img, cx, hy + r_head * 0.30 - b, cx, sho + size * 0.06 - b, size * 0.075, skin)
    tw = size * 0.150
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([cx - tw, sho - b, cx + tw, hip + size * 0.02 - b],
                        radius=int(tw * 0.85),
                        fill=(int(cloth[0] * 255), int(cloth[1] * 255), int(cloth[2] * 255), 255))
    clay(img, cx, sho + size * 0.015 - b, tw * 1.02, cloth, 1.0)
    clay(img, cx, (sho + hip) / 2 - b, tw * 1.10, cloth, 1.0)

    sway = math.sin(t * 2.2) * 0.05
    arms = []
    for s in (-1, 1):
        ax0 = cx + s * tw * 0.92
        ax1 = cx + s * tw * 1.16
        ay1 = hip - size * 0.01 + s * sway * size
        cap(img, ax0, sho + size * 0.02 - b, ax1, ay1, size * 0.070, cloth)
        clay(img, ax1, ay1, size * 0.048, skin, 1.0)
        arms.append((ax1, ay1))

    clay(img, cx, hy - b, r_head, skin, 1.0)

    if who == "censor":        # gorra y sobres que se multiplican
        d.ellipse([cx - r_head * 1.02, hy - r_head * 0.95 - b, cx + r_head * 1.02, hy - r_head * 0.28 - b],
                  fill=(int(acc[0] * 255), int(acc[1] * 255), int(acc[2] * 255), 250))
        d.rectangle([cx - r_head * 0.20, hy - r_head * 0.34 - b, cx + r_head * 1.10, hy - r_head * 0.20 - b],
                    fill=(int(acc[0] * 200), int(acc[1] * 200), int(acc[2] * 200), 250))
        n = 1 + int(6 * ease(prop if prop is not None else 0.0))
        w_, h_ = size * 0.125, size * 0.085
        for i in range(n):
            k = i / 6.0
            ex = cx + size * 0.30 + k * size * 0.62
            ey = hip + size * 0.02 - k * size * 0.34 + math.sin(t * 1.3 + i) * size * 0.012
            lay = Image.new("RGBA", (int(w_) + 6, int(h_) + 6), (0, 0, 0, 0))
            dl = ImageDraw.Draw(lay)
            dl.rectangle([3, 3, 3 + w_, 3 + h_], fill=(246, 243, 235, 248), outline=(188, 183, 172, 255))
            dl.line([3, 3, 3 + w_ * 0.5, 3 + h_ * 0.55], fill=(196, 190, 178, 255), width=2)
            dl.line([3 + w_, 3, 3 + w_ * 0.5, 3 + h_ * 0.55], fill=(196, 190, 178, 255), width=2)
            lay = lay.rotate(-14 + (i % 3) * 12, resample=Image.BICUBIC,
                             center=(3 + w_ / 2, 3 + h_ / 2))
            img.alpha_composite(lay, (int(ex - w_ / 2) - 3, int(ey - h_ / 2) - 3))

    elif who == "pick":        # pasamontañas y espigón
        clay(img, cx, hy - r_head * 0.16 - b, r_head * 1.06, acc, 1.0)
        d.rectangle([cx - r_head * 0.72, hy - r_head * 0.42 - b, cx + r_head * 0.72, hy - r_head * 0.10 - b],
                    fill=(int(skin[0] * 235), int(skin[1] * 235), int(skin[2] * 235), 255))

    elif who == "puppet":      # chistera, brazo alto con la cruz y marionetas
        hw, hh_ = r_head * 0.60, r_head * 1.05
        brim = hy - r_head * 0.88 - b
        top = brim - hh_
        d.rounded_rectangle([cx - hw, top, cx + hw, brim], radius=int(hw * 0.30), fill=(238, 234, 226, 250))
        d.ellipse([cx - hw * 1.55, brim - hw * 0.26, cx + hw * 1.55, brim + hw * 0.26],
                  fill=(226, 222, 214, 250))
        bx_ = cx + tw * 1.32
        by_ = sho - size * 0.215 - b
        cap(img, cx + tw * 0.92, sho + size * 0.02 - b, bx_, by_, size * 0.070, cloth)
        clay(img, bx_, by_, size * 0.048, skin, 1.0)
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

    elif who == "poli":        # lupa
        lx, ly = arms[1][0] + size * 0.085, arms[1][1] - size * 0.105
        cap(img, arms[1][0], arms[1][1] - size * 0.02, lx - size * 0.035, ly + size * 0.045,
            size * 0.028, (0.42, 0.36, 0.30))
        clay(img, lx, ly, size * 0.088, (0.72, 0.86, 1.0), 0.30)
        d.ellipse([lx - size * 0.090, ly - size * 0.090, lx + size * 0.090, ly + size * 0.090],
                  outline=(214, 224, 240, 240), width=max(3, int(size * 0.016)))
        dot(img, lx - size * 0.030, ly - size * 0.036, size * 0.020, (1, 1, 1), 120)

    elif who == "mayor":       # sombrero de fieltro y maletín
        brim = hy - r_head * 0.82 - b
        d.ellipse([cx - r_head * 1.18, brim - r_head * 0.16, cx + r_head * 1.18, brim + r_head * 0.18],
                  fill=(58, 44, 40, 245))
        d.rounded_rectangle([cx - r_head * 0.62, brim - r_head * 0.78, cx + r_head * 0.62, brim + r_head * 0.02],
                            radius=int(r_head * 0.22), fill=(74, 56, 50, 245))
        d.rectangle([cx - r_head * 0.62, brim - r_head * 0.22, cx + r_head * 0.62, brim - r_head * 0.10],
                    fill=(126, 96, 72, 245))
        bx, by = arms[0][0] - size * 0.045, arms[0][1] + size * 0.035
        bw_, bh_ = size * 0.175, size * 0.125
        d.rounded_rectangle([bx - bw_ / 2, by - bh_ / 2, bx + bw_ / 2, by + bh_ / 2],
                            radius=int(size * 0.018), fill=(122, 88, 56, 250))
        d.arc([bx - bw_ * 0.20, by - bh_ * 0.82, bx + bw_ * 0.20, by - bh_ * 0.28],
              200, 340, fill=(196, 178, 138, 235), width=max(2, int(size * 0.014)))

    elif who == "jueza":       # toga, puños blancos y mazo
        d.line([cx - tw * 0.55, sho, cx, hip + size * 0.06], fill=(30, 30, 34, 200), width=3)
        d.line([cx + tw * 0.55, sho, cx, hip + size * 0.06], fill=(30, 30, 34, 200), width=3)
        d.rectangle([cx - tw * 0.30, sho + size * 0.005 - b, cx + tw * 0.30, sho + size * 0.055 - b],
                    fill=(238, 238, 236, 245))                      # puños / cuello
        # mazo en la mano derecha
        mx, my = arms[1][0], arms[1][1]
        d.line([mx, my, mx + size * 0.075, my - size * 0.115], fill=(150, 118, 82, 245),
               width=max(3, int(size * 0.020)))
        d.rounded_rectangle([mx + size * 0.020, my - size * 0.175, mx + size * 0.120, my - size * 0.100],
                            radius=int(size * 0.014), fill=(168, 132, 92, 250))

    elif who == "portavoz":    # atril con papeles
        pw = size * 0.26
        d.polygon([(cx - pw, foot), (cx + pw, foot), (cx + pw * 0.62, hip + size * 0.02),
                   (cx - pw * 0.62, hip + size * 0.02)], fill=(64, 58, 52, 250))
        d.rectangle([cx - pw * 0.66, hip + size * 0.005, cx + pw * 0.66, hip + size * 0.045],
                    fill=(84, 76, 68, 252))
        d.rectangle([cx - size * 0.075, hip - size * 0.035, cx + size * 0.075, hip + size * 0.008],
                    fill=(240, 238, 232, 250))

    # ojos y boca, siempre encima
    ey = hy - r_head * 0.08 - b
    for s in (-1, 1):
        dot(img, cx + s * r_head * 0.38, ey, r_head * 0.150, (0.05, 0.04, 0.05))
    dot(img, cx - r_head * 0.30, ey - r_head * 0.09, r_head * 0.052, (1, 1, 1), 235)
    dot(img, cx + r_head * 0.46, ey - r_head * 0.08, r_head * 0.046, (1, 1, 1), 235)
    d = ImageDraw.Draw(img)
    d.arc([cx - r_head * 0.26, ey + r_head * 0.24, cx + r_head * 0.26, ey + r_head * 0.62],
          200, 340, fill=(52, 28, 26, 205), width=max(2, int(r_head * 0.085)))



# ─────────────────────────────────────────────── proyector de etiquetas
def project_layer(t, cam, labels, scale, draw, anchor_hooks=None):
    """Proyecta etiquetas 2D ancladas al mundo 3D.

    labels: [(x, z, h, t0, t1, fn)] en coords normalizadas.
    fn(d, px, py, alpha, dist_px) dibuja. El trazo va de la etiqueta al punto del mapa.
    """
    out = []
    for (x, z, hgt, t0, t1, fn) in labels:
        a = seg(t, t0, t0 + 0.45) * (1 - seg(t, t1 - 0.35, t1))
        if a <= 0.01:
            continue
        px, py = project(cam, x, z, hgt)
        dist = math.hypot(px - RW * 0.5, py - RH * 0.5)
        out.append((dist, px, py, a, fn))
    return out


# ─────────────────────────────────────────────── gráficos
def bar_chart(d, x, y, w, h, rows, t, t0, t1, unit="", fs=20, gap=14):
    """Barras horizontales que crecen. rows = [(etiqueta, valor, color, nota)]"""
    vmax = max(max(r[1] for r in rows), 1e-6)
    n = len(rows)
    rowh = min(h / n, 62)
    for i, (lab, val, col, nota) in enumerate(rows):
        ay = y + i * rowh
        a = seg(t, t0 + i * 0.10, t0 + i * 0.10 + 0.5)
        if a <= 0.01:
            continue
        grow = ease(seg(t, t0 + 0.1, t1)) ** 0.7
        bwid = (w - 210) * (val / vmax) * grow
        c = tuple(int(v * 255) for v in col)
        d.text((x, ay), lab, font=font(fs, "bold"), fill=(228, 232, 242, int(235 * a)))
        d.rectangle([x + 150, ay + 2, x + 150 + max(2, bwid), ay + 2 + rowh * 0.40],
                    fill=c + (int(235 * a),))
        txt = f"{val:,.0f}".replace(",", ".") + unit
        tw = d.textlength(txt, font=font(fs, "mono"))
        d.text((x + w - tw, ay), txt, font=font(fs, "mono"),
               fill=(214, 220, 232, int(240 * a)))
        if nota:
            d.text((x, ay + rowh * 0.56), nota, font=font(fs - 6, "mono"),
                   fill=(150, 156, 172, int(212 * a)))


def counter(d, x, y, value, t, t0, t1, size=110, fmt="{:,}", suffix="", col=(246, 248, 252)):
    a = seg(t, t0, t0 + 0.4)
    if a <= 0.01:
        return
    v = value * (ease(seg(t, t0, t1)) ** 0.55)
    s = fmt.format(int(v)).replace(",", ".") + suffix
    d.text((x, y), s, font=font(size, "bold"), fill=col + (int(245 * a),))


def card(d, x, y, w, h, title, lines, t, t0, t1, accent=(232, 180, 90), fs=22):
    a = seg(t, t0, t0 + 0.45) * (1 - seg(t, t1 - 0.4, t1))
    if a <= 0.01:
        return
    d.rounded_rectangle([x, y, x + w, y + h], radius=14,
                        fill=(10, 12, 18, int(196 * a)), outline=(70, 76, 92, int(150 * a)))
    d.rectangle([x, y, x + 5, y + h], fill=accent + (int(230 * a),))
    d.text((x + 26, y + 20), title, font=font(fs, "bold"), fill=(240, 242, 248, int(240 * a)))
    yy = y + 26 + fs * 1.35
    for ln in lines:
        for sub in wrap(d, ln, fs - 2, w - 52):
            d.text((x + 26, yy), sub, font=font(fs - 2), fill=(196, 202, 216, int(225 * a)))
            yy += (fs - 2) * 1.45


def chip(d, x, y, txt, t, t0, t1, col=(232, 180, 90), fs=18):
    a = seg(t, t0, t0 + 0.35) * (1 - seg(t, t1 - 0.3, t1))
    if a <= 0.01:
        return
    w = d.textlength(txt, font=font(fs, "mono")) + 26
    d.rounded_rectangle([x, y, x + w, y + fs + 14], radius=(fs + 14) / 2,
                        fill=(8, 10, 14, int(180 * a)), outline=col + (int(160 * a),))
    d.text((x + 13, y + 6), txt, font=font(fs, "mono"), fill=col + (int(240 * a),))


def grade_badge(d, x, y, letter, col=(232, 180, 90), fs=64):
    """Nota de una hipótesis: A/B/C/D en caja."""
    w = h = fs + 22
    d.rounded_rectangle([x, y, x + w, y + h], radius=10,
                        fill=(12, 14, 20, 235), outline=col + (220,))
    d.text((x + w / 2 - d.textlength(letter, font=font(fs, "bold")) / 2, y + 8),
           letter, font=font(fs, "bold"), fill=col + (250,))


# ─────────────────────────────────────────────── tipografía
_FONTS = {}
FONT_FILES = {
    "sans": "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "bold": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "mono": "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "serif": "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    "cond": "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "condb": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
}


def font(size, kind="sans"):
    key = (size, kind)
    if key not in _FONTS:
        path = FONT_FILES.get(kind, FONT_FILES["sans"])
        try:
            _FONTS[key] = ImageFont.truetype(path, size)
        except Exception:
            _FONTS[key] = ImageFont.load_default()
    return _FONTS[key]


def textlen(d, s, size, kind="sans"):
    return d.textlength(s, font=font(size, kind))


def wrap(d, s, size, maxw, kind="sans"):
    words, lines, cur = s.split(" "), [], ""
    for w in words:
        cand = (cur + " " + w).strip()
        if d.textlength(cand, font=font(size, kind)) <= maxw or not cur:
            cur = cand
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


def scrim(img, box, alpha=170, feather=70):
    x0, y0, x1, y1 = box
    w, h = int(x1 - x0), int(y1 - y0)
    if w <= 0 or h <= 0:
        return
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rectangle([feather, feather, w - feather, h - feather], fill=alpha)
    m = m.filter(ImageFilter.GaussianBlur(feather * 0.55))
    img.paste((4, 5, 8), (int(x0), int(y0)), m)


def autofit(cam, fill_w=0.62, fill_h=0.62, cx=0.5, cy=0.5, pts=None):
    """Ajusta escala y centro para que el mapa ocupe fill_* del cuadro."""
    Wd = WORLD
    N = Wd["N"]
    if pts is None:
        m = Wd["land"] | Wd["bw"]          # encuadre sobre Ceuta; Marruecos sale de cuadro
        ii, jj = np.nonzero(m)
        pts = [(jj[k] / N, ii[k] / N) for k in range(0, len(ii), max(1, len(ii) // 4000))]
    camdir, right, up = cam_basis(cam)
    us, vs = [], []
    for (x, z) in pts:
        px = x * (N - 1) - N / 2.0 - cam.get("tx", 0.0)
        pz = z * (N - 1) - N / 2.0 - cam.get("tz", 0.0)
        us.append(px * right[0] + pz * right[2])
        vs.append(px * up[0] + pz * up[2])
    us, vs = np.array(us), np.array(vs)
    w = us.max() - us.min()
    h = vs.max() - vs.min()
    scale = min(RW * fill_w / max(w, 1e-6), RH * fill_h / max(h, 1e-6))
    c = dict(cam)
    c["scale"] = float(scale)
    # centrar el bbox en el punto (cx, cy) del cuadro
    c["cx"] = cx - (us.mean() * scale) / RW
    c["cy"] = cy + (vs.mean() * scale) / RH
    return c
