---
name: security-threat-audit
description: >
  Run a read-only security audit of any project: map the architecture and services, plan
  every attack vector that applies, review them, and write a prioritized report explaining
  the attack each finding enables and why it matters. It reports and never fixes. Use when
  the user asks for a security audit, threat model, attack surface or vulnerability review,
  "is this secure", "auditoría de seguridad", "vectores de ataque", or a security check
  before launch.
---

# Security Threat Audit

Audit a project the way an attacker would study it: learn what it is made of, work out
every way in, check each one, and tell the owner (the person who asked for the audit) what
was found, what attack it allows, and why it deserves fixing. This skill produces a plan
and a report and fixes nothing. Fixing is a separate decision the owner makes after
reading the report, because a fix to auth or authorization done without context can lock
users out or hide the real flaw. Assume the code is public and the attacker has an AI
assistant reading it. Obscurity counts for nothing. A flaw that takes a human a week to
find takes a model minutes.

## Hard rules (never violate)

1. **Read-only.** No code edits, no commits, no PRs, no changes in any service console.
   The only file written is the report.
2. **Only the owner's project.** Audit the repo and the services that belong to the owner.
   Never probe third-party systems.
3. **No spending without permission.** Anything that consumes LLM quota, paid API calls or
   cloud resources needs an explicit yes first, with an estimate of the cost.
4. **No attacks on production.** Reproduce findings locally or in a test environment.
   Against production, run only harmless read-only checks (response headers, status
   codes) and only after the owner agrees. The exposed paths check in Phase 4 follows the
   same rule and runs only on domains the owner controls. It can read a bounded part of
   each response in memory to compare it with a signature, and never prints or saves it.
5. **The report is private.** Write it outside the repo or to a gitignored path. If no
   such path exists, ask where to put it. Never put findings in a public issue, PR, commit
   message or code comment, because in an open source repo that publishes the attack
   before the fix.
6. **Secrets stay out of the report.** If a secret is found, record where it is and what
   it grants, never its value.
7. **Write the report in the language the owner is speaking.**

## Phase 1 — Map the system

You cannot list attack vectors for a system you have not mapped. Read before judging.

Read, in this order, whatever exists:

1. Agent and project docs: `AGENTS.md`, `CLAUDE.md`, `README`, architecture docs.
2. Manifests and lockfiles, to learn the stack and its dependencies.
3. Every entry point: pages, API routes, server actions, RPC handlers, webhooks, cron
   jobs, queue consumers, CLI commands, MCP servers, agent tools.
4. Middleware and auth wiring.
5. Data layer: schemas, queries, client-reachable database rules (Firestore rules,
   Supabase RLS, storage rules).
6. Infra and deploy config: hosting config, Dockerfiles, IaC, env examples, headers
   config.
7. CI: workflows, branch rules, Dependabot config.
8. Any earlier audit report. If one exists, list what changed since its date with
   `git log --since` and weight the review toward the changes, while still re-checking
   its High findings.

Produce an inventory with these parts:

- **Components**: frontend, backend, workers, agents, with the framework of each.
- **External services**: hosting, auth provider, databases, storage, LLM providers,
  payment, email, third-party APIs. For each, note what credentials the app holds and what
  they can do.
- **Domains**: every domain, subdomain and direct deployment URL, production and preview.
- **Actors**: anonymous visitor, signed-in user, member of another tenant, admin,
  third-party content author, CI contributor from a fork.
- **Assets**: what an attacker would want. User data, credentials, money (quota and
  billing), the ability to act as someone else, the app's reputation.
- **Trust boundaries**: every place data crosses from a less trusted actor to a more
  trusted component. Browser to server, server to database, third-party data into an LLM
  context, fork PR into CI.

If something cannot be determined from the repo (which services are live, how they are
configured), write it down as an open question instead of guessing.

## Phase 2 — Threat model and audit plan

For each entry point and trust boundary, ask four questions:

1. Who can reach this, and with what identity?
2. Which inputs do they control, including ones the UI never exposes?
3. What does this code trust that it should verify?
4. What does it cost the owner if this is called a million times?

Then read `references/vector-catalog.md` in full and select every section that matches a
component in the inventory. Skip sections for things the project does not have, and say
which were skipped and why, so the owner can catch a wrong assumption.

Write the audit plan as a table:

| Area | Vectors to check | How | Needs |
|---|---|---|---|
| e.g. API authorization | IDOR on every route, enumeration, mass assignment | Static read of each handler | Nothing |
| e.g. Agent tools | Indirect injection through third-party titles | Local test against the model | LLM quota, approval |
| e.g. Hosting | Preview env isolation, direct URL bypass | Console review | Owner |

**Stop and show the inventory and the plan. Wait for approval before Phase 3.** The owner
knows things the repo does not: which services are live, what worries them, what is out
of scope. If running unattended, continue with the static checks only and mark everything
else as pending.

## Phase 3 — Review

Work through the plan one area at a time.

- **Trace, do not pattern-match.** Follow each input from the entry point to where it is
  used (query, HTML, shell, URL fetch, prompt, tool call). A finding is a path an attacker
  can walk, not a suspicious-looking line.
- **Cover every route, not a sample.** Authorization bugs live in the one handler that
  forgot the check. Enumerate all handlers and tick each one off.
- **Record what held up.** When a vector was checked and the defense worked, note it with
  the file that enforces it. The owner needs to know what is solid, and the next audit
  needs a baseline.
- **Record evidence as you go**: file and line, the input, the sink, and whether you
  confirmed it or only read it.
- **Keep proof of concept local.** If a finding needs reproduction, do it against a local
  or test instance.
