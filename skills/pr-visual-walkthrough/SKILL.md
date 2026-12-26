---
name: pr-visual-walkthrough
description: >
  Build an interactive, step-by-step visual walkthrough of a pull request from a minimal
  runnable example of the change. The example is traced line by line and rendered as one
  HTML page with highlighted code, who calls whom, local variables, state, events, console
  output, a simulated user interface, and before and after modes. Use when the user runs
  /pr-visual-walkthrough, asks to explain a PR or branch visually, with an example, as a
  diagram, trace or code flow, wants to see how the code runs step by step, or says
  "explícame este PR con un ejemplo", "paso a paso" or "muéstrame el flujo". Built first
  for Google ADK agents and open to any app or language. For a written overview of what
  changed and why, use branch-change-overview instead.
---

# PR Visual Walkthrough

Explain a pull request by running a small example of it. The reader clicks through the
example one step at a time and sees the code line, the caller and callee, the variables,
the state and what the user sees; a "before" mode shows the old behavior on the same
example. It teaches the flow; it does not review the code or summarize every file.

Every value on the page comes from a real run of the example, never from memory: that is
what makes the walkthrough trustworthy. Nothing is written into the repository or posted
to GitHub without an explicit yes.

## Files in this skill

| File | Use |
|---|---|
| `scripts/trace.py` | Runs a Python example and records every line, the locals and the state. |
| `scripts/jsonl_trace.py` | Builds the same trace from an example in another language that prints `@@trace` lines. |
| `scripts/draft_steps.py` | Turns a trace into draft steps. |
| `scripts/build_walkthrough.py` | Validates the steps and renders the HTML page. |
| `assets/walkthrough.html` | The page template. Do not edit it per PR. |
| `references/steps-schema.md` | The data format. Read it before you curate steps. |
| `references/adk.md` | Adapter for Google ADK apps. |
| `references/generic.md` | Adapter for every other app and for other languages. |
| `assets/example/` | A finished example (PR 42, a paused shipping quote that resumes, in an ADK agent): `before.py`, `after.py`, `walkthrough.json`. Read `walkthrough.json` to see the target quality. |

## Phase 0 — Find the change

1. If the user gave a PR number or URL, use it:
   ```
   gh pr view <pr> --json number,title,body,baseRefName,headRefName,commits,files,closingIssuesReferences
   gh pr diff <pr>
   ```
2. If not, use the current branch. Use the PR's `baseRefName` when a PR exists. Otherwise
   find the base with `git symbolic-ref refs/remotes/origin/HEAD`, then `main`, `master`,
   `develop`. If more than one base fits, ask.
3. Read the full diff, the changed tests and the PR body.
4. Make a work folder outside the repository: `${TMPDIR:-/tmp}/pr-walkthrough-<pr or
   branch>/`. Put every example, trace and draft there.

## Phase 1 — State the behavior change

Write two sentences about what a user or a caller observes:

- Before: what happened before the PR.
- After: what happens with the PR.

Take them from the PR body, the ticket, the commit messages and the changed tests. Tests
are the best source because they state expected behavior.

If you cannot write both sentences from these sources, ask the user one question. A wrong
"before" makes the whole walkthrough teach the wrong thing.

For a pure refactor, write "Behavior does not change" and show only the after mode. For a
new feature, the before mode shows the feature missing, but only when that helps the
reader.

## Phase 2 — Pick one flow

A walkthrough follows one path through the code. Find it:

1. Start at the changed functions.
2. Go up to the entry point: a route, a tool, an agent turn, a command, an event handler.
3. Go down to the external boundary: another service, a model, a database, a queue.

If the PR has more than one flow, list two or three in one line each and ask the user
which one to show. Prefer the flow that the PR's tests exercise most.

Name the actors (seven or fewer) and the state that persists between steps.

## Phase 3 — Read the adapter

- The changed code imports `google.adk`, or the repository builds ADK agents: read
  `references/adk.md`.
- Anything else: read `references/generic.md`.

The adapter says which parts to look for, which actors to use, how to fake external
systems and how to trace.

## Phase 4 — Write the minimal example

Write one file per mode in the work folder (`before.py` and `after.py`, or the PR's
language).

- Keep it between 40 and 120 lines. Short enough to read in one screen of scrolling.
- Keep the PR's real names: functions, parameters, state keys, statuses, wire fields. The
  reader must recognize the PR in the example.
- Make the before and after files identical except for the changed part. The mode switch
  then shows only the change.
- Replace every external system with a function or class named `fake_<system>`. Return the
  payload shapes from the PR's tests or fixtures.
- Replace every model decision with a function named `simulated_<role>`, for example
  `simulated_model`.
- Make it deterministic. No network, no clock, no random values, no credentials.
- Do not copy secrets, tokens, internal hostnames or real customer data. Use test fixtures
  or invented values.
