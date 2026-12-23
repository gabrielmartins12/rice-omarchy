#!/bin/bash
# A slow, seamless drift over a still, as backgrounds/loops/<stem>.mp4: Omarchy's
# OWE plays it behind the desktop in place of the still. One per world (its first
# wallpaper) keeps the repo small. Usage: make_loops.sh [world...]
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
seconds=20 fps=30
command -v ffmpeg >/dev/null || { echo "make_loops: instale o ffmpeg" >&2; exit 1; }
tmp=
trap 'rm -f "$tmp"' EXIT
for dir in "$root"/wallpapers/*/; do
  [[ $# -eq 0 || " $* " == *" $(basename "$dir") "* ]] || continue
  [[ -d $dir ]] || continue
  rm -f "$dir"/loops/.*.partial.mp4  # sobra de uma execução morta, para não ir num commit
  still=$(ls "$dir" | grep -E '^1-.*\.(jpg|png)$' | head -1) || continue
  mkdir -p "$dir/loops"
  out="$dir/loops/${still%.*}.mp4"
  tmp="$dir/loops/.${still%.*}.$$.partial.mp4"  # mv só no fim: interrompido, não sobra vídeo cortado
  n=$((seconds * fps))
  # Zoom on a 4x upscale: zoompan rounds to whole pixels, which shakes at 1x.
  ffmpeg -v error -y -loop 1 -i "$dir/$still" -t "$seconds" -vf "scale=7680:4320:force_original_aspect_ratio=increase,crop=7680:4320,zoompan=z='1.04+0.03*sin(2*PI*on/$n)':x='iw/2-(iw/zoom/2)+iw*0.006*sin(2*PI*on/$n)':y='ih/2-(ih/zoom/2)+ih*0.004*cos(2*PI*on/$n)':d=1:s=1920x1080:fps=$fps,format=yuv420p" \
    -c:v libx264 -preset slow -crf 26 -movflags +faststart -an "$tmp"
  mv "$tmp" "$out"
  echo "$(basename "$dir"): $(du -h "$out" | cut -f1) $out"
done
