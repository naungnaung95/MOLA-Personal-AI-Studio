# ComfyUI workflow integration

This app expects a ComfyUI **API-format** workflow JSON, not the normal UI workflow JSON.

## T2V
- Load official Wan 2.2 TI2V 5B T2V template.
- Export API JSON.
- Find the positive prompt node ID and text input key.
- Enter both in the local app.
- Run a small test first.

## I2V
- Load the official TI2V 5B workflow that accepts an input image.
- Export API JSON.
- Identify the LoadImage node ID and its `image` input key.
- Enter node ID and input key in the local app.
- Upload the reference image through the UI.

Node IDs and field names are workflow-specific. The UI's default node ID is only a placeholder. Never assume it is correct.

The app handles ComfyUI `/upload/image`, `/prompt`, `/history/{prompt_id}` and `/view` routes. Check ComfyUI's current API docs if the API changes:
https://docs.comfy.org/development/comfyui-server/comms_routes
