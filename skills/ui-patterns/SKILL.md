---
name: ui-patterns
description: >
  Apply default UI behavior while building web screens: dialogs that lock the page and keep
  close and actions in view, full-bleed scroll on phones, info buttons instead of
  explanatory text, consistent action rows and loading states. Use whenever the user creates
  or changes a modal, dialog, sheet, drawer, form, sticky header or footer, horizontal
  scroll row, tooltip, info button, loading state or mobile layout, or says the page scrolls
  behind a modal, the close or action buttons scroll away, the page is wider than the phone,
  iOS zooms on focus, "too much text", "mucho texto", "que no haya scroll en el body" or
  "full bleed". Not for visual style, tokens or theming, nor for a pre-launch audit.
---

# UI Patterns

The behavior every screen gets by default, so it never has to be asked for again. Apply
these rules **while building** the UI. They say how things behave, not how they look:
colors, radii and type come from the project.

Start at Phase 1. The sections before it are the rules that Phase 2 applies.

## Hard rules (never violate)

1. **The page never moves behind a dialog.**
2. **Close and the primary action are always reachable.** Only the content between them
   scrolls.
3. **Nothing widens the page.** No horizontal scroll at 375px, open or closed.
4. **Scroll areas reach the edge.** The padding goes inside the scroller, not around it.
5. **Text on screen is text needed to act now.** Helpful background goes behind an info
   button. Warnings, errors, costs and irreversible consequences stay visible.
6. **One loading indicator per action**, on the control that was pressed.

## Dialogs and sheets

- Use the native `<dialog>` with `showModal()`: it brings the focus trap, Escape, the
  backdrop and the top layer, so no bottom nav can cover it. A custom overlay needs all of
  that by hand, plus a portal to `body` and a z-index token above the nav.
- Three parts: a bar with the title and close button, a body that scrolls, a footer with
  the actions. No actions means no footer.
- **Phones:** full screen for long content, a bottom sheet for a short form or choice.
  **Desktop:** a centered box with a max height.
- When the content has its own heading, show it in the bar once it scrolls away.
- Close on a backdrop click only if the press also started on the backdrop. Selecting text
  or picking a combobox option must not close it. If there are unsaved changes, ask first.
- Initial focus goes to the dialog's heading or container, not to a text field: on a phone
  that opens the keyboard over the content.
- Ask for confirmation with a themed dialog, never `window.confirm`.

```html
<dialog class="sheet" aria-labelledby="sheet-title">
  <header class="sheet-bar">
    <h2 id="sheet-title" tabindex="-1" autofocus>Edit item</h2>
    <button type="button" aria-label="Close">×</button>
  </header>
  <div class="sheet-body">…</div>
  <footer class="sheet-actions">
    <button type="button">Cancel</button>
    <button type="submit" form="item-form">Save</button>
  </footer>
</dialog>
```

```css
.sheet { width: min(560px, calc(100% - 32px)); max-height: min(85dvh, 720px); padding: 0; border: 0; overflow: hidden; }
.sheet[open] { display: flex; flex-direction: column; } /* only [open], or it never hides */
.sheet-bar, .sheet-actions { flex: none; display: flex; align-items: center; gap: 12px; padding: 12px 16px; }
.sheet-bar { justify-content: space-between; }
.sheet-bar h2 { margin: 0; }
.sheet-bar button { min-width: 44px; min-height: 44px; }
.sheet-actions { justify-content: flex-end; }
.sheet-body { flex: 1 1 auto; min-height: 0; overflow-y: auto; overscroll-behavior: contain; padding: 16px; }

@media (max-width: 767px) {
  .sheet { width: 100%; max-width: none; height: 100dvh; max-height: none; margin: 0; }
  .sheet-bar { padding-top: max(12px, env(safe-area-inset-top)); }
  .sheet-actions { padding-bottom: max(12px, env(safe-area-inset-bottom)); }
}
```

`min-height: 0` is what lets the body scroll. Every flex wrapper between the dialog and the
body (often a `<form>`) must also be a column flex container with `min-height: 0`. The
safe-area values need `viewport-fit=cover` in the viewport meta tag.

### Scroll lock

`overflow: hidden` on `body` is not enough: iPhone Safari can still scroll the page by
touch. Pin the body, and count locks so nested dialogs work.

```ts
let locks = 0;
let savedY = 0;

/** Call on open. Call the returned function on close and on unmount. */
export function lockScroll(): () => void {
  const { body, documentElement: html } = document;
  if (locks === 0) {
    savedY = window.scrollY;
    html.style.overflow = "hidden";
    Object.assign(body.style, { position: "fixed", top: `-${savedY}px`, left: "0", right: "0", width: "100%" });
  }
  locks += 1;
  let released = false;
  return () => {
    if (released) return;
    released = true;
    locks -= 1;
    if (locks > 0) return;
    html.style.overflow = "";
    Object.assign(body.style, { position: "", top: "", left: "", right: "", width: "" });
    window.scrollTo({ top: savedY, behavior: "instant" });
  };
}
```

Release on the dialog's `close` event, which also covers Escape. If the page shifts sideways
on desktop when the scrollbar goes away, set `scrollbar-gutter: stable` on `html`.

## Full-bleed scroll on phones

