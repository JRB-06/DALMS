@echo off
cd /d "%~dp0"
uv run --python .venv\Scripts\python.exe python -m dalms.cli %*
