# Core: registry, resolver and codec

Shared code for Phase 2. The frontend and the backend import the same files. Adapt
paths to the project layout. Keep the names, because the other references use them.

## Contents

- Registry
- Resolver and payload
- Cookie codec

## Registry

```ts
// config/feature-flags.ts
export type DeployEnv = "prod" | "test" | "dev" | "local" // Reuse lib/environment.ts when it exists.
export type FlagEffect = "live" | "refetch" | "reload"

export type FlagDefinition = {
  description: string
  default: boolean | Partial<Record<DeployEnv, boolean>>
  effect: FlagEffect
}

export const FEATURE_FLAGS = {
  exampleNewDashboard: {
    description: "Show the redesigned dashboard on the home page.",
    default: { local: true, dev: true },
    effect: "live",
  },
  exampleFastSearch: {
    description: "Use the new search index for the search API.",
    default: false,
    effect: "refetch",
  },
} satisfies Record<string, FlagDefinition>

export type FeatureFlagKey = keyof typeof FEATURE_FLAGS
export type FlagOverrides = Partial<Record<FeatureFlagKey, boolean>>
export type FlagValues = Record<FeatureFlagKey, boolean>

export const FEATURE_FLAG_KEYS = Object.keys(FEATURE_FLAGS) as FeatureFlagKey[]
```

Replace the two example flags with real flags, or remove them when the app has none yet.
`satisfies` keeps the literal key names and still checks each entry.

## Resolver and payload

```ts
// lib/feature-flags/resolve.ts
import {
  FEATURE_FLAGS, FEATURE_FLAG_KEYS,
  type DeployEnv, type FeatureFlagKey, type FlagDefinition, type FlagEffect,
  type FlagOverrides, type FlagValues,
} from "../../config/feature-flags"

export function parseDeployEnv(raw: string | undefined, isLocalDev: boolean): DeployEnv {
  if (isLocalDev) return "local"
  return raw === "test" || raw === "dev" || raw === "local" ? raw : "prod"
}

export function getFlagDefault(key: FeatureFlagKey, env: DeployEnv): boolean {
  const value: FlagDefinition["default"] = FEATURE_FLAGS[key].default
  return typeof value === "boolean" ? value : value[env] ?? false
}

export function sanitizeOverrides(input: unknown): FlagOverrides {
  const result: FlagOverrides = {}
  if (!input || typeof input !== "object") return result
  for (const [key, value] of Object.entries(input)) {
    if (Object.hasOwn(FEATURE_FLAGS, key) && typeof value === "boolean") {
      result[key as FeatureFlagKey] = value
    }
  }
  return result
}

export function resolveFlags(env: DeployEnv, overrides: FlagOverrides): FlagValues {
  const values = {} as FlagValues
  for (const key of FEATURE_FLAG_KEYS) values[key] = overrides[key] ?? getFlagDefault(key, env)
  return values
}

export type FlagState = {
  key: FeatureFlagKey
  description: string
  defaultValue: boolean
  enabled: boolean
  overridden: boolean
  effect: FlagEffect
}

export type DevtoolsPayload = {
  env: DeployEnv
  access: boolean
  values: Partial<FlagValues>
  flags: FlagState[] // Empty when access is false.
}

export function buildDevtoolsPayload(env: DeployEnv, access: boolean, overrides: FlagOverrides): DevtoolsPayload {
  const active = access ? overrides : {}
  const values = resolveFlags(env, active)
  const flags = access
    ? FEATURE_FLAG_KEYS.map((key) => ({
        key,
        description: FEATURE_FLAGS[key].description,
        defaultValue: getFlagDefault(key, env),
        enabled: values[key],
        overridden: active[key] !== undefined,
        effect: FEATURE_FLAGS[key].effect,
      }))
    : []
  return { env, access, values, flags }
}
```

`values` is `Partial` on the client side because a failed initial request gives an empty
map. `useFeatureFlag` then returns `false`, which is the safe value.

The client bundle can show flag keys. Keep secrets and customer names out of keys and
descriptions.

## Cookie codec

```ts
// lib/feature-flags/codec.ts
import type { FlagOverrides } from "../../config/feature-flags"
import { sanitizeOverrides } from "./resolve"

export const OVERRIDES_COOKIE = "ff_overrides"
export const OVERRIDES_MAX_AGE_SECONDS = 60 * 60 * 24 * 180

export function getUserKey(user?: { id?: string | number | null } | null): string {
  return user?.id != null ? String(user.id) : "anonymous"
}

// Returns plain JSON. The cookie library encodes it.
export function serializeOverrides(userKey: string, overrides: FlagOverrides): string {
  return JSON.stringify({ u: userKey, o: overrides })
}

// Pass the decoded cookie value. Express req.cookies and Next.js cookies() decode it.
export function decodeOverrides(raw: string | undefined, userKey: string): FlagOverrides {
  if (!raw) return {}
  try {
    const parsed: unknown = JSON.parse(raw)
    if (!parsed || typeof parsed !== "object") return {}
    const { u, o } = parsed as { u?: unknown; o?: unknown }
    return u === userKey ? sanitizeOverrides(o) : {}
  } catch {
    return {}
  }
}
```

The user key is not a security control. The access check is the control. The key only
stops overrides from one account from reaching another account in the same browser.

The cookie holds only overrides. Fifty flags stay far below the 4 KB cookie limit.
