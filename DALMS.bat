@echo off
cd /d "%~dp0"
if "%~1"=="" (
  cmd.exe /k
) else (
  uv run --python .venv\Scripts\python.exe python -m dalms.cli %*
)
