# AURA
AUtomatic Responder for Assessments

## Setup 

### 1. Environment and dependencies setup
> uv --version  

if missing: winget install astral-sh.uv  

> uv venv .venv --clear  

> uv pip install --python .venv\Scripts\python.exe -r requirements.txt  

> uv run --python .venv\Scripts\python.exe python -m playwright install chromium  

> uv run --python .venv\Scripts\python.exe python -m pytest -q    

Expected Result:  __ passed in _s  


### 2. Open creds.json on key/ and input credentials on value fields (case-sensitive)

### 3. Run **--llm** for llm configuration (find an API for LLM models that are available for use)  
**Required values for configuration**  

Provider:[Any name, (Recommended: Input value with the name of the API provider)]  

Model: [Check models of API provider that are available for use (Recommended: Use models with vision capabilities)]  

Key: [API key given by your provider (this value is sensitive and hidden from input when prompted)]  

Base-url: [Can be auto-filled (press **enter** if available), if auto-fill is not available manual input is required]  

### 4. Add LLM cofigurations (optional) **-llm add**
Required values are similar needed for Step 3



## Run

Open DALMS.bat    
Note: Windows may warn about an unknown publisher because the script isn't code-signed.

Opening and login to LMS:  
> DALMS --url"link-to-LMS"  

Parameters available:   
**--auto** == automatic submission on the LMS, Toggled off means the quiz will be left **in progress**  (default: off)    

**--module "C;\path\to\modules"** == uses PDF files to improve context for LLM  (default: none)  

**--attempt 2** ==  retries and uses another attempt if 100% score is not reached until it either reaches 100% or reaches max attempts  (default: 1)  

(Not including the parameters uses the default)  
> DALMS --url"link-to-LMS"  --module "C:\modules\chapter1.pdf" --attempt 2 --auto  
> DALMS --url"link-to-LMS"  --auto  

Choose a course and input the number associated with it
> 1  

Pick target quizzes on the course using a number+comma parameter or "all" to target everything
> (1,2,3) or 1,2 or all or (all)

