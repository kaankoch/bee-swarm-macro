@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo First run: setting things up, this takes a minute...
  python -m venv .venv || (echo Install Python 3.12 from python.org first, tick "Add to PATH". & pause & exit /b)
  .venv\Scripts\python -m pip install -r requirements.txt
)
start "" .venv\Scripts\pythonw.exe main.py
