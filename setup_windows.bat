@echo off
setlocal
cd /d %~dp0
py -3.11 -m venv .venv
if errorlevel 1 (
  echo Python 3.11 x64 is required.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if not exist .env copy .env.example .env
echo Setup complete. Run run_studio.bat
pause
