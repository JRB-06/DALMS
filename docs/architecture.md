# Architecture: DALMS

> **Status:** Draft 
> **Owner:** Reiko 
> **Updated:** 2026-12-12

## Overview

A system built in python that runs a chromium session for every run to directly manipulate the AMA LMS website elements to automatically answer the questions contained. It uses a 3 tier flow depending which tier can supply an answer: the **user** provided modules (PDFs) are fed to the LLM as context in the first tier, the second tier is an SQLite file on disk, and the third tier is the **user** provided LLM on its own.

## Components/Tech Stack

- **Language:** Python.
- **Browser:** Playwright.
- **Storage:** SQLite via the standard library, one local file. No server.
- **Context modules:** PDFs the user adds before a run; text is extracted and
  fed into an LLM which supplies an answer.
- **LLM:** API based input before setup; vision-capable model (Groq
  `qwen/qwen3.8-27b`) receives question text plus images from the stem/options.
  Two or more configurations may be stored: the first is the primary LLM, the
  rest are tried in order when it fails to provide an answer (network timeout,
  API error, or empty/unmapped reply). Each keeps its own retry budget and
  5-minute network wait.
- **Output:** terminal overview only. Optionally show API token information
  when the user prompts for it.
- **Question types:** per-type adapters read and fill questions. The same
  resolver serves all types; it returns a scalar for choice, true/false,
  dropdown, blank, and identification, and a list of values for drag-and-drop.

## Data

**Questions: "answers"** - Question database which will be the second tier where the questions scraped will be looked up in the database if it exists. if the question matched, the contained answer is returned and supplied as an answer

## Pipeline

### P-01. Authentication
   Asks for the **user** to provide a link (ex. https://semestralexam.amaes.com/2612/login/index.php).  
   → System runs a playwright session with the provided link and uses creds.json(included in release. but must be filled by user) to log in to the AMA LMS
### P-02. Course selection
  Displays available courses in the **user's** account, as well as how many quizzes are contained    
   → **user** selects a course 
### P-03. Choose Quizzes
  Displays the available quizzes in the selected course  
  → **user** select which quizzes to run automation or an ALL parameter
### P-04.  Parameters
  Includes an ability to add context modules(optional), How many attempts, and if the system will auto-submit  
  → displays the parameters before starting the attempt
### P-05.  Question Scraping and submitting an answer
  Scrapes the questions from the website elements and figure out which type of question and answer the item requires. The first tier sends the question together with the extracted module text to the **user** given LLM API, which supplies an answer using that context; if no modules were given, this tier is skipped and the question runs through the second tier (database). The questions are matched through the database, if a match hits then it supplies the answer, if not then it is skipped and the question runs through the third tier, where the same **user** provided LLM answers without any module context. if every tier fails to provide an answer, the item is skipped.  
  Tier 3 includes the multiple-choice options in the prompt and selects the
  answer from them. Network and LMS errors during P-05 pause the run: wait for
  the network or page to recover, then reload the page and retry the failed
  step. If an error is still unresolved after 5 minutes (network) or 10 minutes
  (LMS or any other P-05 error), that quiz is skipped unsubmitted — even with
  auto-submit on — and the run continues with the next quiz in the queue.
  → submits the attempt (unless the quiz was skipped with `skipped: error`) 
### P-06.  Overview
  display information regarding the attempts during the run, including the
  number answered, the number skipped, and which tier supplied each answer  
  → terminate program 


## Operations

- **Setup:** Python + Playwright setup. `creds.json` is included in the release but must be filled by the user; the LLM key is supplied before setup. Keep credentials and keys out of the database and logs.
- **Run:** `cmd` entry point in release 1; one Chromium session per run; cannot run two instances at the same time. Typing `quit` at any pipeline prompt terminates DALMS immediately without submitting to or changing anything on the AMA site. Ctrl+P pauses the pipeline even during P-05 and opens a prompt where `quit` ends the run and any other input resumes.
- **State:** SQLite via the standard library, one local file, no server. If a step fails during P-05, the failed step is retried while waiting for recovery; if the wait exceeds its ceiling, that quiz is skipped unsubmitted and the run otherwise continues. As a preflight, P-05 does not start until the database has been checked to be working.
- **Output:** terminal overview only; optionally show API token information when the user prompts for it.

## Decisions & risks

- **Unanswerable questions:** skipped, not guessed and not fatal. The overview
  reports how many were skipped.
- **Question identity:** the normalised question stem. Reordered options do not
  make a new question.
- **Review timing:** read in the same session immediately after submission.
- **Wrong options:** not excluded from the LLM prompt in v1. In v1.1.0 tier 3
  includes the multiple-choice options as A/B/C and maps the LLM's letter or
  text reply back to an option; a question with a rejected guess goes to the
  LLM afresh.
- **Connectivity:** a short preflight request to the AMA site; no connection,
  no login prompt. Inside P-05 a network error is waited out instead of ending
  the run; the queue moves on only when the 5-minute network ceiling expires.
- **Attempts and score:** both read from the LMS page elements — available
  attempts are displayed in P-04, and the score after submission decides
  whether P-05 re-attempts (skipped at 100%).
- **Images:** images in the question stem or options are passed to the vision
  LLM; no OCR or local image model. Groq allows up to 5 images per request —
  items with more are skipped. Model ID is a preview and may change.

