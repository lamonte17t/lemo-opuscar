#!/bin/sh
# Satu perintah: naskah.json -> MP4 1080x1920 30 fps + SRT + poster + PERIKSA.md
#   SUARA=edge sh build.sh   buat narasi dengan edge-tts (online; cek ketentuan Microsoft sebelum dipakai komersial)
#   CEPAT=1    sh build.sh   hanya lembar kontak, tanpa render penuh
# Narasi lain (rekaman, ElevenLabs): simpan sebagai voices/<id>.wav atau .mp3, id sesuai naskah.json. Tanpa voices/: teks + musik.
set -e
HERE=$(cd "$(dirname "$0")" && pwd); LIB=${LIB:-$(cd "$HERE/../.." && pwd)}; export LIB
[ -f "$LIB/core/render/video.mjs" ] || { echo "set LIB ke folder pustaka"; exit 1; }
cd "$LIB"; PATH="$LIB/.tools/bin:$PATH"; export PATH; PY="$LIB/.venv/bin/python"
[ -x "$PY" ] || { echo "jalankan dulu: sh plugin/skills/lemo-opuscar/scripts/setup.sh deps"; exit 1; }
"$PY" tools/brand.py ffmpeg
"$PY" tools/brand.py susun "$HERE"
if [ "$SUARA" = edge ]; then
  V=$("$PY" -c 'import json,sys;print(json.load(open(sys.argv[1],encoding="utf-8"))["suara"])' "$HERE/naskah.json")
  "$PY" core/tts/tts_zh.py "$HERE/out/lines.json" "$HERE/voices" --voice "$V"
  "$PY" tools/brand.py susun "$HERE"
fi
node core/render/readcheck.mjs "$HERE" --size 1080x1920
rm -rf "$HERE/out/cek"; END=$("$PY" -c 'import json,sys;print(json.load(open(sys.argv[1]))["dur"]-.1)' "$HERE/out/timeline.json")
node core/render/still.mjs "$HERE" --range "0:$END:1.5" --size 1080x1920 --out "$HERE/out/cek" >/dev/null
"$PY" core/render/sheet.py "$HERE/out/kontak.jpg" $(ls "$HERE"/out/cek/*.jpg | sort -V) --cols 7 --w 270
[ -z "$CEPAT" ] || { echo "$HERE/out/kontak.jpg"; exit 0; }
NAMA=$("$PY" tools/brand.py nama "$HERE")
"$PY" "$HERE/mix.py"
node core/render/video.mjs "$HERE" --fps 30 --size 1080x1920 --out "$HERE/out/video.mp4"
LEMO_COLOR=bt709 sh core/render/mux.sh "$HERE/out/video.mp4" "$HERE/out/mix.wav" "$HERE/$NAMA.mp4" 30 0
"$PY" core/render/srt.py "$HERE/out/cues.json" "$HERE/subtitles_$("$PY" -c 'import json,sys;print(json.load(open(sys.argv[1],encoding="utf-8"))["lang"])' "$HERE/brand.json").srt"
node core/render/still.mjs "$HERE" 1.2 --size 1080x1920 --out "$HERE/out" --prefix poster_ >/dev/null && cp "$HERE/out/poster_1.2.jpg" "$HERE/poster.jpg"
"$PY" tools/brand.py periksa "$HERE" || true
echo "$HERE/$NAMA.mp4"
