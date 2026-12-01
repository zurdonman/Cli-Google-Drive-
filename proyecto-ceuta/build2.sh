#!/bin/sh
# v2 (con personajes) — un comando: fotogramas -> master -> versión web
# Lección aprendida en esta máquina (3 GB de RAM): NO se re-encodea el vídeo dos veces.
# Un solo pase a 1080p y el audio se muxea con -c:v copy.
set -e
HERE=$(cd "$(dirname "$0")" && pwd); cd "$HERE"
PY=python3
if command -v ffmpeg >/dev/null 2>&1; then FF=ffmpeg; else
  FF=$($PY -c "import imageio_ffmpeg,sys; sys.stdout.write(imageio_ffmpeg.get_ffmpeg_exe())"); fi
FPS=24
OUT=$HERE/out2; mkdir -p "$OUT/frames"

# 1) Fotogramas (el paso lento: ~10 min)
$PY - <<'PY'
import os, sys
sys.path.insert(0, os.getcwd())
import render2
n = int(render2.DUR * 24)
os.makedirs("out2/frames", exist_ok=True)
for i in range(n):
    t = i / 24
    p = f"out2/frames/f{i:04d}.jpg"
    if os.path.exists(p):
        continue
    render2.render_frame(t).save(p, quality=94, subsampling=0)
    if i % 120 == 0:
        print(f"  frame {i}/{n} t={t:.1f}s", flush=True)
print("frames", n)
PY

# 2) Master: un ÚNICO encode de vídeo, con hilo único para no agotar la RAM
"$FF" -y -hide_banner -loglevel error -framerate $FPS -i "$OUT/frames/f%04d.jpg" \
  -c:v libx264 -preset fast -crf 23 -tune grain -threads 1 -pix_fmt yuv420p \
  -movflags +faststart "$OUT/v_master.mp4"

# 3) Audio normalizado aparte (loudnorm es barato, no toca el vídeo)
"$FF" -y -hide_banner -loglevel error -i mix.wav -af "loudnorm=I=-14:TP=-1.0:LRA=11" \
  -c:a pcm_s16le -ar 48000 "$OUT/a.wav"

# 4) Mux: el vídeo se COPIA, no se re-encodea
"$FF" -y -hide_banner -loglevel error -i "$OUT/v_master.mp4" -i "$OUT/a.wav" \
  -c:v copy -c:a aac -b:a 192k -ar 48000 -ac 2 -movflags +faststart -shortest \
  "$OUT/ceuta-el-expediente_v2.mp4"

# 5) Versión ligera para Drive/web (~15 MB): un solo pase extra desde el master
"$FF" -y -hide_banner -loglevel error -i "$OUT/ceuta-el-expediente_v2.mp4" \
  -c:v libx264 -preset fast -crf 26 -pix_fmt yuv420p -threads 1 \
  -c:a copy -movflags +faststart "$OUT/ceuta-el-expediente_v2_web.mp4"

rm -f "$OUT/v_master.mp4" "$OUT/a.wav"; rm -rf "$OUT/frames"
echo "OK $OUT/ceuta-el-expediente_v2.mp4"
