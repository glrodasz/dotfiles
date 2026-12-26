---
name: branch-change-overview
description: >
  Explain a branch or pull request in plain English: what changed and why, where the
  lines of code went (per part, with share and main files), the decisions worth knowing,
  and a short paragraph to say out loud. Use when the user asks to explain a PR or branch,
  wants a walkthrough or overview of the changes, asks "what did this PR do and why",
  "explícame este PR", or needs to present, demo or defend their changes.
  For a step-by-step visual walkthrough of a running example, use pr-visual-walkthrough
  instead.
---

# Branch Change Overview

Explain a branch or pull request so that its owner can explain it to someone else. The
reader should finish able to answer three questions without opening the diff: why does
this change exist, what did it take in code, and where did the work actually go.

This is an overview, not a code review and not a file-by-file tour. Few steps, simple
words, real numbers.

Write the explanation in English, whatever language the request came in — it gets reused in
PR reviews, standups and demos.

Output is the chat response. Nothing is written to disk or posted to GitHub without asking.

## Phase 0 — Establish the diff scope

1. If the user gave a PR number or URL, use it:
   ```
   gh pr view <pr> --json title,body,baseRefName,headRefName,commits,comments,reviews,closingIssuesReferences
   gh pr diff <pr>
   ```
2. Otherwise use the current branch. If a PR exists for it (`gh pr view`), take the base
   from `baseRefName` — on a stacked PR the base is the parent branch, and diffing against
   `main` would explain someone else's work too.
3. With no PR, detect the base: `git symbolic-ref refs/remotes/origin/HEAD`; fall back to
   `main`, `master`, `develop` (first that exists). If more than one is plausible, ask.
4. `BASE=$(git merge-base HEAD <base>)`, then collect:
   - `git diff $BASE...HEAD` — the full diff, to read
   - `git diff --numstat $BASE...HEAD` — the per-file counts, for the table
   - `git log $BASE..HEAD --reverse --format='%h %s%n%b'` — the history, in order
5. Uncommitted work (`git diff`, `git diff --cached`): include it and say that you did.
6. If the change set is empty, say so and stop.

## Phase 1 — Find the why

Code shows *what* changed. It almost never shows *why*. The reason has to be found, not
reconstructed from the diff. Look, in this order:

- PR title and body
- The linked issue or ticket: `closingIssuesReferences`, a ticket ID in the branch name or
  PR body. Fetch it when it is reachable (`gh issue view`, or a connected tracker tool).
- Commit messages, read in order — they often narrate the route
- Review comments and PR discussion
- Changed tests and docs — they state the intended behavior
- This conversation, when the branch was built in it

If nothing states the reason, ask the user one question ("What prompted this change?")
instead of writing a motive that merely sounds right. A confident wrong "why" is the
worst thing this skill can produce, because the user will repeat it to their team.

## Phase 2 — Group the change into parts

Read the full diff, then group the changed files by **purpose** — what they accomplish
together — not by folder or layer. A part is something you could name in a standup:
"Type filter on the list", "Save status for notes", "Server field and query".

- Aim for 3–7 parts. More than that stops being an overview.
- Every file belongs to exactly one part, so the numbers add up.
- **Tests are always their own row.** How much of the branch is tests is one of the first
  things people ask.
- **Generated code is always its own row** (codegen types, schema dumps). It inflates the
  diff without being work anyone wrote.
- Lockfiles, snapshots and build output stay out of the table. Name them in one line
  under it.

## Phase 3 — Count the lines

Use the `--numstat` output. Never estimate from reading the diff.

- **Added lines** per part: the sum of its files, rounded and prefixed with `~`
  (`~300`). The part total is a size signal, so round numbers read better.
- **Share**: the part's added lines as a percentage of all added lines in the table.
  Shares add up to 100%.
- **Main files**: the two to four files that carry the part, each with its exact count
  (`+82`). Mention the rest in a few words ("page and `.gql` fields").
- When a file was rewritten rather than extended, show both sides and say so:
  `(+157 −155, a rewrite into a read-only table)`. Added-only counts hide rewrites.
- If the branch mostly deletes code, add a **Removed lines** column.

## Phase 4 — Hunt for decisions and insights

Look for the critical decision, the odd choice, and the thing that changed along the way:

- **A change of direction.** The ticket asked for one thing and the branch delivers
  another. A commit reverts or replaces an earlier approach. A file is added and later
  deleted. A review comment reshaped the solution.
