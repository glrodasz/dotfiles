# House style for skills in `~/dotfiles/skills` and `~/.skills.local`

Local conventions layered on top of the upstream best practices. Derived from the most
recent, most consistent skills (`branch-test-plan`, `branch-comment-cleanup`,
`a11y-page-audit`). Where a rule here and the digest conflict, the digest wins.

## Layout

- One directory per skill: `<skill-name>/SKILL.md`. Optional `scripts/` (executed),
  `references/` (read on demand), `assets/` (data or templates the skill copies into a
  project, e.g. seed token files). No other top-level files.
- `name` equals the directory name.
- Skills are symlinked into `~/.claude/skills`, `~/.cursor/skills-cursor` and
  `~/.agents/skills` by `make slink-skills`, so everything must be self-contained and
  path-relative.

## Frontmatter

- Fields: `name`, `description`, and only when the skill must never auto-trigger,
  `disable-model-invocation: true`. A slash-only skill (`disable-model-invocation: true`)
  may also pre-approve its commands with `allowed-tools` and hint its arguments with
  `argument-hint`. A skill that pre-approves tools must be slash-only, so it never runs
  them without the user typing its command. Nothing else.
- Names are kebab-case noun phrases naming the deliverable or target
  (`branch-test-plan`, `prod-page-audit`, `env-example-sync`). No verb-first names.
  Exception: `harvest-reviews` keeps its name because renaming it would change the
  `/harvest-reviews` command.
  The name alone must say what the task is, because Codex CLI hides descriptions by
  default.
- `description` uses the YAML folded block (`description: >`) when it exceeds one line,
  wrapped at ~90 columns, indented two spaces.
- Description shape, in order:
  1. Imperative verb + what it does, one or two sentences. An em-dash clause sharpens the
     scope (`— audit, fix, and verify, not just a report`).
  2. `Use when the user …` / `Use whenever the user …` followed by the concrete phrases a
     user would type, comma-separated, quoted where they are literal questions.
- Third person, no "I", no "you can", no "This skill should be used when".

## Body

- Opens with `# <Human-Readable Title>` (Title Case), then one short paragraph stating the
  goal and the guardrail (what is never touched, what is never written to disk).
- Sections are H2, in this order when they apply:
  - `## Hard rules (never violate)` — numbered, only for skills that edit user files and
    have three or more guardrails. One or two guardrails may stay in the opening
    paragraph instead.
  - `## Inputs` — default paths, sources and output, and how invocation args override
    them; only for skills that take arguments or default paths.
  - Reference sections — rules, decision tables, vocabularies, examples — as H2s with
    descriptive names (`## Grouping rules`, `## Refactor gate`), so every rule is read
    before the phases that apply it. One used by a single phase is an H3 inside that
    phase instead; one that is long or only sometimes needed goes to `references/`.
  - `## Phase 0 — <Scope / Understand the target>` … `## Phase N — Verify` — em-dash
    (`—`) separator, "Phase" not "Step", sentence-case titles.
    A Verify phase is a loop, not a list: it says to fix any failing check and rerun the
    checks before the report, and what to do when a check can't pass (restore, stop, or
    list it under "Still needs human attention").
  - Delivery phases — push, publish, open a PR, apply a validated plan — come after
    Verify and run only once it passes (`## Phase 6 — Deliver`). They are the only
    phases allowed after Verify; nothing else but `## Report` and
    `## Notes & edge cases` follows it.
  - `## Report` — followed by a fenced template the model fills in. Report templates
    typically contain `### Changes made`, `### Still needs human attention`.
  - `## Notes & edge cases` — bolded lead-in per bullet (`- **Big diffs**: …`). Always last.
- Substeps inside a phase are numbered lists; H3 only when a phase has named sub-areas
  (`### 1.2 Focus ring system`).
- Prose wraps at ~90 columns. Code, tables, and URLs are exempt.
- Commands are inline code with the exact invocation. Scripts are introduced with
  `Run:` (execute) or `See` (read as reference).
- Bundled scripts that act on a target repo are run from that repo's root as
  `python3 <skill-directory>/scripts/<script>` — never from the skill directory, where the
  current directory would resolve to the dotfiles repo. Exception: skills that pre-approve
  commands in `allowed-tools` or inject shell output with `!` use `${CLAUDE_SKILL_DIR}`,
  because those need a real variable (`harvest-reviews`, `team-reviewer`).
- Checklists use `- [ ]` inside a fenced block when the model should copy and tick them.
- Output goes to the chat response unless the skill's purpose is to write a file; any
  file write or external post is preceded by an explicit yes from the user.
- No "Old patterns" needed yet — none of the skills carry deprecated paths.

## Tone

- Terse, imperative, specific. No explanations of things the model already knows.
- Say what *not* to do where a plausible wrong turn exists ("no invented flows, no
  generic 'test the happy path' filler").
- Prefer a stated default over a menu of options.
