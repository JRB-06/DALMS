# DALMS
Destroy AMA LMS 

## Setup 

> uv --version  

if missing: winget install astral-sh.uv  

> uv venv .venv --clear  

> uv pip install --python .venv\Scripts\python.exe -r requirements.txt  

> uv run --python .venv\Scripts\python.exe python -m playwright install chromium  

> uv run --python .venv\Scripts\python.exe python -m pytest -q    

Expected Result:  passed in s

## Run

Open DALMS.bat  

> DALMS --url"(link to LMS)"  

> 

