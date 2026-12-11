#!/usr/bin/env bash
set -euo pipefail

# Run in a directory containing scene1.mp4, scene2.mp4, scene3.mp4.
# All scenes should have compatible frame rates and dimensions.
cat > scenes.txt <<'EOF'
file 'scene1.mp4'
file 'scene2.mp4'
file 'scene3.mp4'
EOF

ffmpeg -y -f concat -safe 0 -i scenes.txt -an \
  -c:v libx264 -preset veryfast -crf 20 merged.mp4

# If both voice.wav and music.wav exist:
ffmpeg -y -i merged.mp4 -i voice.wav -i music.wav \
  -filter_complex \
  "[1:a]atrim=0:15,asetpts=PTS-STARTPTS,volume=1.0[v]; \
   [2:a]atrim=0:15,asetpts=PTS-STARTPTS,volume=0.20[m]; \
   [v][m]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.95[a]" \
  -map 0:v -map "[a]" -t 15 -c:v copy -c:a aac -b:a 192k final.mp4

# Landscape exact 1280x720; fit/pad preserves the full image.
ffmpeg -y -i final.mp4 \
  -vf "fps=24,scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2" \
  -c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p \
  -c:a aac -b:a 192k -movflags +faststart final_16_9_720p.mp4

# Portrait exact 720x1280; fit/pad preserves the full image.
ffmpeg -y -i final.mp4 \
  -vf "fps=24,scale=720:1280:force_original_aspect_ratio=decrease,pad=720:1280:(ow-iw)/2:(oh-ih)/2" \
  -c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p \
  -c:a aac -b:a 192k -movflags +faststart final_9_16_720p.mp4
