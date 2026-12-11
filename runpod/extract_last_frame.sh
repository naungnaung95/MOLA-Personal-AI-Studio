#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -ne 2 ]; then
  echo "Usage: bash extract_last_frame.sh input_scene.mp4 output_last_frame.png"
  exit 2
fi
ffmpeg -y -sseof -0.1 -i "$1" -frames:v 1 "$2"
echo "Saved last frame to $2. Use it as the next scene's I2V reference."