Pull the scroller out to the screen edge and put the padding back inside, so content is cut
by the edge of the screen and not by an invisible margin:

```css
.bleed-row {
  display: flex; gap: 12px; overflow-x: auto; overscroll-behavior-x: contain;
  margin-inline: calc(-1 * var(--gutter)); padding-inline: var(--gutter);
  scroll-padding-inline: var(--gutter);
}
.bleed-row > * { flex: none; }
```

- `--gutter` is the page's own side padding. A different value misaligns the row.
- The last item must scroll fully into view. If snapping prevents that, remove it.
- With a mouse, a horizontal row needs arrows or drag. Touch keeps the plain swipe.
- Inside a dialog, the scrollbar sits at the dialog's edge, not beside the cards.
- Few short options (tabs, filters): wrap to a second line instead of scrolling.

## Sticky bars and page actions

- On long phone screens, the primary action stays pinned at the bottom.
- Reserve room for every fixed bar: bottom padding on the page, and `scroll-padding-top` on
  `html` so anchors and focused fields do not land under the header.
- Only one thing floats per corner. Move dev tools and chat widgets away from the actions.
- A sticky card stops at the end of its own section. Limit it with a wrapper.
- An ancestor with `overflow: hidden` or `auto` breaks `position: sticky`. Check it first.

## Less text: info buttons

For each sentence on the screen, ask what happens if nobody reads it:

| If nobody reads it | Where it goes |
|---|---|
| They make a mistake, lose data or pay more | Visible, next to the control |
| They can still act, but may wonder why | Info button beside the label or title |
| Nothing | Delete it |

- The info button is a real `<button>` with its own name ("About exchange rates"). It opens
  on tap, hover and keyboard focus, and closes on Escape and on a tap outside.
- Keep the tip to one or two sentences. No links or controls inside: use a popover or a
  dialog for that.
- Closed, the tip is `display: none`. A bubble that is only transparent still takes space
  and widens the page on phones.
- Open, keep it inside `document.documentElement.clientWidth`, not `innerWidth`, which
  grows with the overflow.
- One per field or section. If most fields need one, rewrite the labels.

## Action rows

- Right-aligned, dismissive first and primary last: `Cancel | Save`, `Remove | Done`.
- `×` closes. It does not delete a form item: use a "Remove" button with an icon, the word
  and the danger color, in that item's footer.
- Undo-type actions ("Don't suggest", "Remove from list") are quiet links, not boxed buttons.
- On phones, a lone page action can take the full width.

## Loading

- Show the spinner on the pressed control and block a second press. Other controls are only
  disabled.
- Keep previous results on screen, dimmed, while new ones load. Use a skeleton only when
  there is nothing to show yet.
- Empty and failed are different states. An error never reads as "no data".

## Phones

- Inputs use at least 16px text on touch screens, or iOS zooms in and may stay zoomed.
- Touch targets are at least 44×44px. A small glyph can sit in a larger hit area.
- Use `dvh` for full-height layouts, with a `vh` line before it if old browsers matter.
- Long words in a nav or a button: give them a shorter visible label and keep the full one
  as the accessible name. Test the longest language, not only English.
- `min-width: max-content` and `white-space: nowrap` on buttons are the usual reason a row
  is wider than the screen.
- Use `text-wrap: balance` on headings.

## Phase 1 — Reuse first

Search the project for its modal, sheet, tooltip, scroll lock and action row
(`dialog`, `Modal`, `InfoTip`, `lockScroll`, `overscroll-behavior`), and read the UI rules
in `AGENTS.md` or `CLAUDE.md`. Project rules win over this file.

If a shared component breaks a rule, fix the component, not the one screen. If that change
reaches screens outside the request, say so before making it. If the component comes from
a library, wrap it and report what the library needs.

## Phase 2 — Build

Apply every section above that matches the elements in the request. Take colors, spacing,
radii and breakpoints from the project; the literal values in the snippets are placeholders.
Do not restyle or fix screens outside the request: list them in the report.

## Phase 3 — Verify

Use real, long content. At 375×667 and on desktop:

```
- [ ] `document.documentElement.scrollWidth` is not larger than `clientWidth`, with tips and
      menus closed and then open.
- [ ] With the page scrolled down, open the dialog: the page does not move. Close it: same
      scroll position.
- [ ] Scroll the dialog to the end: title, close button and actions stay visible, and the
      last line of content is not covered.
- [ ] Escape closes it and focus returns to the button that opened it.
- [ ] Every info button works by tap and by keyboard.
- [ ] The last item of each horizontal row is fully reachable.
```

Fix any failing check and run the whole list again before the report. If a check cannot
pass, list it under "Still needs human attention".

Desktop emulation does not reproduce the iOS keyboard, focus zoom or touch scrolling behind
a dialog. If no iPhone was used, list those three there too.

## Report

```
### Changes made
- <component or screen>: <behavior added or fixed>

### Still needs human attention
- <failed check, untested iPhone behavior, or another screen with the same problem>
```

## Notes & edge cases

- **Accessibility and launch**: use `a11y-page-audit` for the full accessibility pass and
  `prod-page-audit` before launch. This skill does not replace them.
- **Where the component goes**: `feature-based-architecture` decides it.
- **Theming**: `light-dark-mode` and `quantum-design-tokens` own colors and tokens.
