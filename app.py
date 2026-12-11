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

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
DATA = ROOT / "data"
DOWNLOADS = ROOT / "downloads"
CHARACTERS = ROOT / "characters"
WORKFLOWS = ROOT / "workflows"
for folder in (DATA, DOWNLOADS, CHARACTERS, WORKFLOWS):
    folder.mkdir(exist_ok=True)

DB_PATH = DATA / "mola.sqlite3"
COMFY_DEFAULT = os.getenv("COMFYUI_URL", "http://127.0.0.1:8188")
GPU_RATE_DEFAULT = float(os.getenv("GPU_RATE_USD", "0.27"))
BUDGET_DEFAULT = float(os.getenv("MONTHLY_BUDGET_USD", "20"))
HOURS_DEFAULT = float(os.getenv("MONTHLY_GPU_HOUR_CAP", "32"))
VOLUME_DEFAULT = min(40, int(os.getenv("NETWORK_VOLUME_GB", "40")))
STORAGE_RATE_DEFAULT = float(os.getenv("STORAGE_RATE_USD_PER_GB", "0.07"))


# ------------------------------- Database -------------------------------

def connect_db():
    conn = sqlite3.connect(DB_PATH, timeout=20)
    conn.row_factory = sqlite3.Row
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS characters (
        id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, bible TEXT NOT NULL,
        image_file TEXT, updated_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS gpu_sessions (
        id INTEGER PRIMARY KEY, started_at TEXT NOT NULL, ended_at TEXT,
        seconds REAL DEFAULT 0, rate REAL NOT NULL, cost REAL DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS jobs (
        id INTEGER PRIMARY KEY, prompt_id TEXT NOT NULL, kind TEXT NOT NULL,
        prompt TEXT NOT NULL, outputs TEXT NOT NULL, created_at TEXT NOT NULL
    );
    """)
    conn.commit()
    return conn


def get_characters():
    with connect_db() as c:
        return c.execute("SELECT * FROM characters ORDER BY name").fetchall()


def get_character(name):
    with connect_db() as c:
        return c.execute("SELECT * FROM characters WHERE name=?", (name,)).fetchone()


def store_character(name, bible, image):
    name = name.strip()
    if not name:
        raise ValueError("Character name is required.")
    old = get_character(name)
    image_file = old["image_file"] if old else None
    if image is not None:
        safe = "".join(x for x in name if x.isalnum() or x in "-_").strip() or "character"
        image_file = f"{safe}_{int(time.time())}{Path(image.name).suffix.lower() or '.png'}"
        (CHARACTERS / image_file).write_bytes(image.getvalue())
    with connect_db() as c:
        c.execute("""INSERT INTO characters(name,bible,image_file,updated_at)
        VALUES(?,?,?,?) ON CONFLICT(name) DO UPDATE SET
        bible=excluded.bible,image_file=excluded.image_file,updated_at=excluded.updated_at""",
        (name, bible, image_file, datetime.now(UTC).isoformat()))


def monthly_usage():
    month = datetime.now(UTC).strftime("%Y-%m")
    with connect_db() as c:
        row = c.execute("""SELECT COALESCE(SUM(seconds),0) h,
        COALESCE(SUM(cost),0) cost FROM gpu_sessions
        WHERE substr(started_at,1,7)=?""", (month,)).fetchone()
    return row["h"] / 3600, row["cost"]


def active_session():
    with connect_db() as c:
        return c.execute("SELECT * FROM gpu_sessions WHERE ended_at IS NULL ORDER BY id DESC LIMIT 1").fetchone()


def start_timer(rate):
    if active_session():
        raise ValueError("A GPU timer is already running.")
    with connect_db() as c:
        c.execute("INSERT INTO gpu_sessions(started_at,rate) VALUES(?,?)",
                  (datetime.now(UTC).isoformat(), rate))


def stop_timer():
    row = active_session()
    if not row:
        raise ValueError("No active timer.")
    seconds = max(0, (datetime.now(UTC) - datetime.fromisoformat(row["started_at"])).total_seconds())
    cost = seconds / 3600 * row["rate"]
    with connect_db() as c:
        c.execute("UPDATE gpu_sessions SET ended_at=?,seconds=?,cost=? WHERE id=?",
                  (datetime.now(UTC).isoformat(), seconds, cost, row["id"]))
    return seconds, cost


# ------------------------------- ComfyUI -------------------------------

def headers(token):
    # This header is effective only when a reverse proxy validates X-API-Key.
    return {"X-API-Key": token} if token else {}


def endpoint(base, route):
    return base.rstrip("/") + route


def check_comfy(base, token):
    try:
        r = requests.get(endpoint(base, "/system_stats"), headers=headers(token), timeout=12)
        r.raise_for_status()
        return True, "ComfyUI is reachable."
    except requests.RequestException as e:
        return False, str(e)


def upload_image(base, token, image):
    r = requests.post(endpoint(base, "/upload/image"),
        files={"image": (image.name, image.getvalue(), image.type or "image/png")},
        headers=headers(token), timeout=180)
    r.raise_for_status()
    return r.json()["name"]


def queue_workflow(base, token, workflow_file, prompt_node, prompt_key, prompt,
                   image_name=None, image_node="", image_key="image"):
    wf = json.loads(workflow_file.decode("utf-8-sig"))
    if prompt_node not in wf or prompt_key not in wf[prompt_node].get("inputs", {}):
        raise ValueError("Prompt node ID/input key does not match this API workflow.")
    wf[prompt_node]["inputs"][prompt_key] = prompt
    if image_name:
        if image_node not in wf or image_key not in wf[image_node].get("inputs", {}):
            raise ValueError("Image loader node ID/input key does not match this workflow.")
        wf[image_node]["inputs"][image_key] = image_name
    r = requests.post(endpoint(base, "/prompt"),
        json={"prompt": wf, "client_id": str(uuid.uuid4())},
        headers=headers(token), timeout=90)
    r.raise_for_status()
    data = r.json()
    if not data.get("prompt_id"):
        raise RuntimeError(f"ComfyUI did not return a prompt_id: {data}")
    return data["prompt_id"]


def wait_for_outputs(base, token, prompt_id, timeout=3600):
    started = time.monotonic()
    bar = st.progress(0, text="Waiting for cloud render...")
    while time.monotonic() - started < timeout:
        r = requests.get(endpoint(base, f"/history/{prompt_id}"),
                         headers=headers(token), timeout=30)
        r.raise_for_status()
        item = r.json().get(prompt_id)
        if item:
            if item.get("status", {}).get("status_str") == "error":
                raise RuntimeError(f"ComfyUI job error: {item.get('status')}")
            if item.get("outputs"):
                bar.progress(100, text="Render complete.")
                return item["outputs"]
        elapsed = time.monotonic() - started
        bar.progress(min(95, int(elapsed / timeout * 100)),
                     text=f"Rendering on RunPod... {int(elapsed)} sec")
        time.sleep(4)
    raise TimeoutError("Render timed out. Check the RunPod Pod and ComfyUI queue.")


def fetch_outputs(base, token, outputs, prefix):
    saved = []
    for node, result in outputs.items():
        for kind in ("videos", "gifs", "images", "audio"):
            for item in result.get(kind, []):
                filename = item.get("filename")
                if not filename:
                    continue
                r = requests.get(endpoint(base, "/view"), params={
                    "filename": filename, "subfolder": item.get("subfolder", ""),
                    "type": item.get("type", "output")},
                    headers=headers(token), timeout=300)
                r.raise_for_status()
                target = DOWNLOADS / f"{prefix}_{node}_{len(saved)}{Path(filename).suffix}"
                target.write_bytes(r.content)
                saved.append(target)
    return saved


def record_job(prompt_id, kind, prompt, paths):
    with connect_db() as c:
        c.execute("INSERT INTO jobs(prompt_id,kind,prompt,outputs,created_at) VALUES(?,?,?,?,?)",
            (prompt_id, kind, prompt, json.dumps([p.name for p in paths]), datetime.now(UTC).isoformat()))


# -------------------------------- UI --------------------------------

st.set_page_config(page_title="MOLA Personal AI Studio", page_icon="M",
                   layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
:root {
  --mola-sky-blue: #0284C7;
  --mola-sky-blue-deep: #0369A1;
  --mola-blue: #0EA5E9;
  --mola-border: #DCEAF3;
  --mola-muted: #64748B;
}
.stApp { background: #F7F9FC; color: #123047; }
[data-testid="stHeader"] { background: #FFFFFF; }
[data-testid="stSidebar"] {
  background: #0284C7;
  border-right: 1px solid #0369A1;
}
[data-testid="stSidebar"] * { color: #F8FAFC !important; }
[data-testid="stSidebar"] input {
  color: #0284C7 !important;
  background: #FFFFFF !important;
}
[data-testid="stSidebar"] [data-baseweb="select"] * {
  color: #0284C7 !important;
}
[data-testid="stSidebar"] button {
  border-color: #7DD3FC !important;
}
h1, h2, h3 { color: #0284C7 !important; letter-spacing: -0.02em; }
p, label, [data-testid="stMarkdownContainer"] { color: #263B53; }
[data-testid="stMetric"] {
  background: #FFFFFF;
  border: 1px solid #DCEAF3;
  border-radius: 12px;
  padding: 14px 16px;
}
[data-testid="stMetricValue"] { color: #0284C7; }
.stButton > button, .stDownloadButton > button {
  background: #0284C7;
  color: #FFFFFF;
  border: 1px solid #0284C7;
  border-radius: 8px;
  font-weight: 600;
}
.stButton > button:hover, .stDownloadButton > button:hover {
  background: #0EA5E9;
  border-color: #0EA5E9;
  color: #FFFFFF;
}
div[data-testid="stForm"], div[data-testid="stExpander"],
div[data-testid="stFileUploader"], div[data-testid="stAlert"] {
  border-radius: 12px;
}
hr { border-color: #DCEAF3; }
small, [data-testid="stCaptionContainer"] { color: #64748B !important; }
</style>
""", unsafe_allow_html=True)

if "page" not in st.session_state:
    st.session_state.page = "Dashboard"

with st.sidebar:
    st.markdown("# MOLA")
    st.caption("PERSONAL AI STUDIO  |  COMMUNITY EDITION")
    st.divider()
    pages = ["Dashboard", "Video Studio", "Audio Studio", "Character Manager",
             "Workflow Manager", "Project Library", "GPU & Budget", "Settings"]
    st.session_state.page = st.radio("WORKSPACE", pages,
        index=pages.index(st.session_state.page))
    st.divider()
    st.markdown("**CLOUD CONNECTION**")
    comfy_url = st.text_input("ComfyUI API URL", value=st.session_state.get("comfy_url", COMFY_DEFAULT))
    token = st.text_input("Proxy token (optional)", value=os.getenv("COMFYUI_API_TOKEN", ""), type="password")
    st.session_state.comfy_url = comfy_url
    st.session_state.comfy_token = token
    if st.button("Test connection", use_container_width=True):
        ok, msg = check_comfy(comfy_url, token)
        st.success(msg) if ok else st.error(msg)
    st.divider()
    gpu_rate = st.number_input("GPU USD/hour", min_value=0.01, value=GPU_RATE_DEFAULT, step=0.01)
    budget = st.number_input("Monthly budget USD", min_value=1.0, value=BUDGET_DEFAULT)
    hours_cap = st.number_input("Monthly GPU hours cap", min_value=1.0, value=HOURS_DEFAULT)
    volume_gb = st.number_input("Network Volume GB", min_value=1, max_value=40, value=VOLUME_DEFAULT)
    storage_rate = st.number_input("Storage USD/GB-month", min_value=0.0, value=STORAGE_RATE_DEFAULT, step=0.01)
    st.caption("Laptop integrated GPU supported. AI inference runs on RunPod.")

base = st.session_state.comfy_url
token = st.session_state.comfy_token
page = st.session_state.page
hours, gpu_cost = monthly_usage()
storage_cost = volume_gb * storage_rate
total_estimate = gpu_cost + storage_cost

if page == "Dashboard":
    st.title("Dashboard")
    st.caption("Your personal cloud-rendering workspace.")
    cols = st.columns(4)
    cols[0].metric("GPU hours", f"{hours:.2f} h", f"Limit {hours_cap:.0f} h")
    cols[1].metric("GPU spend", f"${gpu_cost:.2f}")
    cols[2].metric("Storage estimate", f"${storage_cost:.2f}", f"{volume_gb} GB")
    cols[3].metric("Estimated total", f"${total_estimate:.2f}", f"Budget ${budget:.2f}")
    online, message = check_comfy(base, token)
    st.success("ComfyUI online") if online else st.warning(f"ComfyUI unavailable: {message}")
    running = active_session()
    if running:
        elapsed = (datetime.now(UTC) - datetime.fromisoformat(running["started_at"])).total_seconds()/3600
        st.info(f"GPU timer running: {elapsed:.2f} h. Stop the Pod separately in RunPod.")
    if hours >= hours_cap or total_estimate >= budget:
        st.error("Configured budget limit reached.")
    elif hours >= hours_cap * .8 or total_estimate >= budget * .8:
        st.warning("80% of a configured budget limit has been used.")
    st.subheader("Quick access")
    st.write("Use the left navigation to generate video/audio, manage characters and workflows, or review costs.")
    st.info("Cloud GPU: RunPod RTX A5000 target · Persistent volume: 40GB · Laptop: UI only.")

elif page == "Video Studio":
    st.title("Video Studio")
    st.caption("Text-to-video and image-to-video through RunPod ComfyUI.")
    mode = st.radio("Generation mode", ["Text to Video", "Image to Video"], horizontal=True)
    style = st.selectbox("Visual style", ["Realistic", "Cinematic", "Documentary", "Anime", "3D", "Fantasy"])
    aspect = st.selectbox("Aspect ratio", ["16:9 Landscape", "9:16 Portrait"])
    quality = st.selectbox("Final quality target", ["720p", "1080p"])
    duration = st.selectbox("Story duration", ["5 seconds", "10 seconds", "15 seconds"])
    saved_chars = get_characters()
    char_names = ["None"] + [c["name"] for c in saved_chars]
    char_name = st.selectbox("Character profile", char_names)
    char = get_character(char_name) if char_name != "None" else None
    bible = char["bible"] if char else ""
    reference = None
    if char and char["image_file"]:
        img_path = CHARACTERS / char["image_file"]
        if img_path.exists():
            st.image(str(img_path), width=180, caption=f"Reference: {char_name}")
            reference = type("Upload", (), {"name": img_path.name, "type": "image/png",
                             "getvalue": lambda self: img_path.read_bytes()})()
    prompt = st.text_area("Scene prompt", height=130,
        placeholder="Describe the action, environment, camera movement and lighting...")
    if mode == "Image to Video":
        new_ref = st.file_uploader("Upload reference image", type=["png","jpg","jpeg","webp"])
        if new_ref:
            reference = new_ref
    with st.expander("Character Bible", expanded=bool(bible)):
        st.text(bible if bible else "Create a reusable character in Character Manager.")
    with st.expander("ComfyUI API workflow settings", expanded=True):
        wf = st.file_uploader("Workflow JSON (Save API Format)", type=["json"], key="video-wf")
        prompt_node = st.text_input("Positive prompt node ID", "6")
        prompt_key = st.text_input("Prompt input key", "text")
        image_node = st.text_input("Image loader node ID for I2V", "")
        image_key = st.text_input("Image input key", "image")
    if st.button("Generate video", type="primary", use_container_width=True):
        if hours >= hours_cap or total_estimate >= budget:
            st.error("Budget cap reached. Review RunPod billing before rendering.")
        elif not wf or not prompt.strip():
            st.error("Upload an API workflow and enter a scene prompt.")
        elif mode == "Image to Video" and reference is None:
            st.error("Image-to-video requires a reference image.")
        else:
            try:
                with st.spinner("Submitting job to RunPod ComfyUI..."):
                    image_name = upload_image(base, token, reference) if reference else None
                    final_prompt = (
                        f"CHARACTER IDENTITY — preserve consistently:\n{bible}\n\n"
                        f"STYLE: {style}\nASPECT TARGET: {aspect}\nQUALITY TARGET: {quality}\n"
                        f"DURATION TARGET: {duration}\nSCENE:\n{prompt}"
                    )
                    pid = queue_workflow(base, token, wf.getvalue(), prompt_node, prompt_key,
                                         final_prompt, image_name, image_node, image_key)
                st.success(f"Queued: {pid}")
                outputs = wait_for_outputs(base, token, pid)
                paths = fetch_outputs(base, token, outputs, pid[:8])
                record_job(pid, f"Video / {mode}", final_prompt, paths)
                if not paths:
                    st.warning("No media found in ComfyUI outputs. Check Save Video/Save Image nodes.")
                for p in paths:
                    if p.suffix.lower() in [".mp4", ".mov", ".webm"]:
                        st.video(str(p))
                    elif p.suffix.lower() in [".png", ".jpg", ".jpeg", ".webp"]:
                        st.image(str(p), use_container_width=True)
                    st.download_button(f"Download {p.name}", p.read_bytes(), file_name=p.name, key=f"vid-{p.name}")
                st.caption("Aspect, resolution and duration are targets added to the prompt. Set actual dimensions/frame count in the ComfyUI workflow; use FFmpeg for final encoding.")
            except (
                requests.RequestException,
                ValueError,
                RuntimeError,
                TimeoutError,
                OSError,
                KeyError,
                sqlite3.Error,
            ) as exc:
                st.error(f"Video generation failed: {exc}")

elif page == "Audio Studio":
    st.title("Audio Studio")
    st.caption("Submit a compatible audio workflow to your RunPod ComfyUI server.")
    st.info("Install the audio model/custom nodes on RunPod first (for example, a compatible music or TTS workflow).")
    wf = st.file_uploader("Audio workflow JSON (Save API Format)", type=["json"], key="audio-wf")
    prompt = st.text_area("Music description or speech text", height=130)
    node = st.text_input("Prompt node ID", "6", key="audio-node")
    key = st.text_input("Prompt input key", "text", key="audio-key")
    if st.button("Generate audio", type="primary"):
        if not wf or not prompt.strip():
            st.error("Upload a workflow and enter prompt/text.")
        else:
            try:
                pid = queue_workflow(base, token, wf.getvalue(), node, key, prompt)
                st.success(f"Queued: {pid}")
                outputs = wait_for_outputs(base, token, pid)
                paths = fetch_outputs(base, token, outputs, pid[:8])
                record_job(pid, "Audio", prompt, paths)
                for p in paths:
                    if p.suffix.lower() in [".wav", ".mp3", ".flac", ".ogg"]:
                        st.audio(str(p))
                    st.download_button(f"Download {p.name}", p.read_bytes(), file_name=p.name, key=f"aud-{p.name}")
                if not paths:
                    st.warning("No audio output returned; check workflow output nodes.")
            except (
                requests.RequestException,
                ValueError,
                RuntimeError,
                TimeoutError,
                OSError,
                KeyError,
                sqlite3.Error,
            ) as exc:
                st.error(f"Audio generation failed: {exc}")

elif page == "Character Manager":
    st.title("Character Manager")
    st.caption("Save a stable identity description and reference image for reuse.")
    with st.form("save-character", clear_on_submit=True):
        name = st.text_input("Character name")
        bible = st.text_area("Character Bible", height=210,
            placeholder="Face shape, eyes, nose, skin tone, hairstyle, hair colour, age appearance, body proportions, clothing and accessories...")
        image = st.file_uploader("Reference image", type=["png","jpg","jpeg","webp"])
        submitted = st.form_submit_button("Save character", type="primary")
        if submitted:
            try:
                store_character(name, bible, image)
                st.success(f"Saved {name}")
            except (ValueError, OSError, sqlite3.Error) as exc:
                st.error(f"Could not save character: {exc}")
    st.subheader("Saved profiles")
    for c in get_characters():
        with st.container(border=True):
            left, right = st.columns([1,3])
            with left:
                p = CHARACTERS / c["image_file"] if c["image_file"] else None
                if p and p.exists():
                    st.image(str(p), use_container_width=True)
            with right:
                st.markdown(f"**{c['name']}**")
                st.write(c["bible"])
                st.caption(f"Updated {c['updated_at']}")

elif page == "Workflow Manager":
    st.title("Workflow Manager")
    st.caption("Import and store ComfyUI API-format workflow JSON files locally.")
    upload = st.file_uploader("Import workflow", type=["json"])
    name = st.text_input("Workflow name", placeholder="wan22_i2v_5s")
    if st.button("Save workflow"):
        if not upload or not name.strip():
            st.error("Choose a JSON and enter a name.")
        else:
            try:
                data = json.loads(upload.getvalue().decode("utf-8-sig"))
                safe = "".join(c for c in name if c.isalnum() or c in "-_") or "workflow"
                path = WORKFLOWS / f"{safe}.json"
                path.write_text(json.dumps(data, indent=2), encoding="utf-8")
                st.success(f"Saved {path.name}")
            except (json.JSONDecodeError, UnicodeDecodeError, OSError, TypeError) as exc:
                st.error(f"Could not import workflow JSON: {exc}")
    for p in sorted(WORKFLOWS.glob("*.json")):
        st.download_button(f"Download {p.name}", p.read_bytes(), file_name=p.name, key=f"wf-{p.name}")

elif page == "Project Library":
    st.title("Project Library")
    st.caption("Generated files downloaded to this laptop.")
    files = sorted(DOWNLOADS.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        st.info("No generated files yet.")
    for p in files:
        with st.container(border=True):
            st.write(f"**{p.name}** · {p.stat().st_size/1024/1024:.2f} MB")
            if p.suffix.lower() in [".mp4", ".mov", ".webm"]:
                st.video(str(p))
            elif p.suffix.lower() in [".wav", ".mp3", ".flac", ".ogg"]:
                st.audio(str(p))
            elif p.suffix.lower() in [".png", ".jpg", ".jpeg", ".webp"]:
                st.image(str(p), width=260)
            st.download_button("Download", p.read_bytes(), file_name=p.name, key=f"lib-{p.name}")

elif page == "GPU & Budget":
    st.title("GPU & Budget")
    a, b, c = st.columns(3)
    a.metric("GPU hours this month", f"{hours:.2f} / {hours_cap:.0f}")
    b.metric("Recorded GPU cost", f"${gpu_cost:.2f}")
    c.metric("GPU + storage estimate", f"${total_estimate:.2f} / ${budget:.2f}")
    running = active_session()
    if running:
        elapsed = (datetime.now(UTC) - datetime.fromisoformat(running["started_at"])).total_seconds()/3600
        st.warning(f"Timer active: {elapsed:.2f} h. Stop the Pod separately in RunPod.")
        if st.button("Stop timer and record", type="primary"):
            secs, cost = stop_timer()
            st.success(f"Recorded {secs/3600:.2f} hours / ${cost:.2f}")
            st.rerun()
    elif st.button("Start GPU session timer", type="primary"):
        try:
            start_timer(gpu_rate)
            st.success("Timer started. Start the Pod in RunPod separately.")
            st.rerun()
        except (ValueError, sqlite3.Error) as exc:
            st.error(f"Could not start GPU timer: {exc}")
    st.divider()
    st.write(f"Network Volume: **{volume_gb} GB** (maximum configured value: 40GB)")
    st.write(f"Estimated storage: ${storage_cost:.2f}/month at configured rate.")
    st.caption("Manual estimate only. The app does not read RunPod invoices or stop Pods automatically. Check actual GPU, volume, container disk and transfer charges in RunPod.")

elif page == "Settings":
    st.title("Settings")
    st.subheader("Deployment")
    st.write("Laptop: Windows + integrated GPU + 8GB RAM. Local machine runs only this Streamlit UI.")
    st.write("Cloud inference target: RunPod RTX A5000. Persistent Network Volume: 40GB mounted at /workspace.")
    st.subheader("Connection security")
    st.warning("Use a private SSH tunnel or authenticated HTTPS proxy. Do not expose ComfyUI port 8188 publicly without access controls.")
    st.code("COMFYUI_URL=http://127.0.0.1:8188")
    st.subheader("Local data locations")
    st.code(f"Database: {DB_PATH}\nCharacters: {CHARACTERS}\nWorkflows: {WORKFLOWS}\nDownloads: {DOWNLOADS}")
    st.caption("Back up these folders. Character reference images and prompts may be private.")
