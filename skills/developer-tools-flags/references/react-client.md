# React client

Client code for Phase 5. Adapt class names and styles to the project design system.
Keep the behavior.

## Contents

- Store and save adapters
- Provider and hooks
- Button
- Dialog
- Styles
- Mounting per stack

## Store and save adapters

```ts
// lib/feature-flags/client.ts
import type { FlagEffect, FlagOverrides, DeployEnv } from "../../config/feature-flags"
import { buildDevtoolsPayload, sanitizeOverrides, type DevtoolsPayload } from "./resolve"

export type SaveOverrides = (overrides: FlagOverrides) => Promise<DevtoolsPayload>

export function createFlagStore(initial: DevtoolsPayload, save: SaveOverrides) {
  let state = initial
  const listeners = new Set<() => void>()
  const emit = () => listeners.forEach((listener) => listener())
  return {
    getState: () => state,
    subscribe(listener: () => void) {
      listeners.add(listener)
      return () => { listeners.delete(listener) }
    },
    replace(next: DevtoolsPayload) {
      state = next
      emit()
    },
    async setOverrides(overrides: FlagOverrides) {
      const next = await save(overrides)
      state = next
      emit()
      return next
    },
  }
}

export type FlagStore = ReturnType<typeof createFlagStore>

export function overridesOf(state: DevtoolsPayload): FlagOverrides {
  const result: FlagOverrides = {}
  for (const flag of state.flags) if (flag.overridden) result[flag.key] = flag.enabled
  return result
}

export function changedEffects(prev: DevtoolsPayload, next: DevtoolsPayload): Set<FlagEffect> {
  const effects = new Set<FlagEffect>()
  for (const flag of next.flags) if (prev.values[flag.key] !== flag.enabled) effects.add(flag.effect)
  return effects
}

export const EMPTY_PAYLOAD: DevtoolsPayload = { env: "prod", access: false, values: {}, flags: [] }

// REST backend.
export const saveViaRest: SaveOverrides = async (overrides) => {
  const res = await fetch("/api/devtools/overrides", {
    method: "PUT",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ overrides }),
  })
  if (!res.ok) throw new Error(`Feature flags not saved: ${res.status}`)
  return res.json()
}

// No backend. Use in non-production environments only.
const LOCAL_KEY = "feature-flags:overrides"

export function loadLocalPayload(env: DeployEnv): DevtoolsPayload {
  const access = env !== "prod"
  let overrides: FlagOverrides = {}
  try {
    overrides = access ? sanitizeOverrides(JSON.parse(localStorage.getItem(LOCAL_KEY) ?? "{}")) : {}
  } catch {
    overrides = {}
  }
  return buildDevtoolsPayload(env, access, overrides)
}

export function createLocalSave(env: DeployEnv): SaveOverrides {
  return async (overrides) => {
    const clean = sanitizeOverrides(overrides)
    try {
      localStorage.setItem(LOCAL_KEY, JSON.stringify(clean))
    } catch {
      throw new Error("Feature flags not saved: storage is blocked")
    }
    return buildDevtoolsPayload(env, env !== "prod", clean)
  }
}
```

For GraphQL, write a `SaveOverrides` that calls `setFeatureFlagOverrides` with the
project client. Map the result back to `DevtoolsPayload`.

## Provider and hooks

```tsx
// lib/feature-flags/react.tsx
import { createContext, useContext, useEffect, useMemo, useRef, useState, useSyncExternalStore, type ReactNode } from "react"
import type { FeatureFlagKey, FlagOverrides } from "../../config/feature-flags"
import type { DevtoolsPayload } from "./resolve"
import { changedEffects, createFlagStore, overridesOf, type FlagStore, type SaveOverrides } from "./client"

type ContextValue = {
  store: FlagStore
  channel: BroadcastChannel | null
  refetch: () => unknown
}

const FlagContext = createContext<ContextValue | null>(null)

type ProviderProps = {
  initial: DevtoolsPayload
  save: SaveOverrides
  onRefetch?: () => unknown
  children: ReactNode
}

export function FeatureFlagsProvider({ initial, save, onRefetch, children }: ProviderProps) {
  const [store] = useState(() => createFlagStore(initial, save))
  const [channel, setChannel] = useState<BroadcastChannel | null>(null)
  const refetchRef = useRef(onRefetch)
  refetchRef.current = onRefetch

  useEffect(() => {
    if (typeof BroadcastChannel === "undefined") return
    const next = new BroadcastChannel("feature-flags")
    next.onmessage = (event: MessageEvent<DevtoolsPayload>) => {
      if (!event.data?.access) return
      const effects = changedEffects(store.getState(), event.data)
      store.replace(event.data)
      if (effects.has("refetch")) void refetchRef.current?.()
    }
    setChannel(next)
    return () => next.close()
  }, [store])

  const value = useMemo(() => ({ store, channel, refetch: () => refetchRef.current?.() }), [store, channel])
  return <FlagContext.Provider value={value}>{children}</FlagContext.Provider>
}

function useFlagContext(): ContextValue {
  const context = useContext(FlagContext)
  if (!context) throw new Error("Wrap the app in FeatureFlagsProvider.")
  return context
}

export function useFeatureFlag(key: FeatureFlagKey): boolean {
  const { store } = useFlagContext()
  const read = () => store.getState().values[key] ?? false
  return useSyncExternalStore(store.subscribe, read, read)
}

export function useDevtools(): DevtoolsPayload {
  const { store } = useFlagContext()
  return useSyncExternalStore(store.subscribe, store.getState, store.getState)
}

export function useFeatureFlagActions() {
  const { store, channel, refetch } = useFlagContext()

  const commit = async (next: FlagOverrides) => {
    const prev = store.getState()
    const payload = await store.setOverrides(next)
    channel?.postMessage(payload)
    const effects = changedEffects(prev, payload)
    if (effects.has("reload")) {
      window.location.reload()
      return
    }
    if (effects.has("refetch")) await refetch()
  }

  return {
    setFlag(key: FeatureFlagKey, enabled: boolean | null) {
      const next = overridesOf(store.getState())
      if (enabled === null) delete next[key]
      else next[key] = enabled
      return commit(next)
    },
    resetAll: () => commit({}),
  }
}
```

