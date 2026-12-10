# Backend

Server code for Phase 4 and Phase 6. The examples use Express. Other frameworks follow
the same steps: authenticate, check access, decode the cookie, attach the payload.

## Contents

- Allowlist loader
- Runtime fetch from GitHub (optional)
- Per-request step
- REST endpoints
- Next.js App Router
- GraphQL
- Database sync (optional)

## Allowlist loader

Install the `yaml` package when the project has no YAML parser.

```ts
// server/devtools-access.ts
import { readFileSync } from "node:fs"
import { parse } from "yaml"
import type { DeployEnv } from "../config/feature-flags"

export type DevtoolsAccess = { emails: Set<string>; ids: Set<string> }
export type DevtoolsUser = { id?: string | number | null; email?: string | null }

export const NO_ACCESS: DevtoolsAccess = { emails: new Set(), ids: new Set() }

const normalizeEmail = (value: string) => value.trim().toLowerCase()

export function parseDevtoolsAccess(text: string): DevtoolsAccess {
  const data = parse(text) ?? {}
  const emails: unknown[] = Array.isArray(data.emails) ? data.emails : []
  const ids: unknown[] = Array.isArray(data.ids) ? data.ids : []
  return {
    emails: new Set(emails.filter((v): v is string => typeof v === "string").map(normalizeEmail)),
    ids: new Set(ids.filter((v) => typeof v === "string" || typeof v === "number").map(String)),
  }
}

export function loadDevtoolsAccess(path = "config/devtools-access.yaml"): DevtoolsAccess {
  try {
    return parseDevtoolsAccess(readFileSync(path, "utf8"))
  } catch (error) {
    console.error("[devtools] Allowlist not loaded. Production access is off.", error)
    return NO_ACCESS
  }
}

export function canUseDevtools(env: DeployEnv, user: DevtoolsUser | null | undefined, access: DevtoolsAccess): boolean {
  if (env !== "prod") return true
  if (!user) return false
  if (user.id != null && access.ids.has(String(user.id))) return true
  return !!user.email && access.emails.has(normalizeEmail(user.email))
}
```

Load the file once at server start. Resolve the path from the project root, not from the
compiled file location.

## Runtime fetch from GitHub (optional)

Use this only when production does not deploy on each push to `main`. It needs a
fine-grained token with read access to the contents of one repository.

```ts
// server/devtools-access-remote.ts
import { NO_ACCESS, parseDevtoolsAccess, type DevtoolsAccess } from "./devtools-access"

const TTL_MS = 5 * 60_000
const ACCESS_URL = `https://api.github.com/repos/${process.env.DEVTOOLS_ACCESS_REPO}/contents/config/devtools-access.yaml?ref=main`
let cache: { access: DevtoolsAccess; at: number } = { access: NO_ACCESS, at: 0 }

export async function getDevtoolsAccess(): Promise<DevtoolsAccess> {
  if (Date.now() - cache.at < TTL_MS) return cache.access
  try {
    const res = await fetch(ACCESS_URL, {
      headers: {
        Authorization: `Bearer ${process.env.DEVTOOLS_ACCESS_GITHUB_TOKEN}`,
        Accept: "application/vnd.github.raw+json",
      },
    })
    if (!res.ok) throw new Error(`GitHub responded ${res.status}`)
    cache = { access: parseDevtoolsAccess(await res.text()), at: Date.now() }
  } catch (error) {
    console.error("[devtools] Allowlist refresh failed. Keeping the last good list.", error)
    cache = { ...cache, at: Date.now() }
  }
  return cache.access
}
```

A failed first fetch gives no access. A failed later fetch keeps the last good list.

## Per-request step

Register it after the authentication middleware and after `cookie-parser`.

```ts
// server/feature-flags.ts
import type { RequestHandler, Request } from "express"
import type { DeployEnv, FeatureFlagKey } from "../config/feature-flags"
import { buildDevtoolsPayload, type DevtoolsPayload } from "../lib/feature-flags/resolve"
import { OVERRIDES_COOKIE, decodeOverrides, getUserKey } from "../lib/feature-flags/codec"
import { canUseDevtools, type DevtoolsAccess } from "./devtools-access"

declare global {
  namespace Express {
    interface Request { devtools: DevtoolsPayload }
  }
}

export function featureFlags(env: DeployEnv, access: DevtoolsAccess): RequestHandler {
  return (req, _res, next) => {
    const user = req.user // Replace with the project auth lookup.
    const allowed = canUseDevtools(env, user, access)
    const overrides = allowed ? decodeOverrides(req.cookies?.[OVERRIDES_COOKIE], getUserKey(user)) : {}
    req.devtools = buildDevtoolsPayload(env, allowed, overrides)
    next()
  }
}

export function isFeatureEnabled(req: Request, key: FeatureFlagKey): boolean {
  return req.devtools.values[key] ?? false
}
```

With the runtime fetch, make the handler async and call `await getDevtoolsAccess()`.

## REST endpoints

```ts
// server/devtools-routes.ts
import express, { Router } from "express"
import type { DeployEnv } from "../config/feature-flags"
import { buildDevtoolsPayload, sanitizeOverrides } from "../lib/feature-flags/resolve"
import { OVERRIDES_COOKIE, OVERRIDES_MAX_AGE_SECONDS, getUserKey, serializeOverrides } from "../lib/feature-flags/codec"

