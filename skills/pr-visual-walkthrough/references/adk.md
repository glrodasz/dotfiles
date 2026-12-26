# Adapter: Google ADK

Use this adapter when the changed code imports `google.adk` or the repository builds ADK
agents.

## Contents

1. What to find in the PR
2. Actors
3. Build the example
4. Trace it
5. Fill events and chat
6. Facts to teach

## 1. What to find in the PR

Read the diff and mark which of these parts it touches:

| Part | Look for |
|---|---|
| Agents | `LlmAgent`, `Agent`, `SequentialAgent`, `ParallelAgent`, `LoopAgent`, custom `BaseAgent` subclasses, `instruction` text |
| Tools | plain functions in `tools=[...]`, `FunctionTool`, `AgentTool`, `MCPToolset`, `LongRunningFunctionTool` |
| Tool context | a `tool_context` parameter, `tool_context.state`, `tool_context.actions` |
| Callbacks | `before_model_callback`, `after_model_callback`, `before_tool_callback`, `after_tool_callback`, `before_agent_callback`, `after_agent_callback` |
| Session state | `state[...]` reads and writes, `state_delta`, the `user:`, `app:` and `temp:` key prefixes |
| Events | `Event`, `event.get_function_calls()`, `event.get_function_responses()`, `event.is_final_response()` |
| Runner | `Runner`, `run_async`, session services |
| Agent boundaries | A2A calls, agent cards, `RemoteA2aAgent`, HTTP calls between agents, wire models (Pydantic) |

The flow usually starts at a user message and ends at the final response. Pick the turn or
turns where the changed code runs.

## 2. Actors

Use a small, fixed set of actor names in `from` and `to`. Reuse the names from the code.

- `User`
- `Runner` (or `main` when the example drives the loop itself)
- The model, by the agent name or `Model`
- Each tool, by its function name
- Each callback, by its function name
- `Session`
- Each external system, by its fake name (`fake_shipping`, `fake_orchestrator`)

Keep the set at seven names or fewer. Merge actors that the reader does not need to tell
apart.

## 3. Build the example

Write one runnable Python file per mode. Keep the PR's real names: functions, state keys,
statuses, wire fields.

### Default: a scripted driver (no ADK install, no API key)

This is the default because it always runs and the trace stays small.

1. Copy the changed tool and callback functions with their real signatures. Keep the
   parameter name `tool_context`.
2. Replace `ToolContext` with a small `FakeToolContext` that holds `state` (and `actions`
   if the code uses it). Give it a short `__repr__` that shows the state.
3. Replace the LLM with a function named `simulated_model`. It returns the tool call that
   the agent instruction asks for. Mark every step that comes from it with
   `"simulated": true`.
4. Replace each external system (MCP server, HTTP API, other agent) with a function named
   `fake_<system>`. Return the payload shapes from the PR's tests or fixtures. Do not
   invent fields.
5. Write `main()` as the turn loop: for each user message, call `simulated_model`, then
   the tool, then print one console line.
6. Keep the session state in one dict named `session_state`. Pass it into
   `FakeToolContext`.
7. When the PR is about events, keep a list named `session_events` and append one dict per
   event that ADK records (user message, function call, function response, final text).

`assets/example/after.py` and `assets/example/before.py` follow this pattern.

### Optional: the real Runner with a scripted model

Use this option only when the behavior depends on the Runner itself (event order,
`state_delta` merging, callbacks, agent transfer) and `google-adk` is installed.

1. Subclass `google.adk.models.BaseLlm`. Return scripted `LlmResponse` objects that hold
   the function calls and the final text.
2. Check the method signature in the installed version first:
   ```
   python -c "import inspect, google.adk.models as m; print(inspect.signature(m.BaseLlm.generate_content_async))"
   ```
3. Build the agent with that model, run it with `InMemorySessionService` and
   `Runner.run_async`, and print one line per event.
4. Trace only the tools and callbacks (`--functions`). The Runner internals are noise.

If the signature check fails or the run needs credentials, go back to the scripted driver.

## 4. Trace it

```
python3 <skill-directory>/scripts/trace.py after.py --functions main,simulated_model,lookup,fake_shipping --state session_state --out after.trace.json
```

- List the example functions in `--functions`. Leave out `__init__` and `__repr__` of the
  fakes.
- Use `--state session_state` for the scripted driver. Use `--state tool_context.state`
  when the session lives only inside a tool.
- Add `--state session_events` when the example records events.

## 5. Fill events and chat

- `events`: copy the final `session_events` list, one item per event, with `who` set to
  `user`, `model` or `tool`. Set each step's `ev` to the length of the list at that step
  (the state snapshot shows it).
- `chat`: add the user messages and the final model text. Add a `tool` item from the step
  where the model calls a tool to the step where the tool returns.
- When the tool asks the user to choose, give the assistant item `options`, `chosen` and
  `chosenAt`.
- Set `"working": true` on steps between a user message and the next model text.

## 6. Facts to teach

Put these in notes where they apply. They are the parts of ADK that readers most often get
wrong.

- The model never executes code. It returns a function call, and ADK runs the tool.
- ADK finds the context parameter by its name, `tool_context`, and hides it from the
  model. The position in the signature does not matter. Check this in the installed
  version if the PR depends on it.
- A tool's writes to `tool_context.state` go into the `state_delta` of the tool's event.
  The session service saves them.
- Keys with the `temp:` prefix are not saved after the invocation.
- Each user message starts a new run. Nothing waits in memory between turns. Only the
  session (state and events) carries over.
- The model reads the whole event history of the session on every call. That is how it
  connects a short answer to an earlier question.