A toggle stays an override even when the new value equals the default. "Reset" removes
the override, so the flag follows its default again.

## Button

```tsx
// components/feature-flags/FeatureFlagsButton.tsx
import { Suspense, lazy, useRef, useState } from "react"
import { useDevtools } from "../../lib/feature-flags/react"

const FeatureFlagsDialog = lazy(() => import("./FeatureFlagsDialog"))

export function FeatureFlagsButton({ label = "Feature flags" }: { label?: string }) {
  const devtools = useDevtools()
  const [open, setOpen] = useState(false)
  const buttonRef = useRef<HTMLButtonElement>(null)
  if (!devtools.access) return null

  const count = devtools.flags.filter((flag) => flag.overridden).length
  const close = () => {
    setOpen(false)
    buttonRef.current?.focus()
  }

  return (
    <>
      <button
        ref={buttonRef}
        type="button"
        className="ff-button"
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={() => setOpen(true)}
      >
        <FlagIcon aria-hidden /> {/* Use the project icon set. */}
        <span>{label}</span>
        {count > 0 && <span className="ff-button__count" aria-label={`${count} overridden`}>{count}</span>}
      </button>
      {open && (
        <Suspense fallback={null}>
          <FeatureFlagsDialog title={label} onClose={close} />
        </Suspense>
      )}
    </>
  )
}
```

## Dialog

```tsx
// components/feature-flags/FeatureFlagsDialog.tsx
import { useEffect, useRef, useState } from "react"
import { useDevtools, useFeatureFlagActions } from "../../lib/feature-flags/react"

const EFFECT_NOTE = { live: "", refetch: " · Refetches data", reload: " · Reloads the app" } as const

// Pins the body: iPhone Safari still scrolls the page with only `overflow: hidden`.
function lockScroll() {
  const { body } = document
  const scrollY = window.scrollY
  const previous = body.style.cssText
  Object.assign(body.style, { position: "fixed", top: `-${scrollY}px`, left: "0", right: "0", width: "100%", overflow: "hidden" })
  return () => {
    body.style.cssText = previous
    window.scrollTo({ top: scrollY, behavior: "instant" })
  }
}

export default function FeatureFlagsDialog({ title, onClose }: { title: string; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  const pressedBackdrop = useRef(false)
  const devtools = useDevtools()
  const { setFlag, resetAll } = useFeatureFlagActions()
  const [query, setQuery] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const unlockScroll = lockScroll()
    ref.current?.showModal()
    return unlockScroll
  }, [])

  const run = async (action: () => Promise<void>) => {
    setBusy(true)
    setError(null)
    try {
      await action()
    } catch {
      setError("Could not save the change. Try again.")
    } finally {
      setBusy(false)
    }
  }

  const needle = query.trim().toLowerCase()
  const flags = devtools.flags.filter((flag) => !needle || `${flag.key} ${flag.description}`.toLowerCase().includes(needle))
  const anyOverridden = devtools.flags.some((flag) => flag.overridden)

  return (
    <dialog
      ref={ref}
      className="ff-dialog"
      aria-labelledby="ff-title"
      onClose={onClose}
      onPointerDown={(event) => { pressedBackdrop.current = event.target === ref.current }}
      onClick={(event) => { if (pressedBackdrop.current && event.target === ref.current) ref.current.close() }}
    >
      <header className="ff-dialog__header">
        <h2 id="ff-title">{title}</h2>
        <span className="ff-dialog__env">{devtools.env}</span>
        <button type="button" aria-label="Close" onClick={() => ref.current?.close()}>×</button>
      </header>

      {devtools.flags.length > 8 && (
        <input type="search" aria-label="Filter flags" placeholder="Filter flags" value={query} onChange={(e) => setQuery(e.target.value)} />
      )}
      {error && <p role="alert" className="ff-dialog__error">{error}</p>}
      {devtools.flags.length === 0 && <p>No flags yet. Add one in config/feature-flags.ts.</p>}

      <ul className="ff-list">
        {flags.map((flag) => (
          <li key={flag.key} className="ff-list__item">
            <div>
              <code id={`ff-${flag.key}`}>{flag.key}</code>
              {flag.overridden && <span className="ff-badge">Overridden</span>}
              <p id={`ff-${flag.key}-desc`}>{flag.description}</p>
              <small>Default: {flag.defaultValue ? "on" : "off"}{EFFECT_NOTE[flag.effect]}</small>
            </div>
            <button
              type="button"
              role="switch"
              className="ff-switch"
              aria-checked={flag.enabled}
              aria-labelledby={`ff-${flag.key}`}
              aria-describedby={`ff-${flag.key}-desc`}
              disabled={busy}
              onClick={() => run(() => setFlag(flag.key, !flag.enabled))}
            >
              {flag.enabled ? "On" : "Off"}
            </button>
            {flag.overridden && (
              <button type="button" className="ff-reset" disabled={busy} onClick={() => run(() => setFlag(flag.key, null))}>
                Reset
              </button>
            )}
          </li>
        ))}
      </ul>

      <footer className="ff-dialog__footer">
        <button type="button" disabled={busy || !anyOverridden} onClick={() => run(resetAll)}>
          Reset all to defaults
        </button>
      </footer>
    </dialog>
  )
}
```