- **The gap between the ask and the diff.** Something requested that was not built.
  Something built that nobody asked for, and why it turned out to be needed.
- **Critical decisions.** Choices that are expensive to undo: a schema or API contract
  change, a migration, a new dependency, where state lives, a feature flag.
- **Unusual choices.** A workaround, a hand-rolled solution where a library was the
  obvious pick (or the reverse), a comment that explains a "why", a TODO left on purpose.
- **What the shape of the diff says.** A rewrite where an edit was expected, tests larger
  than the code they cover, one small part that carries all the risk.
- **What was not accounted for.** An unhandled edge case, a new path with no test, a
  migration with no rollback.

For each one, keep three things: what was decided, why, and where you found it.

Separate what is stated from what you infer. "The PR description says the form became
read-only because edits moved to the list" is a fact. "The form was rewritten, probably
to simplify it" is a guess, and must be written as one ("Inferred from the diff: …").
If the history shows nothing notable, say the branch does what it says and move on. Do
not manufacture a plot twist.

## Phase 5 — Write the explanation

Use simple words. Name each thing by what it does for the user before naming the file.
Short sentences. No jargon that is not already the team's own vocabulary.

Sections, in this order:

```
## What changed and why

**Why:** One or two sentences. Where the request came from and the problem it solves.

**How we got there:**
1. First step, in plain words — what had to exist first.
2. Next step — what that made possible.
3. … (3–6 steps, in the order that makes the change easiest to follow,
   which is not always commit order)

## Where the lines went

| Part | Added lines | Share | Main files |
|------|-------------|-------|------------|
| Details page redesign | ~300 | 32% | `RequestForm.tsx` (+157 −155, a rewrite into a read-only table), header with badge and route (+54), page and `.gql` fields |
| Notes save status | ~110 | 12% | `useNotesSave.ts` (+82), `NotesInput.tsx` (+26) |
| Tests | ~287 | 31% | hook tests (+167), filter tests (+50), `NotesInput` (+46) |
| Generated types | ~35 | 4% | `schema.graphql`, `generated/index.ts` |

One or two sentences that read the table for the user: where the weight is, and
anything surprising about it.

## Decisions worth knowing

- **The decision in a few words.** What was chosen, why, and what it replaced or ruled
  out. (Source: PR description / commit `abc123` / review thread / inferred from the diff)

## Say it out loud

One paragraph, 90–140 words.
```

**The "Say it out loud" paragraph** is the part the user will memorize, so write it for
the ear, not the page:

- One chain of reasoning: the problem → what we did → the one decision that matters →
  how it is covered and what is left.
- Link the sentences with "because", "so", "which meant". A chain is easy to remember;
  a list of facts is not.
- First person plural ("we"). No file names, no line counts, at most one number.
- Include the single most interesting insight from Phase 4, phrased the way a person
  would say it: "By the way, the ticket originally asked for X, but we went with Y
  because Z."
- Read it back once. If a sentence needs a breath in the middle, split it.

## Phase 6 — Verify

Before printing:

- Part totals add up to the `--numstat` total, and shares add up to 100%.
- Every file named in the table exists in the diff, with the count shown.
- Every "why" and every decision traces to a source you can name, or is marked as inferred.
- The paragraph says nothing the sections above do not support.

If a check fails, fix the explanation and run every check again. If a "why" has no source
and the user has not answered, mark it as inferred instead of dropping the check.

## Report

Print the explanation in the chat response, then offer two follow-ups and wait for an
explicit yes:

- save it to a markdown file (let the user pick the path)
- post it as a PR comment via `gh pr comment`

## Notes & edge cases

- **Big diffs**: keep to 7 parts by merging the small ones into "Other", and say what is
  in it. If the branch holds two unrelated changes, say so and explain each one
  separately — that is itself an insight.
- **Refactor-only branches**: the "why" is the pain the old shape caused. Say up front
  that behavior should not change, and point at what proves it.
- **Tiny diffs**: skip the table when there is a single part. A two-line fix needs the
  why, the fix, and the paragraph.
- **Someone else's PR**: same output, but the insights lean on the review threads and
  commit history, and more of them will be marked as inferred.
- **Dependency bumps**: lockfile lines stay out of the table, but the bump itself is a
  decision — name the package, the versions, and the reason.
