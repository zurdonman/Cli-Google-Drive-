#!/bin/sh
# v3 (8-10 min, con capítulos) — un comando.
# Orden: audio -> fotogramas -> un ÚNICO encode -> versión ligera.
# En esta máquina (3 GB) NO se re-encodea el vídeo dos veces: el audio se muxea con -c:v copy.
set -e
HERE=$(cd "$(dirname "$0")" && pwd); cd "$HERE"
PY=python3
if command -v ffmpeg >/dev/null 2>&1; then FF=ffmpeg; else
  FF=$($PY -c "import imageio_ffmpeg,sys; sys.stdout.write(imageio_ffmpeg.get_ffmpeg_exe())"); fi
FPS=24
OUT=$HERE/v3
mkdir -p "$OUT/frames"

echo "== 1/4 audio"
$PY audio3.py

echo "== 2/4 fotogramas"
$PY render_frames.py "$OUT/frames" $FPS

echo "== 3/4 master"
"$FF" -y -hide_banner -loglevel error -framerate $FPS -i "$OUT/frames/f%05d.jpg" \
  -i "$OUT/mix3.wav" \
  -c:v libx264 -preset veryfast -crf 19 -tune grain -threads 3 -pix_fmt yuv420p \
  -af "loudnorm=I=-14:TP=-1.0:LRA=11" -c:a aac -b:a 192k -ar 48000 -ac 2 \
  -movflags +faststart "$OUT/ceuta-v3-master.mp4"

echo "== 4/4 versión ligera"
"$FF" -y -hide_banner -loglevel error -i "$OUT/ceuta-v3-master.mp4" \
  -vf "scale=1280:720:flags=bicubic" -c:v libx264 -preset fast -crf 22 -pix_fmt yuv420p -threads 2 \
  -c:a copy -movflags +faststart "$OUT/ceuta-v3-web.mp4"

rm -rf "$OUT/frames"
ls -lh "$OUT"/*.mp4
echo "OK"
