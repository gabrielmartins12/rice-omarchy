"""Antigravity (agy 1.6) adapter: camelCase hook payloads → island events; never decides anything."""
import importlib.util
import json
import sys
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "adapters" / "agy" / "hook.py"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import isolado  # noqa: E402,F401
spec = importlib.util.spec_from_file_location("agy_hook", HOOK)
hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hook)

BASE = {"conversationId": "c1", "rootConversationId": "c1", "cwd": "/home/g/site", "workspacePaths": ["/home/g/site"],
        "modelName": "gemini", "lastUserInput": "secret", "transcriptPath": "/t", "artifactDirectoryPath": "/a"}


def payload(name, **extra):
    return {**BASE, "hookEventName": name, **extra}


class FakeEmitter:
    def __init__(self):
        self.emitted = []

    def emit(self, event):
        self.emitted.append(event)

    def request(self, event, timeout=600):
        raise AssertionError("agy never asks the island")


class ToEvent(unittest.TestCase):
    def test_lifecycle(self):
        cases = {"SessionStart": "session_start", "PreInvocation": "prompt", "PostToolUse": "tool_end", "Stop": "stop"}
        for name, event in cases.items():
            e = hook.to_event(payload(name), pid=5)
            self.assertEqual((e["agent"], e["session"], e["cwd"], e["pid"], e["event"]), ("agy", "c1", "/home/g/site", 5, event))

    def test_a_tool_call_shows_its_command_or_file(self):
        e = hook.to_event(payload("PreToolUse", toolCall={"id": "x", "name": "run_command", "args": {"CommandLine": "npm run build"}}), pid=1)
        self.assertEqual((e["event"], e["tool"], e["summary"]), ("tool_start", "run_command", "npm run build"))
        e = hook.to_event(payload("PreToolUse", toolCall={"name": "write_to_file", "args": {"TargetFile": "/a/b.ts"}}), pid=1)
        self.assertEqual(e["summary"], "/a/b.ts")

    def test_the_user_input_never_leaves(self):
        self.assertNotIn("secret", json.dumps(hook.to_event(payload("PreInvocation"), pid=1)))

    def test_unknown_events_are_ignored(self):
        self.assertIsNone(hook.to_event(payload("PostInvocation"), pid=1))


class Handle(unittest.TestCase):
    def test_every_event_answers_the_documented_no_op(self):
        fake = FakeEmitter()
        for name in ("SessionStart", "PreInvocation", "PreToolUse", "PostToolUse", "Stop", "PostInvocation"):
            self.assertEqual(hook.handle(json.dumps(payload(name, toolCall={"name": "t", "args": {}})), 1, fake), "{}")
        self.assertEqual(len(fake.emitted), 5)

    def test_garbage_still_answers_the_no_op(self):
        fake = FakeEmitter()
        self.assertEqual(hook.handle("nope", 1, fake), "{}")
        self.assertEqual(fake.emitted, [])


if __name__ == "__main__":
    unittest.main()
