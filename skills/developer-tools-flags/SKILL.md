---
name: developer-tools-flags
description: >
  Add per-user development feature flags to any web app, usually React with a backend:
  one typed flag registry, a floating Feature flags or Dev tools button that opens a
  toggle dialog, overrides kept in a cookie (localStorage without a backend, optional
  database sync across devices), live updates without a page refresh unless a flag needs
  one, and a YAML allowlist of user ids or emails that decides who sees the button in
  production. Use whenever the user wants feature flags, feature toggles, a dev tools
  panel or floating debug button, to try unfinished work in production for selected
  people, to put a feature behind a flag, to add or remove a flag, or to list the flags
  of an app, even if they only say "hide this behind a flag". Not for rollout platforms
  (LaunchDarkly, Unleash, Flagsmith, GrowthBook) or percentage, cohort or customer
  rollouts.
---

# Developer Tools Flags

Add development feature flags that each person turns on or off for themselves. A
floating button opens a dialog that lists every flag. Everybody sees the button in
local, dev and test. In production, only the users in a YAML allowlist see it.

These flags are for development and internal testing. They are not a rollout system.
Do not use them for percentage rollouts, experiments or customer entitlements.

## Hard rules (never violate)

1. One registry. Declare every flag once, in one file, with a key, a description, a
   default and an effect. Code reads flags only through typed keys from that file.
2. The server decides access. In production, the server compares the signed-in user
   with the allowlist. The client only reads the result.
3. Overrides need access. Read stored overrides only after the access check passes. A
   user can edit a cookie by hand, so a forged cookie must not change any flag value.
4. Fail closed. Treat an unknown or missing environment as production. Treat a missing
   or invalid allowlist as an empty list.
5. Validate stored data. Keep only known keys with boolean values. Drop everything
   else. Wrap every storage read and every parse in try/catch.
6. Store overrides, not resolved values. A changed default then reaches every user who
   did not override that flag.
7. Scope overrides to the user. Save the user key with the overrides. Ignore overrides
   that belong to a different user key.
8. Refresh only when the flag needs it. Effect `live` re-renders. Effect `refetch`
   requests server data again. Effect `reload` reloads the page once after the save.
9. Never gate security with a dev flag. Authorization, billing and data access stay
   outside this system, because an allowlisted user can turn on any flag.

## Add, remove or list a flag

To add a flag, add one entry to `FEATURE_FLAGS`. Then read it with
`useFeatureFlag("key")` in React or `isFeatureEnabled(req, "key")` on the server.

To remove a flag, delete its entry. Then fix each type error and keep the code path
that won. Stored overrides for the removed key disappear at the next sanitize.

To list the flags, print each `FEATURE_FLAGS` entry with its key, description, default
and effect.

## Phase 0 — Inspect

When `config/feature-flags.ts` already exists and the user only wants to add, remove or
list a flag, follow "Add, remove or list a flag" and skip the phases.

Find these items and reuse what exists. Do not add parallel config.

- The deploy environment variable. When `lib/environment.ts` from the
  `environment-banner` skill exists, reuse its `DeployEnv` type and parser.
- How the server gets the current user. Note if the user has a stable id and an email.
- Existing flags. Search for `featureFlag`, `isEnabled`, `FEATURE_`, `VITE_FEATURE`,
  `NEXT_PUBLIC_FEATURE`, `launchdarkly`, `unleash`. Move dev-style environment flags
  into the registry. Keep an existing rollout platform as it is.
- The data layer for `refetch`: React Query, Apollo, urql, SWR or router loaders.
- Fixed elements at the bottom right, for example chat widgets or toasts.
- The production deploy trigger: every push to `main`, or tags and releases only.

Pick the row for the stack. The phases below refer to these columns.

