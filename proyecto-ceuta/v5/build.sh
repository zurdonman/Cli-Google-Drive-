#!/bin/sh
# CEUTA v5 (2D, ~2:30) — un comando: audio -> fotogramas -> master -> web.
# En esta máquina (2 núcleos) se renderiza a 24 fps y se codifica UNA sola vez.
set -e
HERE=$(cd "$(dirname "$0")" && pwd); cd "$HERE"
PY=python3
FF=$($PY -c "import imageio_ffmpeg,sys; sys.stdout.write(imageio_ffmpeg.get_ffmpeg_exe())")
FPS=24
OUT=$HERE/out
mkdir -p "$OUT"

echo "== 1/4 audio"
$PY audio.py
"$FF" -y -hide_banner -loglevel error -i "$OUT/mix_raw.wav" \
  -af "loudnorm=I=-14:TP=-1.5:LRA=9" -ar 48000 -ac 2 "$OUT/mix.wav"

echo "== 2/4 fotogramas ($(python3 -c 'import scenes;print(int(round(scenes.DUR*24)))') a 24 fps)"
$PY render.py frames "$OUT/frames" --fps $FPS --workers 2

echo "== 3/4 master"
"$FF" -y -hide_banner -loglevel error -framerate $FPS -i "$OUT/frames/f%05d.jpg" \
  -i "$OUT/mix.wav" \
  -c:v libx264 -preset medium -crf 17 -tune grain -pix_fmt yuv420p \
  -c:a aac -b:a 192k -ar 48000 -ac 2 -movflags +faststart \
  -shortest "$OUT/ceuta-v5-master.mp4"

echo "== 4/5 versión ligera (1080p, para compartir)"
"$FF" -y -hide_banner -loglevel error -i "$OUT/ceuta-v5-master.mp4" \
  -c:v libx264 -preset medium -crf 22 -pix_fmt yuv420p -c:a copy \
  -movflags +faststart "$OUT/ceuta-v5-web.mp4"

echo "== 5/5 subtítulos + cartel"
$PY subs.py || true
$PY poster.py || true

rm -rf "$OUT/frames"
ls -lh "$OUT"/*.mp4 "$OUT"/*.srt "$OUT"/*.jpg 2>/dev/null || true
echo "OK"
