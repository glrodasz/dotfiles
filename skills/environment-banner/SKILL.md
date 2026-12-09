---
name: environment-banner
description: >
  Add a full-width banner at the top of every non-production page that shows the
  environment, the deployed commit, and a link to the environment one level up. Use when
  the user wants an environment banner, an env indicator, or a commit hash banner on a
  web app, wants to label non-production environments, show the deployed commit or git
  sha, or link between test and live URLs.
---

# Environment Banner

Add a full-width banner at the top of every page in all environments except production.
It shows the environment, the deployed commit, and a link to the environment one level
up.

## Requirements

- Production renders nothing. No banner, no commit, no link.
- Test shows "<App> Test Environment" and links "Access live version" to the production
  URL.
- Dev and local show "<App> Dev Environment" and link "Access test version" to the test
  URL.
- Omit the link when its target URL is not set.
- Show the 7-character short hash. Link it to `<REPO_URL>/commit/<sha>` when `REPO_URL`
  is set.
- Treat `""`, `dev` and `unknown` as placeholder hashes. Show `dev` in local dev. Show
  nothing elsewhere.

## Phase 0 — Understand the target

Find the existing config module, Dockerfile and CI workflow. Reuse them. Do not add
parallel config. Pick the row for the stack, then follow it in the phases below.

| Stack | Where config is read | How the sha reaches the build | Root layout |
| --- | --- | --- | --- |
| Next.js App Router | `process.env` in a server component or server config module | Docker build arg into `ENV` | `app/layout.tsx` |
| React Router (framework mode) | Root `loader` in `app/root.tsx` | Docker build arg into `ENV` | `Layout` in `app/root.tsx` |
| Vite SPA with a backend | Backend endpoint that returns the config. Use Vite `define` only without a backend | Build arg exported before `vite build` | `src/App.tsx` or the root route |

## Phase 1 — Pure helpers

Create `lib/environment.ts`:

```ts
export type DeployEnv = "prod" | "test" | "dev" | "local"
export type BannerLink = { label: string; href: string }
export type CommitDisplay = { text: string; href?: string }

const APP_NAME = "App" // Replace with the product name.
const PLACEHOLDER_SHAS = new Set(["", "dev", "unknown"])

export function getEnvironmentBanner(env: DeployEnv): { label: string } | undefined {
  if (env === "prod") return undefined
  return { label: `${APP_NAME} ${env === "test" ? "Test" : "Dev"} Environment` }
}

export function getEnvironmentAccessLink(env: DeployEnv, prodUrl?: string, testUrl?: string): BannerLink | undefined {
  if (env === "prod") return undefined
  if (env === "test") return prodUrl ? { label: "Access live version", href: prodUrl } : undefined
  return testUrl ? { label: "Access test version", href: testUrl } : undefined
}

export function getCommitDisplay(
  env: DeployEnv, sha: string | undefined, isLocalDev: boolean, repoUrl?: string,
): CommitDisplay | undefined {
  if (env === "prod") return undefined
  const value = (sha ?? "").trim()
  if (PLACEHOLDER_SHAS.has(value)) return isLocalDev ? { text: "dev" } : undefined
  const base = repoUrl?.replace(/\/+$/, "")
  return { text: value.slice(0, 7), href: base ? `${base}/commit/${value}` : undefined }
}
```

Parse `DEPLOY_ENV` into `DeployEnv` at the config boundary. Map `LOCAL_DEV=true` to
`local`. Map an unknown value to `prod`. This prevents a banner in production when the
variable is missing.

## Phase 2 — Presentational component

Create `components/EnvironmentBanner.tsx`:

```tsx
const ENV_COLORS = { test: "#C2410C", dev: "#1D4ED8", local: "#15803D" } as const
type Props = { env: keyof typeof ENV_COLORS; label: string; commit?: CommitDisplay; link?: BannerLink }
export function EnvironmentBanner({ env, label, commit, link }: Props) {
  return (
    <div role="status" data-env={env} className="env-banner" style={{ background: ENV_COLORS[env], color: "#fff" }}>
      <InfoIcon aria-hidden /> {/* Use the project icon set. */}
      <span>{label}</span>
      {commit && (commit.href
        ? <a href={commit.href} target="_blank" rel="noreferrer"><code>{commit.text}</code></a>
        : <code>{commit.text}</code>)}
      {link && <a href={link.href} target="_self" className="env-banner__link">{link.label}</a>}
    </div>
  )
}
```

Give each environment its own bold color: orange for test, blue for dev, green for
local. Replace a color with a project token only when white text keeps 4.5:1 contrast.
Push the access link to the right edge.

## Phase 3 — Wiring

Read these values on the server. Do not expose them as public client build variables.

| Variable | Purpose |
| --- | --- |
| `DEPLOY_ENV` | `prod`, `test`, `dev` or `local` |
| `GIT_COMMIT_SHA` | Full commit hash, injected at build time |
| `PROD_APP_URL`, `TEST_APP_URL` | Targets for the access link |
| `REPO_URL` | Base URL for commit links |
| `LOCAL_DEV` | `true` on a developer machine |

Call the three helpers in the root layout. Render `EnvironmentBanner` above all other
content when `getEnvironmentBanner` returns a value.

Inject the hash through CI. Pass it as a Docker build arg and promote it to an env var:

```dockerfile
ARG GIT_COMMIT_SHA=unknown
ENV GIT_COMMIT_SHA=$GIT_COMMIT_SHA
```

## Phase 4 — Tests

Write one table-driven test per helper with the project test runner. Cover these cases:

| Helper | Cases and expected result |
| --- | --- |
| `getEnvironmentBanner` | prod: `undefined`. test: Test label. dev and local: Dev label. |
| `getEnvironmentAccessLink` | prod: `undefined`. test: live link to prod URL. dev and local: test link to test URL. Missing URL: `undefined`. |
| `getCommitDisplay` | prod: `undefined`. Placeholder sha with local dev: `dev`. Placeholder sha elsewhere: `undefined`. Real sha: 7 chars with link. No repo URL: no `href`. Trailing slashes: stripped. |

## Phase 5 — Verify

Run the project's test and typecheck commands. Then render the app once per `DEPLOY_ENV`
value (`prod`, `test`, `dev`, `local`). Copy this checklist and tick each item. Fix any
failing item and rerun the checks before the report. List an item that can't pass under
"Still needs human attention".

```
- [ ] Production renders no banner element.
- [ ] The short hash matches the commit deployed in each environment.
- [ ] Test links to production. Dev and local link to test. Both open in the same tab.
- [ ] Test, dev and local each show their own color with readable white text.
```

## Report

```
## Environment banner — applied

### Changes made
- <file>: <what was added or wired, one line each>

### Still needs human attention
- <checklist item or open question>
```