| Stack | Initial payload | Save path | Refetch call |
| --- | --- | --- | --- |
| Vite SPA with REST backend | `GET /api/devtools` before the first render | `PUT /api/devtools/overrides` | `queryClient.invalidateQueries()` or equivalent |
| React with GraphQL | `devtools` query before the first render | `setFeatureFlagOverrides` mutation | `client.refetchQueries({ include: "active" })` |
| Next.js App Router | `getDevtools()` in `app/layout.tsx` | Route handler `app/api/devtools/overrides/route.ts` | `router.refresh()` |
| React Router framework mode | Root `loader` in `app/root.tsx` | Resource route action | `revalidator.revalidate()` |
| SPA without a backend | `loadLocalPayload(env)` | `createLocalSave(env)` with localStorage | Not available |

An app without a backend cannot check identity. Show the button in non-production
environments only, and never in production.

## Phase 1 — Decide

Ask the user about each open row in one message. Always ask the database question.

| Decision | Default | Alternative |
| --- | --- | --- |
| Button label | "Feature flags" | "Dev tools" when the panel will hold more developer tools later |
| Storage | Cookie set by the server, `HttpOnly` | localStorage when the app has no backend |
| Sync across devices | No. The cookie stays on one browser. | Database: a JSON column on the user record, or a new overrides table |
| Allowlist match | Email | User id when emails are missing or not unique |
| Allowlist delivery | File ships with the deploy. An edit on `main` deploys it. | Runtime fetch from GitHub with a 5-minute cache, when production deploys only from tags or releases |
| Button position | Bottom right | Move it up when it collides with a fixed element |

Ask the database question with these words: "Do you want flag overrides saved in the
database so they follow the user across devices? Without it, each browser keeps its own
overrides."

## Phase 2 — Registry and resolver

Read `references/core.md`. It holds the registry, the resolver and the cookie codec.

Create `config/feature-flags.ts`. In a monorepo, put it in a package that the frontend
and the backend both import. Give each flag these fields:

| Field | Meaning |
| --- | --- |
| key | camelCase name. The object key in `FEATURE_FLAGS`. |
| `description` | One sentence that says what the flag changes for the user. |
| `default` | A boolean, or a value per environment. A missing environment means `false`. |
| `effect` | `live`, `refetch` or `reload`. Use `refetch` when the server reads the flag. Use `reload` when the flag acts at startup. |

When the backend is not TypeScript, put the registry in `config/feature-flags.json`.
Read it from both sides and generate the TypeScript key type from it.

## Phase 3 — Production allowlist

Create `config/devtools-access.yaml`:

```yaml
# People who see the feature flags button in production.
# Local, dev and test show the button to everyone.
# Emails match without case. Ids match exactly.
emails:
  - jane.doe@example.com
ids: []
```

Add the file to `CODEOWNERS` so that the right team approves each change:

```
/config/devtools-access.yaml @org/team
```

Make sure the file ships with the server build. Check the Dockerfile `COPY` lines.
For Next.js standalone output, add the file to `outputFileTracingIncludes`.

A GitHub web edit commits to `main` only when branch protection allows it. Otherwise
GitHub opens a pull request. Report this to the user. Do not change branch protection.

## Phase 4 — Server

Read `references/backend.md`. Build these parts:

1. The allowlist loader and `canUseDevtools(env, user, access)`.
2. A per-request step after authentication. It checks access, decodes the cookie only
   when access passes, and attaches the devtools payload to the request.
3. `isFeatureEnabled(req, key)` for server code.
4. The read and save endpoints for the stack: REST, GraphQL, a Next.js route handler
   or a React Router action. The save endpoint returns 403 without access.
5. The database sync from Phase 6, when the user asked for it.

The payload holds flag descriptions only when access passes. Users without access get
the resolved values only.

## Phase 5 — Client

Read `references/react-client.md`. Build these parts:

1. `createFlagStore`, a small store per provider. Do not use module-level state,
   because server rendering shares modules across requests.
