#!/usr/bin/env bash
set -euo pipefail

COMFYUI_DIR="${COMFYUI_DIR:-/workspace/ComfyUI}"
MODEL_ROOT="$COMFYUI_DIR/models"
DOWNLOAD_ROOT="/workspace/model-downloads"

mkdir -p "$MODEL_ROOT/diffusion_models" "$MODEL_ROOT/text_encoders" "$MODEL_ROOT/vae" "$DOWNLOAD_ROOT"
python -m pip install -U huggingface_hub

REPO="Comfy-Org/Wan_2.2_ComfyUI_Repackaged"

hf download "$REPO" \
  split_files/diffusion_models/wan2.2_ti2v_5B_fp16.safetensors \
  --local-dir "$DOWNLOAD_ROOT"

hf download "$REPO" \
  split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors \
  --local-dir "$DOWNLOAD_ROOT"

hf download "$REPO" \
  split_files/vae/wan2.2_vae.safetensors \
  --local-dir "$DOWNLOAD_ROOT"

install -m 0644 "$DOWNLOAD_ROOT/split_files/diffusion_models/wan2.2_ti2v_5B_fp16.safetensors" "$MODEL_ROOT/diffusion_models/"
install -m 0644 "$DOWNLOAD_ROOT/split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors" "$MODEL_ROOT/text_encoders/"
install -m 0644 "$DOWNLOAD_ROOT/split_files/vae/wan2.2_vae.safetensors" "$MODEL_ROOT/vae/"

echo "Model files installed. Restart ComfyUI and use the official Wan 2.2 TI2V 5B template."
