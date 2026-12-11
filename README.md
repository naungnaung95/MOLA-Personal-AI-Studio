# Personal AI Studio

[![CI](https://github.com/YOUR_ORG/personal-ai-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/YOUR_ORG/personal-ai-studio/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)

A community-oriented, self-hosted AI video and audio studio. Run the control panel on a Windows/Linux laptop and use your own RunPod GPU for ComfyUI generation.

**Default deployment profile**
- Local control panel: Streamlit on your own computer (integrated GPU supported; 8GB RAM recommended minimum)
- Cloud rendering: RunPod Pod + ComfyUI (all AI inference is cloud-side; no local NVIDIA GPU/CUDA required)
- Suggested GPU: RTX A5000 24GB where available
- Persistent Network Volume: **40GB**, mounted at `/workspace`
- Video model: Wan 2.2 TI2V 5B (T2V and I2V)
- Audio: optional ACE-Step and F5-TTS, installed separately
- Assembly: FFmpeg
- Character continuity: reference image + fixed Character Bible + chained scene keyframes

> This repository is community software, not a hosted service. Every user supplies and pays for their own GPU, storage, network transfer and any third-party services. Model weights are not bundled.

## What it does

- Submit a ComfyUI API-format workflow from a local browser UI.
- Upload a reference image for image-to-video workflows.
- Track ComfyUI job status and download generated outputs.
- Keep reusable character descriptions and prompt guidance.
- Track GPU session hours and estimated cost locally.
- Provide RunPod installation scripts and optional Docker deployment for the local controller.

## Important limitations

1. **Character identity is not guaranteed to be pixel-perfect.** Wan TI2V image conditioning and chaining scene keyframes can improve continuity, but faces and clothing can drift. Stronger consistency may require a compatible character LoRA or a dedicated identity/reference-conditioning workflow. Verify compatibility with the exact model and ComfyUI nodes before use.
2. The repository does not include model weights or a universal ComfyUI workflow JSON. ComfyUI workflow node IDs and input names vary by workflow/version. Export the official Wan 2.2 TI2V 5B workflow using **Save (API Format)** and configure the node IDs in the UI.
3. A 15-second result is assembled from three 5-second scenes. Rendering time varies substantially with GPU, model settings, resolution, offloading and queue state. Benchmark before promising a monthly output quota.
4. The default target is 720p final export. The model may generate at a nearby supported resolution, then FFmpeg fits/pads or crops to the selected output dimensions. Upscaling resolution does not recreate missing detail.
5. The Streamlit app is a personal/community starter, not a hardened multi-user SaaS. Do not expose it or ComfyUI publicly without authentication, TLS, rate limits and access controls.

## Architecture

```text
┌──────────────────────────────────────────────┐
│ Laptop / Desktop                             │
│ Streamlit UI · prompts · local cost ledger   │
└──────────────────────┬───────────────────────┘
                       │ HTTPS / private tunnel
                       ▼
┌──────────────────────────────────────────────┐
│ RunPod Pod                                   │
│ ComfyUI API · Wan 2.2 TI2V 5B · FFmpeg       │
│ Optional: ACE-Step / F5-TTS (sequentially)  │
│ Network Volume: 40GB mounted at /workspace  │
└──────────────────────┬───────────────────────┘
                       │ generated files
                       ▼
                Local downloads/
```

## Repository layout

```text
personal-ai-studio/
├── app.py
├── requirements.txt
├── .env.example
├── .gitignore
├── Dockerfile
├── compose.yaml
├── LICENSE
├── SECURITY.md
├── CONTRIBUTING.md
├── CODE_OF_CONDUCT.md
├── README.md
├── prompts/
│   ├── character_bible.template.txt
│   └── character_scene_workflow.md
├── runpod/
│   ├── install_wan22.sh
│   ├── install_audio_optional.sh
│   ├── extract_last_frame.sh
│   └── render_15s_720p.sh
├── docs/
│   ├── windows-setup.md
│   ├── runpod-setup.md
│   ├── workflows.md
│   ├── character-consistency.md
│   └── budget.md
└── .github/
    ├── ISSUE_TEMPLATE/
    ├── PULL_REQUEST_TEMPLATE.md
    └── workflows/ci.yml
```

## Quick start — Windows

1. Install Python 3.11 x64: https://www.python.org/downloads/
2. Extract or clone this repository.
3. Open PowerShell in the repository folder.
4. Run:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
streamlit run app.py
```

5. Open `http://127.0.0.1:8501`.
6. Configure your ComfyUI URL in the sidebar. Prefer an SSH tunnel or another private connection instead of an unauthenticated public ComfyUI endpoint.

Windows-specific details: [docs/windows-setup.md](docs/windows-setup.md).

## Quick start — Docker

Docker runs the **local control panel only**. It does not run Wan or use the laptop RTX 3050 for model inference.

```bash
cp .env.example .env
docker compose up --build
```

Open `http://localhost:8501`.

Do not publish port 8501 to the public internet without adding authentication and TLS.

## RunPod setup

See [docs/runpod-setup.md](docs/runpod-setup.md). Summary:

- Create a Pod with a compatible GPU (suggested: RTX A5000 24GB if available).
- Attach a **40GB Network Volume** at `/workspace`.
- Expose ComfyUI port 8188 only through a protected/private route.
- Install ComfyUI and the Wan 2.2 TI2V 5B model files.
- Load the official Wan 2.2 workflow in ComfyUI and export it as API format.
- Configure prompt/image node IDs in the local app.
- Stop the Pod when finished; stopping the Pod does not remove Network Volume storage charges.

RunPod GPU availability and prices vary by region and time. Check the live console before deployment.

## Character consistency workflow

1. Upload one clear character reference image.
2. Fill in `prompts/character_bible.template.txt` with stable identity details.
3. Use the same Character Bible text for every scene.
4. Scene 1 uses the original reference image as I2V input.
5. Extract the final frame of Scene 1 and use it as Scene 2's I2V input.
6. Repeat for Scene 3.
7. Review every scene for face/clothing drift. If drift is visible, regenerate from the original reference or a better matching keyframe.

Detailed guide: [docs/character-consistency.md](docs/character-consistency.md).

## Audio

Audio is optional and runs on the cloud Pod, not the 8GB laptop:
- ACE-Step for music generation.
- F5-TTS for speech synthesis.

Install and run them separately from video generation to avoid competing for VRAM. Burmese speech quality must be tested; do not assume a model supports Burmese well. See [docs/runpod-setup.md](docs/runpod-setup.md).

## Budget tracking

The app includes a manual GPU session ledger. Start/stop the timer to record sessions, and separately start/stop the Pod in RunPod. It does **not** automatically read RunPod billing or shut down Pods.

Example only: at an assumed GPU rate of $0.27/hour, 32 GPU hours would be $8.64. A 40GB volume at an assumed $0.07/GB-month would be $2.80/month. Actual pricing, taxes, storage class, container disk, data transfer and GPU availability may differ. See [docs/budget.md](docs/budget.md).

## License and model terms

The source code in this repository is licensed under Apache License 2.0. Third-party models, checkpoints, LoRAs, ComfyUI custom nodes and APIs have their own licenses and terms. Review them individually. The Apache license for this repository does not relicense model weights.

## Contributing

Issues and pull requests are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## Security

Never commit `.env`, API tokens, personal reference images, generated media, database files or model weights. Read [SECURITY.md](SECURITY.md).