- **Look for sensitive files that the deploy publishes.** Search `public/`, `static/` and
  the build output for the files in `references/exposed-paths.md`. Look for static servers
  that point at the repo root, `COPY . .` without a `.dockerignore`, and gaps in the
  hosting ignore files (`.vercelignore`, `.gcloudignore` and similar).

## Phase 4 — Live and owner-only checks

Some facts exist only in running systems and consoles. List them as a checklist the owner
can run, each with the exact command or console location and the expected result. Run the
harmless ones yourself only after approval. Adapt commands to the stack. Examples:

```bash
# Security headers
curl -sI https://DOMAIN | grep -iE 'strict-transport|content-security|x-frame|x-content-type|referrer-policy'

# Protected route without a session: expect 401 on the domain AND on the direct deployment URL
curl -s -o /dev/null -w '%{http_code}\n' https://DOMAIN/api/PROTECTED
curl -s -o /dev/null -w '%{http_code}\n' https://DIRECT-DEPLOY-URL/api/PROTECTED

# Sensitive files published by URL. The script is in this skill's folder.
scripts/check-exposed-paths.sh --prefix /REPO-FOLDER https://DOMAIN https://DIRECT-DEPLOY-URL

# Dependencies
npm audit --omit=dev
pip-audit

# Branch protection
gh api repos/OWNER/REPO/rulesets
```

For console items (auth provider settings, service account roles, API key restrictions,
billing budgets, MFA), name the exact screen and what the safe setting looks like. If the
owner wants them reviewed through their browser, read only, and change nothing.

### Exposed paths

Run `scripts/check-exposed-paths.sh` against every approved domain and against the direct
deployment URL. Add `--prefix` for each real app folder in the repo, and `--wordpress` only
if the inventory includes WordPress. If the owner does not approve, leave the full command
in the owner checklist. Read "Reading the results" in `references/exposed-paths.md` before
judging the output: a 200 alone proves nothing, and an `ERROR` is an untested path.

**If a secret is exposed**, tell the owner immediately, without waiting for the report and
without showing the value. Recommend this order:

1. Rotate the credential.
2. Remove the file from the deploy.
3. Purge the CDN cache.
4. Review the access logs for earlier downloads.

Removing the file is not enough, because anyone who already downloaded it still holds a
working credential.

## Phase 5 — Write the report

Structure:

1. **Summary**: three to five lines. Overall posture, count by severity, the one thing to
   fix first.
2. **System map**: the inventory from Phase 1, so the report stands alone, and the rate
   limit coverage table from the catalog's "Abuse and resource limits" section. A
   firewall rule that the repo does not show goes to the owner checklist as "Needs owner
   check", never as missing. Add the exposed paths coverage, with one row per domain in the
   inventory. A domain that was not tested says "Pending":

| Domain | Paths tested | EXPOSED | REVIEW | REDIRECT | NOT EXPOSED | ERROR |
|---|---|---|---|---|---|---|

3. **Findings**, ordered by severity. Each one uses this template:

```markdown
### [H-1] Short title that names the flaw
- **Severity**: High | Medium | Low
- **Confidence**: Confirmed | Likely | Needs owner check
- **Component**: which part of the system
- **Where**: path/to/file.ts:42 (or the console setting)
- **Attack type**: the class, e.g. IDOR, stored XSS, indirect prompt injection, SSRF
- **Attack scenario**: who the attacker is, what they need, and what they do, step by step, in plain language
- **Impact**: what they get. Which data, which accounts, how much cost
- **Why it matters**: why this deserves the owner's time, in terms of users, money or trust
- **What to consider for the fix**: the direction and the trade-offs, not the code
- **How to verify it is fixed**: the check that should pass afterward
```

4. **What held up**: vectors checked where the defense worked, with the file or setting
   that enforces it.
5. **Not covered**: catalog sections skipped and why, plus anything that could not be
   determined.
6. **Owner checklist**: the Phase 4 items still pending, with commands.
7. **Suggested order of repair**: grouped so related fixes land together, with High items
   first and quick wins flagged.

Severity rubric, so ratings stay consistent between audits:

- **High**: an anonymous or ordinary signed-in user can read or change another user's
  data, take over an account, run code, obtain secrets, or run up unbounded cost.
- **Medium**: real impact but it needs a condition: victim interaction, a privileged role,
  a second flaw, or the damage is limited in scope.
- **Low**: hardening and defense in depth, or information leaks with no direct path to
  harm.

For exposed paths, an active secret, a downloadable git repo or a dump with data is High.
Rate a file without secrets by its content. Scanner attempts in the logs are not a finding,
because every public site receives them.

Rate by what the attacker gains and how easily, not by how alarming the bug class sounds.
Do not inflate. A report where everything is High tells the owner nothing about where to
start.

## Phase 6 — Verify

Re-read the saved report against these checks:

1. Every finding names a file and line or a console setting, and carries a confidence.
2. No secret value appears anywhere in the report, only where the secret lives and what
   it grants.
3. The report path is outside the repo, or `git check-ignore <report-path>` exits 0.
4. Every entry point from the inventory appears under Findings or What held up.
5. Every skipped catalog section appears under Not covered, with the reason.
6. Every severity matches the rubric in Phase 5.
7. Every domain from the inventory appears in the exposed paths coverage as tested or
   pending.

Fix any failing check in the report and rerun the checks. If a check cannot pass (for
example, no gitignored path exists and the owner has not named one), stop and ask the
owner before handing off.

## Report

Present the summary in the chat, in the owner's language, and ask which findings the owner
wants to address and in what order. Stop there. Do not start fixing unless the owner asks,
and treat that as a new task.

```
## Security threat audit — <project>

<summary from the report: overall posture, count by severity, the one thing to fix first>

Report: <path>

Which findings do you want to address, and in what order?
```
