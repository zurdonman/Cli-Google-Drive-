#!/usr/bin/env python3
"""
Render de fotogramas en paralelo (2 núcleos). Cada proceso hereda el mundo por fork,
así que la memoria no se duplica en la práctica.
Uso: python3 render_frames.py <salida_dir> [fps]
"""
import os, sys, time
import multiprocessing as mp

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render3


def work(args):
    idxs, fps, outdir = args
    t0 = time.time()
    for k, i in enumerate(idxs):
        p = os.path.join(outdir, f"f{i:05d}.jpg")
        if os.path.exists(p):
            continue
        render3.render_frame(i / fps).save(p, quality=88)
        if k % 500 == 0 and k:
            el = time.time() - t0
            print(f"  [{os.getpid()}] {k}/{len(idxs)}  {k / el:.1f} fps", flush=True)
    return len(idxs)


def main():
    outdir = sys.argv[1]
    fps = int(sys.argv[2]) if len(sys.argv) > 2 else 24
    os.makedirs(outdir, exist_ok=True)
    n = int(round(render3.DUR * fps))
    step = 4
    chunks = [(list(range(s, min(s + step, n), 1)), fps, outdir) for s in range(0, n, step)]
    # mezcla para repartir planos lentos y rápidos
    chunks = chunks[::2] + chunks[1::2]
    print(f"{n} fotogramas, {step} por tarea, {len(chunks)} tareas", flush=True)
    t0 = time.time()
    with mp.Pool(2) as pool:
        done = sum(pool.imap_unordered(work, chunks, chunksize=8))
    print(f"listo {done} en {(time.time() - t0) / 60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
