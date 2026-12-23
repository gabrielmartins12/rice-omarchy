#!/usr/bin/env python3
"""Claude Code (and Codex, through adapters/codex/hook.py) → rice island.
Installed as a command hook by rice/tools/install_hooks.py; reads the hook
payload on stdin. Both agents send the same payloads and take the same
PermissionRequest decision JSON.

Every event but PermissionRequest is fire-and-forget. A PermissionRequest
waits for the island: allow/deny come back as Claude's decision JSON, and
"ask" (also: no island, timeout, any error) prints nothing, so Claude shows
its own prompt. This hook never fails Claude: errors end in exit 0.
"""
import importlib.machinery
import importlib.util
import json
import os
import sys
from pathlib import Path

EVENTS = {
    "SessionStart": "session_start", "UserPromptSubmit": "prompt", "PreToolUse": "tool_start",
    "PostToolUse": "tool_end", "PermissionRequest": "permission_request", "Notification": "waiting",
    "Stop": "stop", "SessionEnd": "session_end",
}
# The first of these in a tool's input says what it touches.
SUMMARY_KEYS = ("command", "file_path", "notebook_path", "path", "url", "pattern", "query", "description")
WAIT = 600  # the hook's own timeout is 610 s, so the island always answers first


def _summary(tool_input) -> str:
    if not isinstance(tool_input, dict):
        return ""
    for key in SUMMARY_KEYS:
        if isinstance(tool_input.get(key), str) and tool_input[key]:
            return tool_input[key]
    return json.dumps(tool_input, ensure_ascii=False) if tool_input else ""


def _request_text(tool: str, tool_input) -> str:
    """What the card shows: the whole input, the same text a bot's request gets. Loaded only for a permission."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from botlib.saidas.permissoes import request_text
    return request_text(tool, tool_input)


def to_event(payload: dict, pid: int, agent: str = "claude") -> dict | None:
    event = EVENTS.get(payload.get("hook_event_name"))
    if not event:
        return None
    out = {"agent": agent, "session": str(payload.get("session_id", "")), "cwd": str(payload.get("cwd", "")),
           "pid": pid, "event": event}
    if event in ("tool_start", "permission_request"):
        out["tool"] = str(payload.get("tool_name", ""))
        given = payload.get("tool_input")
        out["summary"] = _request_text(out["tool"], given) if event == "permission_request" else _summary(given)
    return out


def decision_output(decision: str) -> dict | None:
    if decision == "allow":
        return {"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": {"behavior": "allow"}}}
    if decision == "deny":
        return {"hookSpecificOutput": {"hookEventName": "PermissionRequest",
                                       "decision": {"behavior": "deny", "message": "The user denied this from the rice island."}}}
    return None


def _log_decision(env, event, decision):
    path = env.get("RICE_BOT_DECISIONS")
    if not path:
        return
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps({"bot": event["bot"], "tool": event["tool"], "summary": event["summary"],
                            "decision": decision}, ensure_ascii=False) + "\n")


def _speak(text: str) -> None:
    """The maestro's answer, read aloud by `rice-maestro dizer`, detached so the hook returns at once."""
    import subprocess
    import tempfile
    with tempfile.TemporaryFile() as words:
        words.write(text.encode())
        words.seek(0)
        subprocess.Popen([str(Path(__file__).resolve().parents[2] / "bin" / "rice-maestro"), "dizer"], stdin=words,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def handle(stdin_text: str, pid: int, emitter, agent: str = "claude", env=None, speak=_speak) -> str:
    """With RICE_BOT set this agent is a rice bot: events carry the bot, and a
    Claude bot's permission is left to its rice-perm tool (one card, not two)."""
    env = os.environ if env is None else env
    bot = env.get("RICE_BOT", "")
    try:
        payload = json.loads(stdin_text)
    except ValueError:
        return ""
    if not isinstance(payload, dict):
        return ""
    event = to_event(payload, pid, agent)
    if not event:
        return ""
    if bot:
        event["bot"] = bot
    if event["event"] != "permission_request":
        emitter.emit(event)
        if event["event"] == "stop" and agent == "claude" and env.get("RICE_MAESTRO") == "1" and not bot:
            text = payload.get("last_assistant_message")
            if isinstance(text, str) and text.strip():
                speak(text)
        return ""
    if bot and agent == "claude":
        return ""
    decision = emitter.request(event, timeout=WAIT)
    if bot:
        _log_decision(env, event, decision)
    out = decision_output(decision)
    return json.dumps(out) if out else ""


def _emitter():
    path = Path(__file__).resolve().parents[2] / "bin" / "rice-island-emit"
    loader = importlib.machinery.SourceFileLoader("rice_island_emit", str(path))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("rice_island_emit", loader))
    loader.exec_module(module)
    return module


def run(agent: str) -> None:
    try:
        if "RICE_BOT" in os.environ:
            sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
            from botlib.identidade import forget_finished_bot
            forget_finished_bot()
        result = handle(sys.stdin.read(), os.getppid(), _emitter(), agent)
        if result:
            print(result)
    except Exception:  # noqa: BLE001 — the agent must never break because of the island
        pass
    sys.exit(0)


if __name__ == "__main__":
    run("claude")
