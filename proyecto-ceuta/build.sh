#!/bin/sh
# CEUTA: EL EXPEDIENTE — un comando: voz -> audio -> fotogramas -> vídeo -> master.
# Uso:  sh proyecto-ceuta/build.sh [--draft]
#   --draft  renderiza a 480p y 12 fps (revisión rápida, ~3 min)
# Requiere: python3 con numpy y pillow, y ffmpeg 7+ en PATH (o imageio-ffmpeg).
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE"

DRAFT=0
[ "$1" = "--draft" ] && DRAFT=1

PY=python3

# ffmpeg del sistema o el que trae imageio-ffmpeg
if command -v ffmpeg >/dev/null 2>&1; then
  FF=ffmpeg
else
  FF=$($PY -c "import imageio_ffmpeg,sys; sys.stdout.write(imageio_ffmpeg.get_ffmpeg_exe())" 2>/dev/null || true)
  [ -n "$FF" ] || { echo "✗ falta ffmpeg (instala ffmpeg 7+ o pip install imageio-ffmpeg)"; exit 1; }
fi
echo "ffmpeg: $FF"
"$FF" -hide_banner -version | head -1

# 1. duraciones reales de la narración
$PY - <<'PY'
import json, os, wave
lines = json.load(open("lines.json", encoding="utf-8"))
frames, meta, t, params = b"", [], 0.0, None
GAP = 0.8
for line in lines:
    with wave.open(f"voices/{line['id']}.wav") as w:
        params = w.getparams(); data = w.readframes(w.getnframes())
        d = w.getnframes() / w.getframerate()
    meta.append({"id": line["id"], "text": line["text"], "t0": round(t, 2),
                 "t1": round(t + d, 2), "dur": round(d, 3)})
    t += d
    frames += data + b"\x00" * (params.sampwidth * params.nchannels * int(params.framerate * GAP))
    t += GAP
with wave.open("narracion-completa.wav", "wb") as o:
    o.setparams(params); o.writeframes(frames)
json.dump(meta, open("dur.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print(f"narración: {len(meta)} líneas, {t-GAP:.2f}s")
PY

# 2. banda sonora (colchón + campanas + foley + voz)
$PY audio.py

# 3. fotogramas
OUT=$HERE/out
mkdir -p "$OUT/frames"
if [ $DRAFT -eq 1 ]; then FPS=12; else FPS=24; fi
$PY - "$FPS" <<'PY'
import os, sys
sys.path.insert(0, os.getcwd())
import render
fps = int(sys.argv[1])
n = int(render.DUR * fps)
os.makedirs("out/frames", exist_ok=True)
for i in range(n):
    t = i / fps
    p = f"out/frames/f{i:04d}.jpg"
    render.render_frame(t).save(p, quality=94, subsampling=0)
    if i % 120 == 0:
        print(f"  frame {i}/{n}  t={t:.1f}s", flush=True)
print(f"frames: {n} a {fps} fps")
PY

if [ $DRAFT -eq 1 ]; then
  SIZE="640x360"
else
  SIZE="1920x1080"
fi

# 4. vídeo (paso ligero: sin audio, para no reventar la memoria en 1080p)
"$FF" -y -hide_banner -loglevel error -framerate "$FPS" -i "$OUT/frames/f%04d.jpg" \
  -c:v libx264 -preset veryfast -crf 18 -pix_fmt yuv420p -threads 2 \
  -movflags +faststart "$OUT/video_only.mp4"

# 5. master de audio a -14 LUFS / -1 dBTP, en fichero aparte
"$FF" -y -hide_banner -loglevel error -i mix.wav \
  -af "loudnorm=I=-14:TP=-1.0:LRA=11" -c:a pcm_s16le -ar 48000 "$OUT/mix_norm.wav"

# 6. mux final + versión web ligera
"$FF" -y -hide_banner -loglevel error -i "$OUT/video_only.mp4" -i "$OUT/mix_norm.wav" \
  -c:v copy -c:a aac -b:a 192k -ar 48000 -ac 2 -movflags +faststart -shortest \
  "$OUT/_full.mp4"
"$FF" -y -hide_banner -loglevel error -i "$OUT/_full.mp4" -c:v libx264 -preset slow -crf 24 \
  -pix_fmt yuv420p -tune grain -threads 2 -c:a copy -movflags +faststart \
  "$OUT/ceuta-el-expediente.mp4"
rm -f "$OUT/video_only.mp4" "$OUT/_full.mp4" "$OUT/mix_norm.wav"
rm -rf "$OUT/frames"

echo "✓ $OUT/ceuta-el-expediente.mp4"
"$FF" -hide_banner -i "$OUT/ceuta-el-expediente.mp4" 2>&1 | grep -E "Duration|Stream" || true
"$FF" -hide_banner -i "$OUT/ceuta-el-expediente.mp4" -af ebur128 -f null - 2>&1 | grep -E "^ *I:" | tail -1 || true
