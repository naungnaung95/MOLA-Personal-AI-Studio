import json
import os
import sqlite3
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

import requests
import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")
DOWNLOADS = ROOT / "downloads"
DB = ROOT / "usage.sqlite3"
DOWNLOADS.mkdir(exist_ok=True)

def db_conn():
    conn = sqlite3.connect(DB)
    conn.execute("""CREATE TABLE IF NOT EXISTS gpu_sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        started_at TEXT NOT NULL,
        ended_at TEXT,
        seconds REAL NOT NULL,
        cost_usd REAL NOT NULL
    )""")
    conn.commit()
    return conn

def usage_this_month():
    conn = db_conn()
    month = datetime.now().strftime("%Y-%m")
    row = conn.execute(
        "SELECT COALESCE(SUM(seconds),0), COALESCE(SUM(cost_usd),0) "
        "FROM gpu_sessions WHERE substr(started_at,1,7)=?", (month,)
    ).fetchone()
    conn.close()
    return float(row[0]) / 3600, float(row[1])

def record_session(started_at, rate):
    end = datetime.now(UTC)
    start = datetime.fromisoformat(started_at)
    seconds = max(0.0, (end - start).total_seconds())
    cost = seconds / 3600 * rate
    conn = db_conn()
    conn.execute(
        "INSERT INTO gpu_sessions(started_at,ended_at,seconds,cost_usd) VALUES(?,?,?,?)",
        (started_at, end.isoformat(), seconds, cost)
    )
    conn.commit()
    conn.close()
    return seconds, cost

def req_headers(token):
    # Only use this if your protected proxy is configured to validate X-API-Key.
    return {"X-API-Key": token} if token else {}

def url(base, path):
    return base.rstrip("/") + path

def upload_image(base, token, image):
    r = requests.post(
        url(base, "/upload/image"),
        files={"image": (image.name, image.getvalue(), image.type or "image/png")},
        headers=req_headers(token),
        timeout=180
    )
    r.raise_for_status()
    return r.json()["name"]

def submit(base, token, workflow_bytes, prompt_node, prompt_field, prompt,
           image_name=None, image_node=None, image_field="image"):
    workflow = json.loads(workflow_bytes)
    if prompt_node not in workflow:
        raise ValueError(f"Prompt node {prompt_node} not found in API workflow.")
    workflow[prompt_node]["inputs"][prompt_field] = prompt
    if image_name:
        if not image_node or image_node not in workflow:
            raise ValueError("Image node ID missing or not found in workflow.")
        workflow[image_node]["inputs"][image_field] = image_name
    r = requests.post(
        url(base, "/prompt"),
        json={"prompt": workflow, "client_id": str(uuid.uuid4())},
        headers=req_headers(token),
        timeout=90
    )
    r.raise_for_status()
    data = r.json()
    if "prompt_id" not in data:
        raise RuntimeError(f"ComfyUI response missing prompt_id: {data}")
    return data["prompt_id"]

def wait_for_history(base, token, prompt_id, timeout=3600):
    start = time.monotonic()
    progress = st.progress(0)
    status = st.empty()
    while time.monotonic() - start < timeout:
        r = requests.get(url(base, f"/history/{prompt_id}"),
                         headers=req_headers(token), timeout=30)
        r.raise_for_status()
        data = r.json()
        if prompt_id in data:
            item = data[prompt_id]
            if item.get("status", {}).get("status_str") == "error":
                raise RuntimeError(f"ComfyUI job failed: {item.get('status')}")
            outputs = item.get("outputs", {})
            if outputs:
                progress.progress(100)
                status.success("ComfyUI returned output files.")
                return outputs
        elapsed = time.monotonic() - start
        progress.progress(min(95, int(elapsed / timeout * 100)))
        status.info(f"Waiting for renderâ€¦ {int(elapsed)} seconds")
        time.sleep(4)
    raise TimeoutError("Timed out waiting for ComfyUI. Check the Pod and queue.")

def download_outputs(base, token, outputs, job_prefix):
    saved = []
    for node_id, node in outputs.items():
        for kind in ("videos", "gifs", "images", "audio"):
            for item in node.get(kind, []):
                filename = item.get("filename")
                if not filename:
                    continue
                params = {
                    "filename": filename,
                    "subfolder": item.get("subfolder", ""),
                    "type": item.get("type", "output")
                }
                r = requests.get(url(base, "/view"), params=params,
                                 headers=req_headers(token), timeout=300)
                r.raise_for_status()
                ext = Path(filename).suffix or ".bin"
                target = DOWNLOADS / f"{job_prefix}_{node_id}_{len(saved)}{ext}"
                target.write_bytes(r.content)
                saved.append(target)
    return saved

st.set_page_config(page_title="Personal AI Studio", page_icon="ðŸŽ¬", layout="wide")
st.title("ðŸŽ¬ Personal AI Studio")
st.caption("Community self-hosted controller Â· RunPod + ComfyUI")

