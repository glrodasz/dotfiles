#!/usr/bin/env python3
"""Turn a trace from trace.py into a draft walkthrough mode.

The draft has one step per traced event, with lines, frame, caller and callee,
locals, state and console counts filled from the trace. Titles and notes are
left as "TODO" for you to write. Merge, drop and reorder steps after drafting.

Usage:
  python draft_steps.py trace.json --mode-id after --mode-label "After" --out walkthrough.json
  python draft_steps.py before.trace.json --mode-id before --mode-label "Before" --append-to walkthrough.json

Options:
  --title, --subtitle, --lang   Top-level fields, used when a new document is written.
  --state-label                 Label shown next to the state panel title.
  --file-name                   Name to show for the code file (default: the traced file name).
  --append-to                   Add this mode to an existing walkthrough JSON instead of writing a new one.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any


def collapse_state(state: dict[str, Any] | None, style: str = "python") -> dict[str, Any] | None:
    """One state path shows its own keys. Several paths show one row per path.

    Values use the same style as the locals panel: Python repr, or JSON for other languages.
    """
    if state is None:
        return None
    show = repr if style == "python" else (lambda v: json.dumps(v, ensure_ascii=False, default=str))
    if len(state) == 1:
        value = next(iter(state.values()))
        if isinstance(value, dict):
            return {k: show(v) for k, v in value.items()}
    return {k: show(v) for k, v in state.items()}


def build_mode(trace: dict[str, Any], mode_id: str, label: str, file_name: str | None, state_label: str | None) -> dict[str, Any]:
    events = trace["events"]
    output = trace["output"]
    name = file_name or trace["file"]
    after_line = bool(trace.get("points_after_line"))
    style = trace.get("value_style", "python")
    steps: list[dict[str, Any]] = []

    for k, event in enumerate(events):
        nxt = events[k + 1] if k + 1 < len(events) else None
        locals_ = dict(event["locals"])

        if event["event"] == "line" and after_line:
            frm, to = event["func"], None
            label_text = f"line {event['line']}"
        elif event["event"] == "line":
            later_same = next((e for e in events[k + 1 :] if e["frame"] == event["frame"]), None)
            jumped = later_same is not None and any(e["frame"] != event["frame"] for e in events[k + 1 : later_same["seq"]])
            if later_same is not None and not jumped:
                locals_ = dict(later_same["locals"])
            frm, to = event["func"], None
            label_text = f"line {event['line']}"
        elif event["event"] == "call":
            frm, to = event.get("caller") or "caller", event["func"]
            label_text = f"{event['func']}(" + ", ".join(f"{a}={v}" for a, v in event["locals"].items()) + ")"
        elif event["event"] == "return":
            caller = next((e.get("caller") for e in reversed(events[:k]) if e["event"] == "call" and e["frame"] == event["frame"]), None)
            frm, to = event["func"], caller or "caller"
            locals_["return value"] = event.get("return")
            label_text = f"returns {event.get('return')}"
        else:
            frm, to = event["func"], None
            locals_["exception"] = event.get("exception")
            label_text = f"raises {event.get('exception')}"

        state_source = event if after_line or nxt is None or "state" not in nxt else nxt
        step: dict[str, Any] = {
            "group": "TODO",
            "title": "TODO",
            "note": "TODO",
            "file": name,
            "lines": [event["line"]],
            "from": frm,
            "label": label_text,
            "frame": f"{event['func']}()",
            "locals": locals_,
            "out": sum(1 for o in output if o["seq"] <= (k if after_line else k + 1)),
            "_trace": {"seq": event["seq"], "event": event["event"]},
        }
        if to:
            step["to"] = to
        if event["event"] == "call":
            step["newFrame"] = True
        if "state" in state_source:
            step["state"] = collapse_state(state_source["state"], style)
        steps.append(step)

    mode: dict[str, Any] = {
        "id": mode_id,
        "label": label,
        "files": [{"name": name, "lang": trace.get("lang", "python"), "code": trace["code"].rstrip("\n")}],
        "console": [o["text"] for o in output],
        "events": [],
        "steps": steps,
    }
    if state_label:
        mode["stateLabel"] = state_label
    return mode


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("trace")
    parser.add_argument("--mode-id", required=True)
    parser.add_argument("--mode-label", required=True)
    parser.add_argument("--out")
    parser.add_argument("--append-to")
    parser.add_argument("--title", default="TODO")
    parser.add_argument("--subtitle", default="")
    parser.add_argument("--lang", default="en")
    parser.add_argument("--state-label")
    parser.add_argument("--file-name")
    args = parser.parse_args()

    if not args.out and not args.append_to:
        parser.error("give --out or --append-to")

    with open(args.trace, encoding="utf-8") as handle:
        trace = json.load(handle)
    if trace.get("error"):
        print(f"warning: the traced run failed: {trace['error']}", file=sys.stderr)
    if trace.get("truncated"):
        print("warning: the trace is truncated, raise --max-events or trace fewer functions", file=sys.stderr)

    mode = build_mode(trace, args.mode_id, args.mode_label, args.file_name, args.state_label)

    if args.append_to:
        with open(args.append_to, encoding="utf-8") as handle:
            doc = json.load(handle)
        doc["modes"] = [m for m in doc.get("modes", []) if m.get("id") != args.mode_id] + [mode]
        target = args.out or args.append_to
    else:
        doc = {
            "title": args.title,
            "subtitle": args.subtitle,
            "lang": args.lang,
            "change": {"before": "TODO", "after": "TODO"},
            "modes": [mode],
        }
        target = args.out

    with open(target, "w", encoding="utf-8") as handle:
        json.dump(doc, handle, ensure_ascii=False, indent=1)
    print(f"draft: {len(mode['steps'])} steps in mode '{args.mode_id}' -> {target}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
