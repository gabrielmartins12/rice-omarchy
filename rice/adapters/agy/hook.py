#!/usr/bin/env python3
"""Antigravity CLI (agy 1.6) → rice island, for the avatar only.

agy's PreToolUse fires on every tool call, not only on the ones that would ask,
so the island never decides here: every event is fire-and-forget and the hook
always prints {} (agy's documented "no opinion"). agy has no SessionEnd; the
island drops sessions idle for 30 min. Hook failures fail open in agy.
"""
import importlib.util
import json
import os
import sys
from pathlib import Path

EVENTS = {"SessionStart": "session_start", "PreInvocation": "prompt", "PreToolUse": "tool_start",
          "PostToolUse": "tool_end", "Stop": "stop"}
SUMMARY_KEYS = ("CommandLine", "TargetFile", "AbsolutePath", "Url", "Query", "SearchPath",
                "command", "file_path", "path", "url", "query")


def _summary(args) -> str:
    if not isinstance(args, dict):
        return ""
    for key in SUMMARY_KEYS:
        if isinstance(args.get(key), str) and args[key]:
            return args[key]
    return json.dumps(args, ensure_ascii=False) if args else ""


def to_event(payload: dict, pid: int) -> dict | None:
    event = EVENTS.get(payload.get("hookEventName"))
    if not event:
        return None
    out = {"agent": "agy", "session": str(payload.get("conversationId", "")), "cwd": str(payload.get("cwd", "")),
           "pid": pid, "event": event}
    if event == "tool_start":
        call = payload.get("toolCall") if isinstance(payload.get("toolCall"), dict) else {}
        out["tool"] = str(call.get("name", ""))
        out["summary"] = _summary(call.get("args"))
    return out


def handle(stdin_text: str, pid: int, emitter) -> str:
    try:
        payload = json.loads(stdin_text)
        event = to_event(payload, pid) if isinstance(payload, dict) else None
        if event:
            emitter.emit(event)
    except ValueError:
        pass
    return "{}"


def _emitter():
    path = Path(__file__).resolve().parents[1] / "claude" / "hook.py"
    spec = importlib.util.spec_from_file_location("claude_hook", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module._emitter()


if __name__ == "__main__":
    out = "{}"
    try:
        out = handle(sys.stdin.read(), os.getppid(), _emitter())
    except Exception:  # noqa: BLE001 — never get in agy's way
        pass
    print(out)
    sys.exit(0)