with st.sidebar:
    st.header("RunPod / ComfyUI")
    comfy_url = st.text_input("ComfyUI URL", os.getenv("COMFYUI_URL", "http://127.0.0.1:8188"))
    token = st.text_input("Optional protected-proxy token", os.getenv("COMFYUI_API_TOKEN", ""), type="password")
    st.warning("Prefer SSH tunnelling/private access. Do not expose unauthenticated ComfyUI publicly.")
    st.link_button("RunPod Console", "https://www.runpod.io/console/pods")
    st.divider()
    st.header("Budget")
    rate = st.number_input("GPU USD/hour", min_value=0.01, value=float(os.getenv("GPU_RATE_USD", "0.27")), step=0.01)
    cap = st.number_input("GPU hours/month cap", min_value=1.0, value=float(os.getenv("MONTHLY_GPU_HOUR_CAP", "32")))
    budget = st.number_input("Budget USD/month", min_value=1.0, value=float(os.getenv("MONTHLY_BUDGET_USD", "20")))
    storage_gb = st.number_input("Network Volume GB", min_value=1, value=int(os.getenv("STORAGE_GB", "40")))
    storage_rate = st.number_input("Storage USD/GB-month", min_value=0.0, value=float(os.getenv("STORAGE_RATE_USD_PER_GB", "0.07")), step=0.01)
    st.caption("Manual tracker only. Start/stop your Pod in RunPod Console separately.")

gpu_hours, gpu_cost = usage_this_month()
storage_cost = storage_gb * storage_rate
estimated_total = gpu_cost + storage_cost
a, b, c = st.columns(3)
a.metric("Recorded GPU hours", f"{gpu_hours:.2f} / {cap:.0f}")
b.metric("Recorded GPU cost", f"${gpu_cost:.2f}")
c.metric("GPU + storage estimate", f"${estimated_total:.2f} / ${budget:.2f}")

if gpu_hours >= cap or estimated_total >= budget:
    st.error("Budget cap reached. Review usage before starting another GPU session.")
elif gpu_hours >= cap * 0.8 or estimated_total >= budget * 0.8:
    st.warning("At least 80% of a budget limit has been used.")

if "session_started" not in st.session_state:
    st.session_state.session_started = None
left, right = st.columns(2)
with left:
    if st.button("â–¶ Start billing timer", disabled=bool(st.session_state.session_started)):
        st.session_state.session_started = datetime.now(UTC).isoformat()
        st.success("Timer started. Start the RunPod Pod separately.")
with right:
    if st.button("â–  Stop & record", disabled=not bool(st.session_state.session_started)):
        seconds, cost = record_session(st.session_state.session_started, rate)
        st.session_state.session_started = None
        st.success(f"Recorded {seconds/3600:.2f} GPU hours; estimated ${cost:.2f}.")
        st.rerun()

st.divider()
st.subheader("Generate a scene")
mode = st.radio("Mode", ["Text to Video", "Image to Video"], horizontal=True)
style = st.selectbox("Style", ["Realistic", "Cinematic", "Documentary", "Anime", "3D", "Fantasy"])
workflow = st.file_uploader("ComfyUI API-format workflow JSON", type=["json"])
prompt = st.text_area("Scene prompt", height=130)
image = st.file_uploader("Character/reference image (I2V)", type=["png", "jpg", "jpeg", "webp"]) if mode == "Image to Video" else None

with st.expander("Character Bible"):
    bible_path = ROOT / "prompts" / "character_bible.template.txt"
    default_bible = bible_path.read_text(encoding="utf-8") if bible_path.exists() else ""
    character_bible = st.text_area("Paste your stable character description", value=default_bible, height=180)
    st.caption("Reuse the exact same identity description for every scene. Keyframe chaining helps continuity but cannot guarantee identity lock.")

with st.expander("Workflow node mapping"):
    prompt_node = st.text_input("Positive prompt node ID", "6")
    prompt_field = st.text_input("Prompt input field", "text")
    image_node = st.text_input("Image loader node ID (I2V)", "")
    image_field = st.text_input("Image input field", "image")
    st.caption("Placeholder values only. Inspect your exported API workflow JSON and enter its real node IDs/input names.")

if st.button("Generate scene", type="primary"):
    if gpu_hours >= cap or estimated_total >= budget:
        st.error("Budget cap reached.")
    elif not workflow:
        st.error("Upload an API-format ComfyUI workflow JSON.")
    elif not prompt.strip():
        st.error("Enter a scene prompt.")
    elif mode == "Image to Video" and not image:
        st.error("Upload a reference image for I2V.")
    else:
        try:
            with st.spinner("Connecting to ComfyUIâ€¦"):
                image_name = upload_image(comfy_url, token, image) if image else None
                final_prompt = f"{character_bible.strip()}\n\nStyle: {style}.\nScene: {prompt.strip()}"
                prompt_id = submit(
                    comfy_url, token, workflow.getvalue(),
                    prompt_node, prompt_field, final_prompt,
                    image_name, image_node, image_field
                )
                st.success(f"Queued: {prompt_id}")
                outputs = wait_for_history(comfy_url, token, prompt_id)
                paths = download_outputs(comfy_url, token, outputs, prompt_id[:8])
                if not paths:
                    st.warning("No recognized output files found. Check the workflow's Save Video / output node.")
                for path in paths:
                    st.write(f"{path.name} ({path.stat().st_size/1024/1024:.1f} MB)")
                    st.download_button("Download " + path.name, path.read_bytes(),
                                       file_name=path.name, key=path.name)
        except Exception as exc:  # noqa: BLE001
            st.exception(exc)

st.divider()
st.subheader("Recent local downloads")
for path in sorted(DOWNLOADS.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)[:15]:
    st.write(f"ðŸ“ {path.name} â€” {path.stat().st_size/1024/1024:.1f} MB")


