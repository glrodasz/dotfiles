#!/usr/bin/env python3
"""Build a trace from an instrumented example in any language.

The example prints one line per trace point, prefixed with "@@trace ", followed by JSON:

  @@trace {"event": "line", "func": "lookup", "line": 12, "locals": {"pending": null}, "state": {"db": {}}}

Fields:
  event   "call", "line" or "return" (required)
  func    function name (required)
  line    1-based line in the code file (required)
  locals  object, values are shown as text (optional)
  state   object, a snapshot of the state that persists (optional)
  frame   call id, to tell two calls of the same function apart (optional, default: func)
  caller  calling function, for "call" events (optional)
  return  returned value, for "return" events (optional)

Emit the point after the line runs, so locals and state show its effect.
Every other output line is kept as console output.

Usage:
  python jsonl_trace.py --code example.ts --out trace.json -- npx tsx example.ts
  node example.js | python jsonl_trace.py --code example.js --out trace.json
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from typing import Any

PREFIX = "@@trace "
LANGS = {".js": "javascript", ".mjs": "javascript", ".jsx": "javascript", ".ts": "typescript", ".tsx": "typescript",
         ".go": "go", ".java": "java", ".kt": "kotlin", ".rb": "ruby", ".cs": "csharp", ".rs": "rust",
         ".php": "php", ".swift": "swift", ".py": "python"}


def text(value: Any) -> str:
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    return json.dumps(value, ensure_ascii=False, default=str)


def main() -> int:
    argv = sys.argv[1:]
    command: list[str] = []
    if "--" in argv:
        cut = argv.index("--")
        argv, command = argv[:cut], argv[cut + 1 :]

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--code", required=True, help="the example file shown in the walkthrough")
    parser.add_argument("--out", required=True)
    parser.add_argument("--lang", help="highlight.js language (default: from the file extension)")
    args = parser.parse_args(argv)

    if command:
        run = subprocess.run(command, capture_output=True, text=True)
        stream = run.stdout.splitlines()
        if run.returncode != 0:
            sys.stderr.write(run.stderr)
        error = None if run.returncode == 0 else f"exit status {run.returncode}"
    else:
        stream = sys.stdin.read().splitlines()
        error = None

    events: list[dict[str, Any]] = []
    output: list[dict[str, Any]] = []
    problems: list[str] = []
    for number, raw in enumerate(stream, 1):
        if not raw.startswith(PREFIX):
            output.append({"seq": len(events), "text": raw})
            continue
        try:
            point = json.loads(raw[len(PREFIX) :])
        except json.JSONDecodeError as exc:
            problems.append(f"output line {number}: bad JSON ({exc})")
            continue
        missing = [k for k in ("event", "func", "line") if k not in point]
        if missing:
            problems.append(f"output line {number}: missing {', '.join(missing)}")
            continue
        event = {
            "seq": len(events),
            "event": point["event"],
            "func": point["func"],
            "frame": point.get("frame", point["func"]),
            "line": int(point["line"]),
            "locals": {k: text(v) for k, v in (point.get("locals") or {}).items()},
        }
        if "state" in point:
            event["state"] = {"state": point["state"]}
        if point["event"] == "call":
            event["caller"] = point.get("caller")
        if point["event"] == "return":
            event["return"] = text(point.get("return"))
        events.append(event)

    with open(args.code, encoding="utf-8") as handle:
        code = handle.read()
    size = len(code.split("\n"))
    for event in events:
        if not 1 <= event["line"] <= size:
            problems.append(f"trace point {event['seq']}: line {event['line']} is outside {args.code} (1-{size})")

    result = {
        "file": os.path.basename(args.code),
        "code": code,
        "functions": sorted({e["func"] for e in events}),
        "state_paths": ["state"] if any("state" in e for e in events) else [],
        "events": events,
        "output": output,
        "truncated": False,
        "error": error,
        "points_after_line": True,
        "lang": args.lang or LANGS.get(os.path.splitext(args.code)[1].lower(), "plaintext"),
        "value_style": "json",
    }
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=1)

    for problem in problems:
        print(f"problem: {problem}", file=sys.stderr)
    print(f"trace: {len(events)} events, {len(output)} output lines" + (f", ERROR {error}" if error else ""), file=sys.stderr)
    return 1 if error or problems else 0


if __name__ == "__main__":
    sys.exit(main())