- Put a two-line docstring at the top: what the example shows, and what is simulated.

Run each file. It must exit cleanly, and its output must match the before and after
sentences from Phase 1. If the output does not match, fix the example, not the sentences.

## Phase 5 — Trace each run

Python:

```
python3 <skill-directory>/scripts/trace.py after.py --functions <example functions> --state <state path> --out after.trace.json
```

Other languages: follow `references/generic.md`, then:

```
python3 <skill-directory>/scripts/jsonl_trace.py --code after.ts --out after.trace.json -- <command that runs it>
```

Check the last line the script prints. Fix the example if it reports an error or
`TRUNCATED`.

## Phase 6 — Draft and curate the steps

1. Draft every mode into one file:
   ```
   python3 <skill-directory>/scripts/draft_steps.py after.trace.json --mode-id after --mode-label "After (PR)" --title "PR <n>: <subject>" --lang <en|es> --state-label <name> --out walkthrough.json
   python3 <skill-directory>/scripts/draft_steps.py before.trace.json --mode-id before --mode-label "Before" --append-to walkthrough.json
   ```
2. Read `references/steps-schema.md` and `assets/example/walkthrough.json`, the target
   quality.
3. Curate each mode down to 12 to 25 steps. The draft has one step per traced event, which
   is too many.
   - Keep: the entry point, each decision (`if`, branch), each state write, each call
     across an actor boundary and its return, and the final output.
   - Merge the events of one statement that spans several lines into one step with all its
     lines.
   - Drop steps that only repeat a loop header, a docstring or a fake's internals.
4. Write the text of every kept step:
   - `group`: the turn, request or phase (`Turn 1`, `Request 2`).
   - `title`: what happens, in 8 words or fewer.
   - `note`: one to three sentences in plain words. Say what to notice and why it matters
     for the PR.
   - `from`, `to`, `label`: the actors from Phase 2 and the call or value on the arrow.
     Replace the draft's `line N` labels.
   - `key: true` on the three or fewer steps that carry the PR.
   - `simulated: true` on every step that comes from a `simulated_` or `fake_` function.
5. Do not change `locals` or `state` values. You can delete a variable that adds nothing,
   and you can shorten a long value with `…`. Every value you keep must be the traced
   value.
6. Fill `change.before` and `change.after` with the Phase 1 sentences, and order the modes
   `before`, then `after`.
7. Add `events` and `chat` when the app has them (see the adapter).
8. Write titles, notes and chat text in the user's language and set `lang` to match. Leave
   the code as it is.

## Phase 7 — Build

```
python3 <skill-directory>/scripts/build_walkthrough.py walkthrough.json --check
python3 <skill-directory>/scripts/build_walkthrough.py walkthrough.json --out walkthrough.html
```

The check fails on any `TODO` left from the draft, a highlighted line outside its file, a
chat item that points at a missing step, and counts out of range. Fix the data and build
again.

## Phase 8 — Verify

Open the page in a headless browser when one is available (Playwright, for example). Click
through every step of every mode and confirm:

- The page shows no error and every step renders.
- Each highlighted line is the line the note talks about. Check this by eye for examples
  traced with `jsonl_trace.py`.
- Each key step points at code that the PR changed.
- The last step of each mode matches its before or after sentence.
- Every step from a `simulated_` or `fake_` function has the simulated flag.
- No secret, token or real customer data appears anywhere on the page.

If a check fails, fix the example or the data, then build and verify again. If a check
still fails, say so in the report and do not publish the page.

## Report

Tell the user where the page is (`walkthrough.html` in the work folder) and how to open
it. In a host that publishes HTML artifacts, publish the page.

```
## PR walkthrough — <PR number and subject>

Page: <path to walkthrough.html, or the published link>
Open it: <command or step>
Flow shown: <entry point → changed code → result>
Simulated: <model decisions and fake systems, or "none">

### Still needs human attention
- <checks that still fail or could not run, or "none">
```

Then offer these follow-ups and wait for an explicit yes:

- copy the page and the example files into the repository (let the user pick the path)
- add a link or a short summary to the PR with `gh pr comment`

## Notes & edge cases

- **Big PRs**: one walkthrough per flow. Offer a second walkthrough for a second flow
  instead of mixing them.
- **No runnable path**: when the flow depends on infrastructure that a fake cannot model,
  say which part is missing and show the closest flow that runs. Do not invent a trace.
- **Model-driven behavior**: the model's choices are simulated. Say so in the subtitle and
  flag the steps.
- **Long values**: the page wraps them, but values over about 200 characters are hard to
  read. Shorten them in the example data (fewer items, shorter strings), not on the page.
- **The page needs the internet for fonts and code colors.** Offline, it falls back to
  system fonts and plain code. Everything else works.
