#!/usr/bin/env python3
"""
CEUTA v5 — render de fotogramas, en paralelo y con reanudación.

    python3 render.py frames <dir> [--fps 24] [--from 0] [--to N]
    python3 render.py still <t> [<t> ...] --out <dir>
"""
import argparse
import os
import sys
import time
from multiprocessing import Pool

import scenes

FPS = 24


def one(args):
    i, outdir, fps = args
    t = i / fps
    p = os.path.join(outdir, f"f{i:05d}.jpg")
    if os.path.exists(p) and os.path.getsize(p) > 2000:
        return 0
    im = scenes.render(t)
    im.save(p, quality=93, optimize=False, subsampling=1)
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode")
    ap.add_argument("target")
    ap.add_argument("times", nargs="*", type=float)
    ap.add_argument("--fps", type=int, default=FPS)
    ap.add_argument("--from", dest="frm", type=int, default=0)
    ap.add_argument("--to", dest="to", type=int, default=0)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()

    if a.mode == "still":
        os.makedirs(a.target, exist_ok=True)
        for t in a.times:
            scenes.render(t).save(os.path.join(a.target, f"t_{t:.2f}.jpg"), quality=93)
        return

    total = int(round(scenes.DUR * a.fps))
    hi = a.to or total
    jobs = [(i, a.target, a.fps) for i in range(a.frm, hi)]
    os.makedirs(a.target, exist_ok=True)
    t0 = time.time()
    done = 0
    with Pool(a.workers) as pool:
        for n, made in enumerate(pool.imap_unordered(one, jobs, chunksize=12), 1):
            done += made
            if n % 200 == 0:
                el = time.time() - t0
                print(f"{n}/{len(jobs)}  {el / n * 1000:.0f} ms/f  ·  faltan {el / n * (len(jobs) - n) / 60:.1f} min",
                      flush=True)
    print(f"hecho: {done} fotogramas nuevos de {len(jobs)} en {(time.time() - t0) / 60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
