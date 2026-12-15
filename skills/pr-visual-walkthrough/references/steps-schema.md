# Walkthrough data format

`scripts/build_walkthrough.py` reads one JSON document and injects it into `assets/walkthrough.html`.
`scripts/draft_steps.py` writes a draft in this format. A curated example is in `assets/example/walkthrough.json`.

Keys that start with `_` are private. The build removes them (the draft uses `_trace` to point back to the trace).

## Document

| Key | Type | Required | Meaning |
|---|---|---|---|
| `title` | string | yes | Page title. Use the PR number and its subject. |
| `subtitle` | string | no | One short line next to the title. |
| `lang` | `"en"` or `"es"` | no | Language of the page labels. Default `"en"`. Write titles and notes in the same language. |
| `labels` | object | no | Override any page label (see `I18N` in the template). Use it for a language that the template does not include. |
| `change` | object | no | `{ "before": "...", "after": "..." }`. One sentence each about observable behavior. |
| `stateLabel` | string | no | Name shown next to the state panel title, for example `session.state` or `fake_db`. |
| `codeLang` | string | no | highlight.js language for files without `lang`. Default `"python"`. |
| `defaultMode` | string | no | `id` of the mode to open first. Default: the last mode. |
| `modes` | array | yes | One or more modes. Put `before` first and `after` last. |

## Mode

| Key | Type | Required | Meaning |
|---|---|---|---|
| `id` | string | yes | Unique id, for example `before` or `after`. |
| `label` | string | yes | Text on the mode switch, for example `After (PR)`. |
| `files` | array | yes | `[{ "name": "after.py", "lang": "python", "code": "..." }]`. More than one file shows tabs. |
| `steps` | array | yes | The steps, in order. |
| `stateLabel` | string | no | Overrides the document `stateLabel` for this mode. |
| `console` | array of strings | no | Every console line of the run, in order. Hidden when empty. |
| `events` | array | no | `[{ "who": "user", "what": "..." }]`. Every event of the run, in order. Hidden when empty. |
| `chat` | array | no | Simulated user interface items. Hidden when empty. See "Chat item". |

## Step

| Key | Type | Required | Meaning |
|---|---|---|---|
| `group` | string | yes | Timeline group, for example `Turn 1` or `Request 2`. |
| `title` | string | yes | What happens, in 8 words or fewer. |
| `note` | string | yes | One to three sentences: what to notice and why it matters. Inline `<code>` is allowed. No other HTML. |
| `file` | string | no | File name for this step. Default: the first file. |
| `lines` | array of int | yes | 1-based lines to highlight. |
| `from` | string | no | The actor that acts. |
| `to` | string | no | The actor that receives the call or the value. Needs `from`. |
| `label` | string | no | The call, expression or value on the arrow. |
| `frame` | string | no | The function whose locals are shown, for example `lookup()`. |
| `newFrame` | bool | no | `true` on the first step of a new call. Every local then shows as new. |
| `locals` | object | no | Variable name to value text. Copy values from the trace. |
| `state` | object or null | no | State key to value text. `null` means the state does not exist yet. |
| `ev` | int | no | How many items of `events` exist at this step. Never goes down. |
| `out` | int | no | How many lines of `console` exist at this step. Never goes down. |
| `key` | bool | no | Marks one of the steps that carry the PR. Use three or fewer per mode. |
| `simulated` | bool | no | Marks a step that the example simulates (an LLM decision, a fake system). |
| `working` | bool | no | Shows the typing indicator in the chat when no tool item is running. |
| `composer` | string | no | Placeholder text of the chat input at this step. |

Changed values get a "changed" badge. New keys get a "new" badge. The page compares `locals` with the last step that has the same `frame`, and `state` with the step before.

## Chat item

Steps are numbered from 1 in each mode.

| Key | Applies to | Meaning |
|---|---|---|
| `role` | all | `user`, `assistant` or `tool`. |
| `at` | all | Step number where the item appears. |
| `text` | all | Message text. For `tool`, the text while it runs. |
| `name` | `assistant` | Sender name. Default: the "Agent" label. |
| `doneAt`, `doneText` | `tool` | Step number and text when the tool finishes. |
| `options` | `assistant` | Buttons under the message. |
| `chosen`, `chosenAt` | `assistant` | The option that the walkthrough follows, and the step where the user picks it. On step `at`, the `chosen` button jumps to `chosenAt`. |
| `after` | `assistant` | Text under the options. |
