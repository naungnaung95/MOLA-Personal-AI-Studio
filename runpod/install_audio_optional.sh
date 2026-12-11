#!/usr/bin/env bash
set -euo pipefail

# Optional audio setup. Install/run audio models separately from Wan to avoid VRAM contention.
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi

if [ ! -d /workspace/ACE-Step-1.5 ]; then
  git clone https://github.com/ACE-Music/ACE-Step-1.5.git /workspace/ACE-Step-1.5
fi
cd /workspace/ACE-Step-1.5
uv sync
echo "ACE-Step installed. Follow upstream docs for model download and launch:"
echo "https://github.com/ACE-Music/ACE-Step-1.5"

python -m venv /workspace/f5env
source /workspace/f5env/bin/activate
python -m pip install --upgrade pip
python -m pip install f5-tts
echo "F5-TTS installed in /workspace/f5env. Check f5-tts_infer-cli --help."
