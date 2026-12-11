# RunPod deployment

## Pod profile

- GPU: RTX A5000 24GB if available; choose a compatible alternative only after benchmarking.
- Network Volume: **40GB**, mount at `/workspace`.
- Container disk: choose enough for the ComfyUI image/runtime; container disk and Network Volume are separate billable resources.
- ComfyUI API port: 8188.
- Keep ComfyUI private or behind an authenticated proxy.

RunPod console: https://www.runpod.io/console/pods

## Install ComfyUI

Use a maintained ComfyUI template or install ComfyUI in `/workspace`. The model install script assumes:
`/workspace/ComfyUI`

If your template uses a different path, set `COMFYUI_DIR` before running the script.

## Install Wan 2.2 TI2V 5B

Upload and run `runpod/install_wan22.sh` in the Pod terminal:

```bash
bash install_wan22.sh
```

Model repository: https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged

The exact file layout can change upstream. If `hf download` reports a missing path, inspect the repository Files tab and update the script path rather than downloading an unrelated checkpoint.

## Export API workflow

1. Open ComfyUI.
2. Load the official Wan 2.2 TI2V 5B workflow/template.
3. Confirm all required model files load.
4. Run a small test.
5. Export using **Save (API Format)**.
6. Keep the exported JSON private if it embeds personal paths or settings; it can be committed only after checking for secrets/private data.
7. In the Streamlit UI, upload the JSON and set the actual positive prompt node ID/input field. For I2V also set the image loader node ID/input field.

ComfyUI documentation: https://docs.comfy.org/tutorials/video/wan/wan2_2

## Audio (optional)

Run audio models sequentially after video generation. Do not keep large video and audio models resident in VRAM simultaneously.

Run `runpod/install_audio_optional.sh`, then follow current upstream instructions:
- ACE-Step: https://github.com/ACE-Music/ACE-Step-1.5
- F5-TTS: https://github.com/SWivid/F5-TTS

Burmese TTS quality needs separate evaluation; do not assume Burmese is supported to production quality.

## Secure connection

Recommended: SSH tunnel. Use the SSH command and port mapping shown in the RunPod Connect panel. Example shape:

```powershell
ssh -N -L 8188:127.0.0.1:8188 <RUNPOD_SSH_COMMAND_FROM_CONSOLE>
```

Then set ComfyUI URL in the local app to `http://127.0.0.1:8188`.

Do not copy a placeholder SSH command literally. Use the exact command RunPod provides. The app's optional `X-API-Key` header is only useful if your reverse proxy is configured to validate that header; ComfyUI itself may not enforce it by default.

## 40GB volume hygiene

Keep only the needed model set and a small number of LoRAs. Download finished outputs to the laptop and remove cloud copies when no longer needed. Keep at least 5GB free. Check:

```bash
df -h /workspace
du -sh /workspace/ComfyUI/models
```

Stopping the Pod does not necessarily stop Network Volume billing. Terminating a Pod and deleting a Network Volume are different actions; do not delete the volume if you need to retain model files.
