# Spec: DALMS

> **Status:** Draft 
> **Owner:** Reiko
> **Last updated:** 2026-11-30

## 1. Intent

<!-- What problem exists today? Why solve it now? What happens if we do nothing? -->
DALMS is a personal, terminal-based system that automatically answers the quizzes and exams in AMA's Moodle-based LMS . The owner supplies their login, picks a
course, and runs DALMS to finish the quizzes for you. The point is to get the assessments
done without sitting through them by hand.

## 2. Goals

<!-- What this must accomplish. Write these as checkable outcomes. -->
- Log in with the user's USN and password,
- display available courses and the quizzes contained in each in the user's LMS account which users can select and pick which quizzes should DALMS run
- manipulate the website elements to automatically answer the question
- Answer each question through three tiers in order: context module, database,
  LLM.
- Handle AMA's question types: multiple choice, fill in the blank,
  identification, dropdown, and drag-and-drop fill-in with correct answers.
  Adding a new type should mean adding one adapter, not changing the resolver.
- Target roughly 80% accuracy on a run.
- Return a short overview in the terminal.
- Check for an internet connection before the user is asked to log in.
- Easy to navigate terminal-based UI



## 3. Non-goals

<!-- What is explicitly out of scope. Prevent scope creep here. -->
- A GUI.
- Guessing when no tier produces an answer.
- A commercial/hosted service
- Any site other than AMA's LMS


## 4. Acceptance criteria

<!-- Given/When/Then, or a checklist. How do we know each requirement is done? -->

- [ ] Open the link given by the user
- [ ] Sucessflly log in to the AMA LMS website
- [ ] displays the available courses in the user's account
- [ ] displays the quizzes contained in the course selected
- [ ] scrape the questions accurately 
- [ ] automatically answer the questions scraped 

## 5. Constraints & assumptions

<!-- Technical, legal, budget, timeline constraints. Assumptions that, if false, change the spec. -->
- Personal project: low setup and no running cost beat scale.
- The review is available immediately after submission, in the same session.
- AMA LMS constraints: limited attempts depending on the quizzes, limited time for every attempt depending on the quiz, cannot run two instances at the same time
- A question type may need more than one value: drag-and-drop items have
  several slots. Answers are stored as JSON so the schema does not change per
  type. 
- The tool runs only with an internet connection. A preflight check happens
  before login; if offline, it reports and exits.
- The tool handles the owner's student credentials. Automating graded
  assessments may breach AMA's terms; the owner has accepted that risk, but
  credentials and keys must still be kept out of the database and logs.
- Requires an LLM key
- the LMS is already configured to provide only the answer


