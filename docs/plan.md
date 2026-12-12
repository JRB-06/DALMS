# Plan: DALMS  

> **Status:** Draft 
> **Owner:** Reiko
> **Last updated:** 2026-11-30

## Implementation Plan (First release)
The system will be built and tested phase by phase and will not proceed to the next until the success criteria is satisfied

### Phase 1: Building dependencies, environments and builds
&emsp;**Success Criteria**    
- The system can communicate with [key](../key/) and use the information contained within
- The system can communicate with playwright
- A working python environment

### Phase 2: Building the questions database
&emsp;**Success Criteria**  
- Populated SQLite questions database with data from https://docs.google.com/spreadsheets/d/e/2PACX-1vTfsDxrtADkSmMAAZdP0TYmFgMKCXyWuZqlvCyiO-lJAdPvJj_WkOJV73D-tARioexc2wsiChW9rcQZ/pubhtml?gid=0&single=true&widget=true&headers=false
- The database can be accessed by the system

### Phase 3: Implement P-01 Authentication
&emsp;**Success Criteria**    
- the system can access the user provided link
- the system can use [creds.json](../key/creds.json) to log in to the user's account
- does not proceed to the next pipeline if an error is found

### Phase 4: Implement P-02 Course selection
&emsp;**Success Criteria**    
- The system displays accurate courses available in the user's account 
- the user can select courses
- does not proceed to the next pipeline if an error is found

### Phase 5: Implement P-03 Choose Quizzes
&emsp;**Success Criteria**     
- The system displays accurate quizzes/exams available in the user's account 
- the user can select which quizzes/exams the system will run its automation 
- the user can select the "all" parameter which selects all quizzes/exams 
- does not proceed to the next pipeline if an error is found

### Phase 6: Implement P-04 Parameters
&emsp;**Success Criteria**     
-  includes an auto-submit feature which will determine whether the system will submit all the answers or the user itself will submit
- includes a context module feature where the user can point modules via a path 
- the system can feed the modules into the LLM
- the modules do not affect future runs after the whole pipeline is completed
- System accurately displays how many attempts are available in each quizzes/exams
- includes the ability to select how many attempts the system would take
- the system does not repeat an attempt when the score has reached 100%  
- does not proceed to the next pipeline if an error is found

### Phase 7: Implement P-05 Question Scraping and submitting an answer
&emsp;**Success Criteria**    
-  the system can manipulate the website elements through playwright
- the system can scrape the question accurately 
- the system can pass images from the question stem and options to the LLM
- the system can figure out what type of question it's encountered
- the system can feed the user provided modules to the LLM as context (first tier)
- skips the first tier if the user did not provide any modules
- the system can run the question through the question database (second tier)
- the system can fetch the answer from the question database if a match was found
- skips the database tier if there is no match through the question database
- the system can run the question through the LLM alone (third tier)
- skips the later tiers if the current tier was able to provide an answer
- the system can understand the LLM provided answer and select an answer that is intended for the item regardless of its question type
- the item is skipped if every tier fails
- retries only the failed step until it works; the run otherwise continues
- submits all answers automatically if (auto-submit) is turned on
- the system re-attempts the quizzes/exams depending on how many attempts the user gave it
- the system skips any re-attempt if its current score has reached 100% 


### Phase 8: Implement P-06  Overview
&emsp;**Success Criteria**    
- displays the run overview accurately and easy-to-read
- skip overview if auto-submit was toggled off



## Implementation plan v1.1.0
New features and major bug fixes. Phase by phase and will not proceed to the next until the success criteria is satisfied
  
## Phase 1. Uncaught Exception Bugs
&emsp;**Success Criteria**    
- Network errors fixes 
- LMS timeout errors fixes
- No uncaught exceptions

## Phase 2. Updated Multi-choice adapter
&emsp;**Success Criteria**    
- Tier 3 LLM now includes the choices as part of the prompt

## Phase 3. LLM configuration update
- Can now support 2 or more LLM configurations