export function devtoolsRoutes(env: DeployEnv): Router {
  const router = Router()

  router.get("/api/devtools", (req, res) => {
    res.set("Cache-Control", "no-store").json(req.devtools)
  })

  // Body: { overrides: { [key]: boolean } }. The body replaces all overrides.
  router.put("/api/devtools/overrides", express.json(), (req, res) => {
    if (!req.devtools.access) return res.status(403).end()
    const overrides = sanitizeOverrides(req.body?.overrides)
    res.cookie(OVERRIDES_COOKIE, serializeOverrides(getUserKey(req.user), overrides), {
      httpOnly: true,
      sameSite: "lax",
      secure: env !== "local",
      path: "/",
      maxAge: OVERRIDES_MAX_AGE_SECONDS * 1000,
    })
    res.set("Cache-Control", "no-store").json(buildDevtoolsPayload(env, true, overrides))
  })

  return router
}
```

Keep the project CSRF protection on the `PUT` route. A full replace keeps the route
simple: "Reset all" sends `{}`.

## Next.js App Router

```ts
// lib/feature-flags/server.ts
import "server-only"
import { cookies } from "next/headers"
import { cache } from "react"
import type { FeatureFlagKey } from "../../config/feature-flags"
import { buildDevtoolsPayload } from "./resolve"
import { OVERRIDES_COOKIE, decodeOverrides, getUserKey } from "./codec"
import { canUseDevtools, loadDevtoolsAccess } from "../../server/devtools-access"
import { ENV } from "../config" // The project parser for DEPLOY_ENV.

const ACCESS = loadDevtoolsAccess()

export const getDevtools = cache(async () => {
  const user = await getCurrentUser() // Replace with the project auth lookup.
  const allowed = canUseDevtools(ENV, user, ACCESS)
  const raw = (await cookies()).get(OVERRIDES_COOKIE)?.value
  const overrides = allowed ? decodeOverrides(raw, getUserKey(user)) : {}
  return buildDevtoolsPayload(ENV, allowed, overrides)
})

export async function isFeatureEnabled(key: FeatureFlagKey): Promise<boolean> {
  return (await getDevtools()).values[key] ?? false
}
```

Call `getDevtools()` in `app/layout.tsx` and pass the result to the client provider.
Put the save logic of the REST `PUT` route in `app/api/devtools/overrides/route.ts`.
Set the cookie with `(await cookies()).set(...)`.

## GraphQL

Keep keys as `String` and validate them against the registry. A generated enum adds a
second source of truth.

```graphql
enum FeatureFlagEffect { LIVE REFETCH RELOAD }

type FeatureFlag {
  key: String!
  description: String!
  enabled: Boolean!
  defaultValue: Boolean!
  overridden: Boolean!
  effect: FeatureFlagEffect!
}

type FeatureFlagValue {
  key: String!
  enabled: Boolean!
}

type Devtools {
  env: String!
  access: Boolean!
  values: [FeatureFlagValue!]!
  "Empty when access is false."
  flags: [FeatureFlag!]!
}

input FeatureFlagOverrideInput {
  key: String!
  enabled: Boolean!
}

extend type Query {
  devtools: Devtools!
}

extend type Mutation {
  "Replaces all overrides of the current user. Send an empty list to reset."
  setFeatureFlagOverrides(overrides: [FeatureFlagOverrideInput!]!): Devtools!
}
```

```ts
// server/graphql/devtools.ts
// Import the resolver, codec and cookie options as in the REST routes.
import { GraphQLError } from "graphql"

const toGraphQL = (p: DevtoolsPayload) => ({
  ...p,
  values: Object.entries(p.values).map(([key, enabled]) => ({ key, enabled })),
  flags: p.flags.map((f) => ({ ...f, effect: f.effect.toUpperCase() })),
})

export const devtoolsResolvers = {
  Query: {
    devtools: (_: unknown, __: unknown, ctx: Context) => toGraphQL(ctx.req.devtools),
  },
  Mutation: {
    setFeatureFlagOverrides: (_: unknown, args: { overrides: { key: string; enabled: boolean }[] }, ctx: Context) => {
      if (!ctx.req.devtools.access) throw new GraphQLError("Forbidden", { extensions: { code: "FORBIDDEN" } })
      const overrides = sanitizeOverrides(Object.fromEntries(args.overrides.map((o) => [o.key, o.enabled])))
      ctx.res.cookie(OVERRIDES_COOKIE, serializeOverrides(getUserKey(ctx.req.user), overrides), COOKIE_OPTIONS)
      return toGraphQL(buildDevtoolsPayload(ENV, true, overrides))
    },
  },
}
```

On the client, map the GraphQL shape back to `DevtoolsPayload` in the save adapter:
lowercase `effect`, and turn `values` into an object.

## Database sync (optional)

Use a JSON column when the app has a user table:

```sql
ALTER TABLE users ADD COLUMN feature_flag_overrides jsonb NOT NULL DEFAULT '{}';
```

Use a table when the user record cannot change:

```sql
CREATE TABLE user_feature_flag_overrides (
  user_id    <users.id type> NOT NULL REFERENCES users (id) ON DELETE CASCADE,
  flag_key   text NOT NULL,
  enabled    boolean NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, flag_key)
);
```

Write the migration with the project migration tool. Then change three places:

1. Per-request step. When the user has access and is signed in and the cookie is
   missing, load the overrides from the database once and set the cookie.
2. Read endpoint. Load the overrides from the database, sanitize them and set the
   cookie. This brings changes made on another device.
3. Save endpoint. Write the sanitized overrides to the database, then set the cookie.
   Delete rows for keys that are not in the new overrides.

Users who are not signed in keep cookie-only overrides. Sanitize database data on each
read, because removed flags can leave old keys.
