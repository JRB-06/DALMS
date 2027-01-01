# Interface: DALMS

> **Status:** Draft 
> **Owner:** Reiko
> **Updated:** 2026-12-12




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
  displays the status of the run (which item it is currently on, which tier it's currently at on the item, which quiz it's currently working on); while waiting out an error, the wait is shown instead
  tier 3 shows multiple-choice options as `A. 1, B. 2, C. 3` and accepts `B`, `b`, `B.` or `B. 2` as that option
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
   a quiz skipped because of an error is reported with `State: skipped: error` and is left unsubmitted

## LLM configuration

- `--llm` sets up the primary configuration: provider, model, API key and base URL.
- `--llm add` adds a fallback configuration. It only runs when a primary configuration exists; otherwise it throws an error. The first configuration is the main LLM, and the others are tried in order when it fails to provide an answer (network timeout, API error, or empty/unmapped answer). Each configuration keeps its own retry budget and 5-minute network wait. 


## Error cases

### Global

- Internet connection error - no connection/timeout: before login, error and exit; during P-05, wait for the network and skip the quiz unsubmitted after 5 min  
- syntax error - invalid syntax  
- LLM error - cannot communicate with LLM, no LLM API connected; during P-05 the tier is retried while waiting for the network instead of being skipped
- a second instance is already running (only one run at a time)
- Playwright browser missing or fails to launch
- SQLite database file missing, locked, or corrupt
- database preflight failed → P-05 does not start
- a failed step in P-05 is retried while waiting for recovery; if the wait exceeds its ceiling, the quiz is skipped unsubmitted and the run continues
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
- network error mid-run - wait for the network, then reload and retry; skip the quiz unsubmitted after 5 min
- LMS unreachable or page not fully loaded - wait and reload before reading questions; skip the quiz unsubmitted after 10 min
- other P-05 error - pause until resolved; skip the quiz unsubmitted after 10 min
- quiz skipped on timeout - never submitted, even with `--auto`; marked `skipped: error`; the run moves to the next quiz

### P-06 Overview

- overview cannot be displayed / run summary data missing


