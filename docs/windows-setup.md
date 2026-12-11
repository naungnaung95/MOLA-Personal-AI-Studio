# Windows setup

## Requirements
- Windows 10/11 64-bit
- Python 3.11 x64
- 8GB RAM is sufficient for the lightweight local controller if other heavy apps are closed.
- Integrated GPU only is supported; a dedicated NVIDIA GPU is not required.
- Git optional

The laptop integrated GPU is used only for display/browser rendering. No local CUDA setup or local AI model inference is required. All video, voice and music inference runs on the RunPod Pod.

## Install

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
streamlit run app.py
```

Open `http://127.0.0.1:8501`.

For Windows PowerShell execution-policy errors, activate using:
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## Keep laptop memory usage low
- Do not install Wan, ACE-Step or F5-TTS models locally.
- Close unused browser tabs.
- Download generated videos one at a time.
- Keep local downloads backed up; the app's local SQLite usage ledger is not cloud billing data.
