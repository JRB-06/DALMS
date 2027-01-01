# Spec: DALMS

> **Status:** Draft 
> **Owner:** Reiko
> **Last updated:** 2026-12-12

## 1. Intent

DALMS is a personal, terminal-based system that automatically answers the quizzes and exams in AMA's Moodle-based LMS. The owner supplies their login, picks a
course, and runs DALMS to finish the quizzes for you. The point is to get the assessments
done without sitting through them by hand.

## 2. Goals

- Log in with the user's USN and password,
- display available courses and the quizzes contained in each in the user's LMS account which users can select and pick which quizzes should DALMS run
- manipulate the website elements to automatically answer the question
- Answer each question through three tiers in order: LLM with the context
  modules, database, then LLM alone; tier 3 includes the multiple-choice
  options in the prompt and selects the answer from them.
- Handle AMA's question types: multiple choice, true/false, fill in the blank,
  identification, dropdown, and drag-and-drop fill-in with correct answers.
  Adding a new type should mean adding one adapter, not changing the resolver.
- Read images embedded in a question stem or its options and pass them to the
  LLM as context.
- Return a short overview in the terminal.
- Check for an internet connection before the user is asked to log in.
- Easy to navigate terminal-based UI
- Keep P-05 alive through network and LMS errors: wait for recovery, retry the
  failed step, and skip only the affected quiz unsubmitted when the wait
  exceeds its ceiling.
- Support two or more LLM configurations: the first is primary, the rest are
  fallbacks.



## 3. Non-goals

- A GUI.
- Guessing when no tier produces an answer.
- A commercial/hosted service
- Any site other than AMA's LMS


## 4. Acceptance criteria

- [ ] **Preflight:** offline → error and exit before any login prompt.
- [ ] **Database preflight:** P-05 does not start until the database has been
      checked to be working.
- [ ] **Login:** valid URL + filled creds → course list; invalid creds stop before P-02.
- [ ] **Scraping:** fixed 10-question sample → stems, options, types, and
      drag-and-drop slot counts captured correctly.
- [ ] **Tier order:** modules present → LLM with module context first, DB only
      on miss, LLM alone only when DB misses; overview records which tier
      answered each item.
- [ ] **One-adapter rule:** adding a new type needs a new adapter only,
      no resolver change.
- [ ] **Skip-not-guess:** all tiers fail → item skipped, not guessed, and
      counted in the overview.
- [ ] **Multi-value:** drag-and-drop with N slots returns a list of N values.
- [ ] **Overview:** reports answered/skipped counts, shows `State: skipped: error`
      for quizzes abandoned on an error, and terminates cleanly.
- [ ] **Early exit:** `quit` at any pipeline prompt, or at the Ctrl+P pause
      prompt, ends the run without submitting to or changing anything on the
      AMA LMS website.
- [ ] **Pause:** Ctrl+P at any point, including during P-05, opens a prompt
      that accepts `quit` to end the run or any other input to resume.
- [ ] **P-05 network error:** a network failure during P-05 waits for the
      network instead of ending the run and does not skip the answer tier; when
      the wait passes 5 min the quiz is skipped unsubmitted, marked
      `(skipped: error)`, even with auto-submit on.
- [ ] **P-05 LMS timeout:** an unreachable LMS or a page that has not finished
      loading is waited out and reloaded before questions are read; when the
      wait passes 10 min the quiz is skipped unsubmitted, marked
      `(skipped: error)`, and the next quiz proceeds.
- [ ] **P-05 no fatal errors:** any other unresolved P-05 error pauses the run
      until resolved; after 10 min the quiz is skipped unsubmitted, marked
      `(skipped: error)`, and the run continues.
- [ ] **Tier-3 choices:** tier 3 includes the multiple-choice options in the
      prompt with A/B/C letters; letter replies in any case, with or without
      the option text, map back to one of those options.
- [ ] **LLM fallback:** with two or more configurations, the first is used
      first and the others answer when it fails.
- [ ] **LLM add guard:** `--llm add` with no existing base configuration throws
      an error.

## 5. Constraints & assumptions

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
- Requires at least one LLM configuration (key, provider, model, base URL);
  additional configurations act as fallbacks.
- The 5- and 10-minute ceilings start only when an error is detected; they do
  not limit a normal run.
- The LLM is configured to provide only the answer, without explanations; it
  is vision-capable (Groq `qwen/qwen3.8-27b`) so it can read question images.


