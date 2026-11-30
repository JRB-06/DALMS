# Architecture: DALMS

> **Status:** Draft 
> **Owner:** Reiko 
> **Updated:** 2026-11-30

## Overview

A system built in python that runs a chromium session for every run to directly maipulate the AMA LMS website elements to automatically answer the questions contained. It uses a 3 tier fallback flow depending which fallback can supply an answer, includes a **user** provided modules(PDF etc..), an SQLite on a local file, and a **user** provided LLM API.

## Components/Tech Stack

- **Language:** Python.
- **Browser:** Playwright.
- **Storage:** SQLite via the standard library, one local file. No server.
- **Context modules:** PDFs the user adds before a run, feeds it into an LLM which will supply the answer.
  an answer from the extracted text.
- **LLM:** API based input before setup
- **Output:** terminal overview only. Optionally show API token information
  when the user prompts for it.
- **Question types:** per-type adapters read and fill questions. The same
  resolver serves all types; it returns a scalar for choice, dropdown, blank,
  and identification, and a list of values for drag-and-drop.
- **Unanswerable questions:** skipped, not guessed and not fatal. The overview
  reports how many were skipped.
- **Question identity:** the normalised question stem. Reordered options do not
  make a new question.
- **Review timing:** read in the same session immediately after submission.
- **Wrong options:** not excluded from the LLM prompt in v1. A question with a
  rejected guess goes to the LLM afresh.
- **Connectivity:** a short preflight request to the AMA site; no connection,
  no login prompt.

## Data

<!-- Stores, what each holds, and who owns it. -->
**Questions: "answers"** - Question database which will be the second fallback where the questions scraped will be looked up in the database if it exists. if the question matched, the contained answer is returned and supplied as an answer

## Pipeline (see design.md for specific design decisions on this pipeline)

### P-01. Authentication
   Asks for the **user** to provide a link (ex. https://semestralexam.amaes.com/2612/login/index.php).  
   → System runs a playwright session with the provided link and uses creds.json(included in release. but must be filled by user) to log in to the AMA LMS
### P-02. Course selection
  Displays available courses in the **user's** account, as well as how many modules are contained    
   → **user** selects a course 
### P-03. Choose Quizzes
  Displays the available quizzes in the selected course  
  → **user** select which quizzes to run automation or an ALL parameter
### P-04.  Parameters
  Includes an ability to add context modules(optional), How many attempts, and if the system wlll auto-submit  
  → displays the parameters before starting the attempt
### P-05.  Question Scraping and submitting an answer
  Scrapes the questions from the website elements and figure out which type of question and answer the item requires. The question is matched through the first fallback (modules) then feeds it into the **user** given LLM API which will supply the answer using context from the modules, if no modules were given the first fallback is skipped and runs the question through the second fallback (database). The questions are matched through the database, if a match hits then it supplies the answer, if not then the fallback is skipped and runs the question through the third fallback (LLM). The question is ran through an LLM using the **user** provided API and supplies the answer that the LLM provides. if every fallback fails to provide an answer, the item is skipped.  
  → submits the attempt 
### P-06.  Overview
  display informations regarding the attempts during the run  
  → terminate program 


## Operations

- 

## Decisions & risks

- 

