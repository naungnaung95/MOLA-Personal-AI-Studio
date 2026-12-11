# Security Policy

## Supported versions

Security fixes are currently accepted for the latest `main` branch. There are no formal release branches yet.

## Reporting a vulnerability

Please do not disclose credentials, private images, generated media or exploitable details in public issues.

Until a private security contact is configured for this repository, contact the repository owner through GitHub's private vulnerability reporting feature (Security → Advisories → Report a vulnerability), if enabled. If that feature is unavailable, contact the maintainers privately before publishing details.

Include:
- Affected commit/version and deployment mode.
- Reproduction steps and impact.
- Relevant logs with all tokens, URLs containing secrets and personal data redacted.

## Security requirements for operators

- Never commit `.env`, RunPod API keys, Hugging Face tokens, SSH keys or passwords.
- Do not expose ComfyUI port 8188 directly to the public internet without an authenticated reverse proxy, TLS and network restrictions.
- Prefer an SSH tunnel or private network access for the ComfyUI API.
- Bind the local Streamlit app to `127.0.0.1` for personal use.
- Treat uploaded images, prompts and generated files as private user data.
- Restrict file upload size and allowed media types in any public deployment.
- Keep Python packages, ComfyUI and custom nodes updated; install custom nodes only from sources you trust.
- Do not place model weights, reference images or generated videos in public Git repositories.
- Review third-party model and LoRA licenses before use or redistribution.
