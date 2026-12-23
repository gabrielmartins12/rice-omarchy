#!/usr/bin/env python3
"""Add the rice island's hooks to a coding agent's config.

  install_hooks.py claude [--remove]   ~/.claude/settings.json
  install_hooks.py codex  [--remove]   ~/.codex/hooks.json (then trust them once in Codex's /hooks)
  install_hooks.py agy    [--remove]   ~/.gemini/config/hooks.json (avatar only, no approvals)

Backs the file up first (and says where), keeps every other setting and hook
(plugins' too), replaces an older island entry instead of adding a second one,
and writes nothing when nothing would change. A symlinked file stays a symlink.
"""
import copy
import json
import os
import sys
from pathlib import Path

from instalar import gravar, ler

ADAPTERS = Path(__file__).resolve().parents[1] / "adapters"
TOOL_EVENTS = {"PreToolUse", "PostToolUse", "PermissionRequest"}
AGENTS = {
    "claude": {
        "path": Path.home() / ".claude" / "settings.json",
        "command": f"python3 {ADAPTERS / 'claude' / 'hook.py'}",
        "events": ["SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse",
                   "PermissionRequest", "Notification", "Stop", "SessionEnd"],
        "timeouts": {"PermissionRequest": 610},
    },
    "codex": {
        "path": Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "hooks.json",
        "command": f"python3 {ADAPTERS / 'codex' / 'hook.py'}",
        "events": ["SessionStart", "UserPromptSubmit", "PreToolUse", "PermissionRequest",
                   "PostToolUse", "Stop", "SessionEnd"],
        # Codex caps SessionEnd at 3 s.
        "timeouts": {"PermissionRequest": 610, "SessionEnd": 3},
    },
    # agy: named hook groups; PreToolUse/PostToolUse take matcher wrappers,
    # the others take handlers directly. All notify only.
    "agy": {
        "path": Path.home() / ".gemini" / "config" / "hooks.json",
        "command": f"python3 {ADAPTERS / 'agy' / 'hook.py'}",
        "events": ["SessionStart", "PreInvocation", "PreToolUse", "PostToolUse", "Stop"],
        "group": "rice-island",
    },
}


def _is_island(entry: dict) -> bool:
    return any("rice/adapters/" in h.get("command", "") and h.get("command", "").endswith("hook.py")
               for h in entry.get("hooks", []))


def unmerge(settings: dict) -> dict:
    settings.pop("rice-island", None)
    hooks = settings.get("hooks", {})
    for event in list(hooks):
        hooks[event] = [e for e in hooks[event] if not _is_island(e)]
        if not hooks[event]:
            del hooks[event]
    if not hooks:
        settings.pop("hooks", None)
    return settings


def _merge_group(spec: dict, settings: dict) -> dict:
    handler = {"type": "command", "command": spec["command"], "timeout": 5}
    group = {"enabled": True}
    for event in spec["events"]:
        group[event] = [{"matcher": "*", "hooks": [dict(handler)]}] if event in TOOL_EVENTS else [dict(handler)]
    settings[spec["group"]] = group
    return settings


def merge(agent: str, settings: dict) -> dict:
    spec = AGENTS[agent]
    if "group" in spec:
        return _merge_group(spec, unmerge(settings))
    hooks = unmerge(settings).setdefault("hooks", {})
    for event in spec["events"]:
        handler = {"type": "command", "command": spec["command"], "timeout": spec["timeouts"].get(event, 5)}
        if event != "PermissionRequest":
            handler["async"] = True  # notify only: never slow the agent down
        entry = {"hooks": [handler]}
        if event in TOOL_EVENTS:
            entry = {"matcher": "*", **entry}
        hooks.setdefault(event, []).append(entry)
    return settings


def main(agent: str, path: Path | None = None, remove: bool = False) -> None:
    path = path or AGENTS[agent]["path"]
    before = ler(path)
    try:
        settings = json.loads(before or b"{}")
    except ValueError:
        sys.exit(f"{path} is not valid JSON; fix it first, nothing was changed")
    updated = copy.deepcopy(settings)
    updated = unmerge(updated) if remove else merge(agent, updated)
    if updated == settings:
        return
    try:
        backup = gravar(path, json.dumps(updated, indent=2, ensure_ascii=False) + "\n", before)
    except (OSError, ValueError) as error:
        sys.exit(f"{path}: {error}")
    if backup:
        print(f"backup: {backup}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0] not in AGENTS:
        sys.exit(__doc__.strip().splitlines()[2])
    main(args[0], remove="--remove" in args)
