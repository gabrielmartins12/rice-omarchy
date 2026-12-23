#!/usr/bin/env python3
"""Codex → rice island. Codex 0.179 hooks send Claude-style payloads and take the
same PermissionRequest decision JSON, so this runs the Claude adapter as "codex"."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("claude_hook", Path(__file__).resolve().parents[1] / "claude" / "hook.py")
hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hook)

if __name__ == "__main__":
    hook.run("codex")