2. `FeatureFlagsProvider` with `initial`, `save` and `onRefetch` props.
3. `useFeatureFlag(key)`, `useDevtools()` and `useFeatureFlagActions()`.
4. `FeatureFlagsButton`, which renders nothing without access. Load the dialog with
   `React.lazy` so that users without access do not download it.
5. `FeatureFlagsDialog` on the native `<dialog>` element, with a `role="switch"` per
   flag, the default value, an overridden marker, the effect, a reset per flag and
   "Reset all to defaults". Show a filter field when the registry has more than 8 flags.
6. Cross-tab sync with `BroadcastChannel`. Other tabs apply `live` and `refetch`
   changes at once and get `reload` changes on their next load.

Mount the provider at the root and the button once, inside the provider.

## Phase 6 — Database sync (only when asked)

Read the "Database sync" section of `references/backend.md`. The cookie stays the
per-request source, so a normal request does not query the database. The database
loads into the cookie when the cookie is missing, and again on each devtools read. Each
save writes to the database first and then to the cookie.

## Phase 7 — Tests

Write table-driven tests with the project test runner. Cover these cases:

| Unit | Cases and expected result |
| --- | --- |
| `parseDeployEnv` | `test`, `dev`, `local`: kept. Unknown or missing: `prod`. Local dev flag: `local`. |
| `getFlagDefault` | Boolean default: that value. Per-environment default: the value for that environment. Missing environment: `false`. |
| `sanitizeOverrides` | Not an object: `{}`. Unknown key: dropped. Non-boolean value: dropped. `__proto__` and `toString`: dropped. |
| `decodeOverrides` | Missing or malformed: `{}`. Other user key: `{}`. Valid: sanitized overrides. |
| `parseDevtoolsAccess` | Email case and spaces: normalized. Numeric ids: strings. Missing lists: empty. Invalid YAML: loader returns no access. |
| `canUseDevtools` | Non-production without a user: `true`. Production without a user: `false`. Matching id or email: `true`. No match: `false`. |
| `buildDevtoolsPayload` | No access: overrides ignored and `flags` empty. Access: values follow overrides and `overridden` is correct. |
| Save endpoint | No access: 403 and no cookie. Access: `HttpOnly` cookie set and unknown keys removed. |
| Dialog | Switch flips `aria-checked`. `reload` reloads once. `refetch` calls `onRefetch`. Escape closes and focus returns to the button. |

## Phase 8 — Verify

Run the project test and typecheck commands. Then run the app and copy this checklist.
Fix each failing item and run the checks again before the report. Put an item that
cannot pass or cannot run under "Still needs human attention".

```
- [ ] Local and test show the button to a visitor who is not signed in.
- [ ] Production hides the button from a user who is not in the allowlist.
- [ ] Production ignores a hand-made override cookie for that user.
- [ ] Production shows the button to an allowlisted email in a different letter case.
- [ ] A `live` flag changes the UI without a reload.
- [ ] A `refetch` flag changes server data without a reload.
- [ ] A `reload` flag reloads the page once and keeps the new value.
- [ ] Overrides stay after the browser restarts.
- [ ] A second account in the same browser does not get the first account's overrides.
- [ ] A second tab follows a `live` change.
- [ ] An invalid allowlist file hides the button in production and logs one error.
- [ ] The dialog code is a separate chunk in the production build.
- [ ] Keyboard: Tab reaches the button, Enter opens, Escape closes, focus returns.
- [ ] The button does not cover other fixed elements on mobile or desktop.
```

## Report

```
## Feature flags: applied

Stack: <stack row> · Storage: <cookie | localStorage> · Sync: <none | JSON column | table>
Button: <label> at <position> · Allowlist: <email | id>, <deploy | runtime fetch>

### Changes made
- <file>: <what was added or wired, one line each>

### Flags declared
- <key>: <description> (default <value>, effect <effect>)

### Still needs human attention
- <checklist item, branch protection note or open question>
```
