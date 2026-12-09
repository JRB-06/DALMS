# Interface: DALMS

> **Status:** Draft 
> **Owner:** Reiko
> **Updated:** 2026-11-30




## UI behavior
command-based navigation. Includes a CMD entry in release
Type `quit` at any prompt in P-01 through P-06 to terminate the run immediately.
Press Ctrl+P at any point, including during P-05, to pause and open a prompt;
`quit` there ends the run, any other input resumes it. Ending the run only
stops DALMS — nothing is submitted to or changed on the AMA LMS website.
1. **`P-01 Authentication`**  
   --url ""
2. **`P-02 Course selection`**  
  Numbered selection  
  **Display:** 1. UGRD-CS6205 Automata Theory and Formal Language  
  **Input:** 1
3. **`P-03 Choose Quizzes`**  
  Numbered selection  || "all" parameter
  **Display:** 1. Prelim 2. Midterm 3. Prefinals
  **Input:** 1, 2 || all
4.  **`P-04 Parameters`**  
  --module "path\to\module"  (optional)
  --attempt 1 (throw error if exceeding max attempts)  
  --auto
  after user selects the quiz the system displays the parameters and a confirmation dialog where the user can confirm or cancel the run. Cancelling terminates the program; confirming lets the system execute P-05
5.  **`P-05 Question scraping and answering`**  
  displays the status of the run (which item it is currently on, which tier it's currently at on the item, which quiz it's currently working on)
6.  **`P-06 Overview`**  
  harvest and display info from LMS with variable as follows:
      Started on [date and time],  
      State	[finished || in progress]   
      Completed [date and time]  
      Time taken	[time]  
      Marks	["score/total items"]  4/10 
      Grade	[(score/total items) * 100 "/ 100"]   40.00/100.00
      (No value: "?")
  overview is automatically displayed each quiz run (overview must be labeled according to which quiz it is), unless auto-submit is off 


## Error cases

### Global

- Internet connection error - no connection/timeout  
- syntax error - invalid syntax  
- LLM error - cannot communicate with LLM, no LLM API connected
- a second instance is already running (only one run at a time)
- Playwright browser missing or fails to launch
- SQLite database file missing, locked, or corrupt
- database preflight failed → P-05 does not start
- a failed step is retried until it works; the run otherwise continues
- credentials or keys about to be written to logs/database — abort
- attempt time limit exceeded mid-run

### P-01 Authentication

- url error: Invalid link  
- credential error: invalid credentials
- username or password empty in `creds.json`
- login timed out

### P-02 Course selection

- input error - invalid input
- no courses found / course list failed to load

### P-03 Choose Quizzes

- input error - invalid input
- no quizzes found
- quiz locked, already completed, or accepting no attempts

### P-04 Parameters

- parameter error - invalid parameter
- `--attempt` exceeds the quiz's maximum attempts
- module path does not exist, is unreadable, or is not a PDF
- no text could be extracted from the context module

### P-05 Question scraping and answering

- question type has no adapter (unsupported type, not fatal)
- scraper found no question or ambiguous elements
- drag-and-drop answer count does not match the number of slots
- database lookup fails or returns a malformed answer
- LLM answer cannot be mapped to any available option
- LLM rate-limited or timed out mid-run
- submission rejected / auto-submit failed
- every tier failed - item skipped (reported in overview, not fatal)

### P-06 Overview

- overview cannot be displayed / run summary data missing


