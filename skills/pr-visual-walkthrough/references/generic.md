# Adapter: any other app

Use this adapter when no framework adapter fits. It covers HTTP services, workers and
jobs, command-line tools, libraries and frontend logic.

## Contents

1. Pick the shape
2. Actors
3. Build the example in Python
4. Build the example in another language
5. State, console and chat

## 1. Pick the shape

| App type | Entry point | What persists between steps | Typical external parts |
|---|---|---|---|
| HTTP service | a route handler | database rows, cache, session | other services, queues |
| Worker or job | the message or schedule handler | database rows, job status | queue, storage |
| Command-line tool | `main` and its arguments | files, config | filesystem, network |
| Library | the public function | object state | none |
| Frontend logic | an event handler, a hook, a reducer | the store or component state | API client |

A walkthrough shows one path through this shape: entry point, the changed logic, the
external call, the result.

## 2. Actors

Name actors by role and keep the code names: `Client`, the handler name, the service name,
the repository name, `DB`, and one name per external system (`fake_payments`). Use seven
names or fewer.

## 3. Build the example in Python

Use Python when the PR is in Python, or when the logic is plain enough that a Python model
of it teaches the same thing. Say so in the subtitle when the PR is in another language.

1. Copy the changed functions with their real names and signatures.
2. Replace each external system with a function or a small class named `fake_<system>`.
   Return the payload shapes from the PR's tests or fixtures.
3. Keep everything that persists in one dict, for example `fake_db`. Trace it with
   `--state fake_db`.
4. Write `main()` as the sequence of requests or events the flow needs, and print one
   console line per request and response.
5. Run it and check that the output matches what the PR's tests expect.

```
python3 <skill-directory>/scripts/trace.py after.py --functions main,handle_refund,fake_payments --state fake_db --out after.trace.json
```

## 4. Build the example in another language

Use the PR's own language when the reader needs to see real syntax (TypeScript types, Go
errors, React hooks).

1. Write the example in that language, following the same rules as above.
2. Add a tiny helper that prints one trace point per step:
   ```ts
   const t = (p: object) => console.log("@@trace " + JSON.stringify(p));
   ```
3. Call it after each line you want to show, with `event`, `func`, `line`, `locals` and
   `state`. Emit a `call` point at the top of each function and a `return` point before
   each return. The full field list is in the header of `scripts/jsonl_trace.py`.
4. Write the line numbers by hand. Check them after the build, because the scripts cannot
   read them from the code.
5. Convert the output:
   ```
   python3 <skill-directory>/scripts/jsonl_trace.py --code after.ts --out after.trace.json -- npx tsx after.ts
   ```

The trace helper lines are part of the shown code. Put the helper on one line at the top
of the file, and keep each call on the same line as the statement it reports (after a
`;`). The reader can then skip them, and the line numbers stay those of the real
statements.

## 5. State, console and chat

- `stateLabel`: name the thing that persists, for example `fake_db` or `store`.
- Console: one line per request, response and log the PR adds.
- Chat: use it only when the app has a conversational interface. For other apps, leave
  `chat` empty and let the console show what the client sees.