The native `<dialog>` with `showModal()` gives the focus trap, Escape to close and the
backdrop. A click on the backdrop closes it too, but only if the press started there, so
selecting text and releasing outside does not. If the project already has a scroll lock,
use it instead of `lockScroll`.

## Styles

Replace literal values with project tokens. Keep the fixed position, the safe-area
offsets and the print rule.

```css
.ff-button {
  position: fixed;
  right: max(16px, env(safe-area-inset-right));
  bottom: max(16px, env(safe-area-inset-bottom));
  z-index: 2147483000;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  border: 1px solid var(--color-border, #59636c);
  border-radius: 999px;
  background: var(--color-surface, #fff);
  color: var(--color-text, #1f262c);
  box-shadow: 0 2px 8px rgb(0 0 0 / 0.16);
  cursor: pointer;
}
.ff-button:focus-visible { outline: 2px solid var(--color-accent, #1c7480); outline-offset: 2px; }
.ff-button__count { min-width: 20px; padding: 0 6px; border-radius: 999px; background: var(--color-accent, #1c7480); color: #fff; font-size: 12px; }
.ff-dialog { width: min(560px, calc(100vw - 32px)); max-height: min(80vh, 720px); padding: 0; overflow: hidden; }
.ff-dialog[open] { display: flex; flex-direction: column; } /* only [open], or it never hides */
.ff-dialog > * { flex: none; }
.ff-dialog__header, .ff-dialog__footer { display: flex; align-items: center; gap: 12px; padding: 12px 16px; }
.ff-dialog__header h2 { margin: 0; }
.ff-dialog__header button { margin-left: auto; min-width: 44px; min-height: 44px; }
.ff-dialog::backdrop { background: rgb(0 0 0 / 0.4); }
.ff-dialog > .ff-list { flex: 1 1 auto; min-height: 0; overflow-y: auto; overscroll-behavior: contain; list-style: none; margin: 0; padding: 0; } /* only the list scrolls */
.ff-list__item { display: grid; grid-template-columns: 1fr auto auto; gap: 12px; align-items: start; padding: 12px 16px; border-top: 1px solid var(--color-border, #e3e7eb); }
.ff-switch[aria-checked="true"] { background: var(--color-accent, #1c7480); color: #fff; }
@media print { .ff-button { display: none; } }
```

Check the switch and the button for 4.5:1 text contrast in light and dark themes.

## Mounting per stack

Vite SPA with REST:

```tsx
// src/main.tsx
const initial = await fetch("/api/devtools", { credentials: "same-origin" })
  .then((res) => (res.ok ? res.json() : EMPTY_PAYLOAD))
  .catch(() => EMPTY_PAYLOAD)

createRoot(document.getElementById("root")!).render(
  <FeatureFlagsProvider initial={initial} save={saveViaRest} onRefetch={() => queryClient.invalidateQueries()}>
    <App />
    <FeatureFlagsButton />
  </FeatureFlagsProvider>,
)
```

Next.js App Router: make a client component that wraps `FeatureFlagsProvider`. It
imports `saveViaRest` itself, because a server component cannot pass a function. It
passes `onRefetch={() => router.refresh()}`. Render it in `app/layout.tsx` with
`initial={await getDevtools()}`.

React Router framework mode: return the payload from the root `loader`. Read it with
`useLoaderData` in `Layout`. Pass `onRefetch={() => revalidator.revalidate()}`.

SPA without a backend: `initial={loadLocalPayload(env)}` and
`save={createLocalSave(env)}`. No `onRefetch`.
