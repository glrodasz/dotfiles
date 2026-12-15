#!/usr/bin/env python3
"""Run a small Python example and record a line-by-line trace as JSON.

The trace is the source of truth for the walkthrough. Variable values, state
snapshots and console output come from a real run, not from memory.

Usage:
  python trace.py example.py --out trace.json
  python trace.py example.py --functions lookup,fake_metrics --state session_state --out trace.json
  python trace.py example.py --out trace.json -- --example-arg value

Options:
  --functions  Comma-separated function names to trace. Default: every function in the file.
  --state      Dotted path to snapshot at every event, found by walking up the call stack
               (for example "session_state" or "tool_context.state"). Repeatable.
  --max-events Stop recording after this many events (default 3000).
"""

from __future__ import annotations

import argparse
import inspect
import json
import os
import runpy
import sys
from typing import Any

MAX_TEXT = 240


def short(value: Any) -> str:
    try:
        text = repr(value)
    except Exception as exc:  # noqa: BLE001 - a broken __repr__ must not stop the trace
        text = f"<repr failed: {exc}>"
    return text if len(text) <= MAX_TEXT else text[: MAX_TEXT - 1] + "…"


def jsonable(value: Any, depth: int = 0) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value if not isinstance(value, str) or len(value) <= MAX_TEXT else value[: MAX_TEXT - 1] + "…"
    if depth > 4:
        return short(value)
    if isinstance(value, dict):
        return {str(k): jsonable(v, depth + 1) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [jsonable(v, depth + 1) for v in value]
    return short(value)


def is_noise(name: str, value: Any) -> bool:
    if name.startswith("__"):
        return True
    return inspect.ismodule(value) or inspect.isfunction(value) or inspect.isclass(value) or inspect.isbuiltin(value)


def resolve(frame: Any, path: str) -> tuple[bool, Any]:
    head, *rest = path.split(".")
    current = frame
    while current is not None and head not in current.f_locals:
        current = current.f_back
    if current is not None:
        value = current.f_locals[head]
    elif head in frame.f_globals:
        value = frame.f_globals[head]
    else:
        return False, None
    try:
        for part in rest:
            value = value[part] if isinstance(value, dict) else getattr(value, part)
    except (KeyError, AttributeError, TypeError):
        return False, None
    return True, value


class Recorder:
    def __init__(self, target: str, functions: set[str], state_paths: list[str], max_events: int):
        self.target = os.path.realpath(target)
        self.functions = functions
        self.state_paths = state_paths
        self.max_events = max_events
        self.events: list[dict[str, Any]] = []
        self.output: list[dict[str, Any]] = []
        self.truncated = False
        self.depth: dict[int, int] = {}

    def wants(self, frame: Any) -> bool:
        code = frame.f_code
        if os.path.realpath(code.co_filename) != self.target or code.co_name.startswith("<"):
            return False
        return not self.functions or code.co_name in self.functions

    def record(self, frame: Any, kind: str, arg: Any = None) -> None:
        if len(self.events) >= self.max_events:
            self.truncated = True
            return
        event: dict[str, Any] = {
            "seq": len(self.events),
            "event": kind,
            "func": frame.f_code.co_name,
            "frame": id(frame),
            "line": frame.f_lineno,
            "locals": {k: short(v) for k, v in frame.f_locals.items() if not is_noise(k, v)},
        }
        if kind == "call":
            caller = frame.f_back
            event["caller"] = caller.f_code.co_name if caller is not None else None
        if kind == "return":
            event["return"] = short(arg)
        if kind == "exception":
            event["exception"] = short(arg[1]) if isinstance(arg, tuple) and len(arg) > 1 else short(arg)
        state = {}
        for path in self.state_paths:
            found, value = resolve(frame, path)
            if found:
                state[path] = jsonable(value)
        if self.state_paths:
            event["state"] = state
        self.events.append(event)

    def global_trace(self, frame: Any, event: str, arg: Any):
        if event == "call" and self.wants(frame):
            self.record(frame, "call")
            return self.local_trace
        return None

    def local_trace(self, frame: Any, event: str, arg: Any):
        if event in ("line", "return", "exception"):
            self.record(frame, event, arg)
        return self.local_trace


class Tee:
    """Copy writes to the real stream and keep each printed line with its position in the trace."""

    def __init__(self, real: Any, recorder: Recorder):
        self.real = real
        self.recorder = recorder
        self.buffer = ""

    def write(self, text: str) -> int:
        self.real.write(text)
        self.buffer += text
        while "\n" in self.buffer:
            line, self.buffer = self.buffer.split("\n", 1)
            self.recorder.output.append({"seq": len(self.recorder.events), "text": line})
        return len(text)

    def flush(self) -> None:
        if self.buffer:
            self.recorder.output.append({"seq": len(self.recorder.events), "text": self.buffer})
            self.buffer = ""
        self.real.flush()


def main() -> int:
    argv = sys.argv[1:]
    passthrough: list[str] = []
    if "--" in argv:
        cut = argv.index("--")
        argv, passthrough = argv[:cut], argv[cut + 1 :]

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("example")
    parser.add_argument("--out", required=True)
    parser.add_argument("--functions", default="")
    parser.add_argument("--state", action="append", default=[])
    parser.add_argument("--max-events", type=int, default=3000)
    args = parser.parse_args(argv)

    target = os.path.realpath(args.example)
    functions = {f.strip() for f in args.functions.split(",") if f.strip()}
    recorder = Recorder(target, functions, args.state, args.max_events)

    with open(target, encoding="utf-8") as handle:
        code = handle.read()

    real_stdout = sys.stdout
    sys.stdout = Tee(real_stdout, recorder)
    sys.argv = [target, *passthrough]
    sys.path.insert(0, os.path.dirname(target))
    error = None
    sys.settrace(recorder.global_trace)
    try:
        runpy.run_path(target, run_name="__main__")
    except SystemExit as exc:
        if exc.code not in (0, None):
            error = f"SystemExit({exc.code})"
    except BaseException as exc:  # noqa: BLE001 - report any failure in the trace
        error = f"{type(exc).__name__}: {exc}"
    finally:
        sys.settrace(None)
        sys.stdout.flush()
        sys.stdout = real_stdout

    result = {
        "file": os.path.basename(target),
        "code": code,
        "functions": sorted(functions),
        "state_paths": args.state,
        "events": recorder.events,
        "output": recorder.output,
        "truncated": recorder.truncated,
        "error": error,
    }
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=1)

    print(
        f"trace: {len(recorder.events)} events, {len(recorder.output)} output lines"
        + (", TRUNCATED" if recorder.truncated else "")
        + (f", ERROR {error}" if error else ""),
        file=sys.stderr,
    )
    return 1 if error else 0


if __name__ == "__main__":
    sys.exit(main())
