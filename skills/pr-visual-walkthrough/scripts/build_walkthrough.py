#!/usr/bin/env python3
"""Validate a walkthrough JSON and render it into the HTML template.

Usage:
  python build_walkthrough.py walkthrough.json --out walkthrough.html
  python build_walkthrough.py walkthrough.json --check     # validate only

Exits with status 1 when the data has errors. Warnings do not stop the build.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "..", "assets", "walkthrough.html")
PLACEHOLDER = "/*__WALKTHROUGH_DATA__*/null"
TODO = "TODO"


def strip_private(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: strip_private(v) for k, v in value.items() if not str(k).startswith("_")}
    if isinstance(value, list):
        return [strip_private(v) for v in value]
    return value


def validate(doc: dict[str, Any]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    def text_ok(where: str, value: Any, required: bool = True) -> None:
        if not isinstance(value, str) or not value.strip():
            if required:
                errors.append(f"{where}: missing text")
        elif value.strip().startswith(TODO):
            errors.append(f"{where}: still says TODO")

    text_ok("title", doc.get("title"))
    change = doc.get("change") or {}
    if change:
        text_ok("change.before", change.get("before"), required=False)
        text_ok("change.after", change.get("after"), required=False)
    modes = doc.get("modes")
    if not isinstance(modes, list) or not modes:
        errors.append("modes: need at least one mode")
        return errors, warnings

    ids = [m.get("id") for m in modes]
    if len(set(ids)) != len(ids):
        errors.append("modes: ids repeat")

    for mi, mode in enumerate(modes):
        mw = f"modes[{mi}] ({mode.get('id')})"
        text_ok(f"{mw}.id", mode.get("id"))
        text_ok(f"{mw}.label", mode.get("label"))
        files = mode.get("files") or []
        if not files:
            errors.append(f"{mw}.files: need at least one file")
        sizes = {}
        for fi, f in enumerate(files):
            if not f.get("name") or not isinstance(f.get("code"), str):
                errors.append(f"{mw}.files[{fi}]: need name and code")
                continue
            sizes[f["name"]] = len(f["code"].split("\n"))
        events = mode.get("events") or []
        console = mode.get("console") or []
        steps = mode.get("steps") or []
        if not steps:
            errors.append(f"{mw}.steps: need at least one step")
        if len(steps) > 40:
            warnings.append(f"{mw}: {len(steps)} steps, readers lose the thread above about 30")

        prev_ev, prev_out = 0, 0
        for si, step in enumerate(steps):
            sw = f"{mw}.steps[{si}] (step {si + 1})"
            text_ok(f"{sw}.title", step.get("title"))
            text_ok(f"{sw}.note", step.get("note"))
            if step.get("group", "").startswith(TODO):
                errors.append(f"{sw}.group: still says TODO")
            name = step.get("file") or (files[0]["name"] if files else None)
            if name not in sizes:
                errors.append(f"{sw}.file: '{name}' is not in files")
            else:
                for line in step.get("lines") or []:
                    if not isinstance(line, int) or not 1 <= line <= sizes[name]:
                        errors.append(f"{sw}.lines: {line} is outside {name} (1-{sizes[name]})")
            if not step.get("lines"):
                warnings.append(f"{sw}: no lines highlighted")
            for key in ("locals", "state"):
                if key in step and step[key] is not None and not isinstance(step[key], dict):
                    errors.append(f"{sw}.{key}: must be an object or null")
            ev, out = step.get("ev", 0), step.get("out", 0)
            if not 0 <= ev <= len(events):
                errors.append(f"{sw}.ev: {ev} is outside 0-{len(events)}")
            if not 0 <= out <= len(console):
                errors.append(f"{sw}.out: {out} is outside 0-{len(console)}")
            if ev < prev_ev or out < prev_out:
                warnings.append(f"{sw}: events or console count goes backwards")
            prev_ev, prev_out = ev, out
            if step.get("to") and not step.get("from"):
                errors.append(f"{sw}: 'to' without 'from'")

        for ci, item in enumerate(mode.get("chat") or []):
            cw = f"{mw}.chat[{ci}]"
            if item.get("role") not in ("user", "assistant", "tool"):
                errors.append(f"{cw}.role: use user, assistant or tool")
            for key in ("at", "doneAt", "chosenAt"):
                if key in item and not (isinstance(item[key], int) and 1 <= item[key] <= len(steps)):
                    errors.append(f"{cw}.{key}: {item.get(key)} is outside steps 1-{len(steps)}")
            if "at" not in item:
                errors.append(f"{cw}.at: missing")
            if item.get("role") == "tool" and "doneAt" in item and not item.get("doneText"):
                errors.append(f"{cw}: doneAt without doneText")
            if item.get("chosen") and item.get("chosen") not in (item.get("options") or []):
                errors.append(f"{cw}.chosen: not one of the options")

    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("data")
    parser.add_argument("--out")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--template", default=TEMPLATE)
    args = parser.parse_args()

    with open(args.data, encoding="utf-8") as handle:
        doc = json.load(handle)

    errors, warnings = validate(doc)
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    for e in errors:
        print(f"error: {e}", file=sys.stderr)
    if errors:
        print(f"{len(errors)} error(s). Fix the data and build again.", file=sys.stderr)
        return 1
    if args.check:
        print("ok: the data is valid", file=sys.stderr)
        return 0
    if not args.out:
        parser.error("give --out or --check")

    with open(args.template, encoding="utf-8") as handle:
        template = handle.read()
    if PLACEHOLDER not in template:
        print("error: the template has no data placeholder", file=sys.stderr)
        return 1

    payload = json.dumps(strip_private(doc), ensure_ascii=False).replace("</", "<\\/")
    html = template.replace(PLACEHOLDER, payload, 1)
    title = doc.get("title", "PR walkthrough").replace("&", "&amp;").replace("<", "&lt;")
    html = html.replace("<title>PR walkthrough</title>", f"<title>{title}</title>", 1)

    with open(args.out, "w", encoding="utf-8") as handle:
        handle.write(html)
    print(f"built: {args.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
