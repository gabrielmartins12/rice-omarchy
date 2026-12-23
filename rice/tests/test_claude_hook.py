"""Claude Code adapter: hook payloads → island events, island answers → hook output."""
import importlib.util
import json
import sys
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "adapters" / "claude" / "hook.py"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import isolado  # noqa: E402,F401
spec = importlib.util.spec_from_file_location("claude_hook", HOOK)
hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hook)

BASE = {"session_id": "abc", "cwd": "/home/g/rice", "transcript_path": "/tmp/t.jsonl", "permission_mode": "default"}


def payload(name, **extra):
    return {**BASE, "hook_event_name": name, **extra}


class ToEvent(unittest.TestCase):
    def test_lifecycle_events(self):
        cases = {"SessionStart": "session_start", "UserPromptSubmit": "prompt", "PostToolUse": "tool_end",
                 "Notification": "waiting", "Stop": "stop", "SessionEnd": "session_end"}
        for name, event in cases.items():
            e = hook.to_event(payload(name), pid=42)
            self.assertEqual((e["agent"], e["session"], e["cwd"], e["pid"], e["event"]),
                             ("claude", "abc", "/home/g/rice", 42, event), name)

    def test_a_prompt_text_never_leaves_the_terminal(self):
        e = hook.to_event(payload("UserPromptSubmit", prompt="my secret plan"), pid=1)
        self.assertNotIn("my secret plan", json.dumps(e))

    def test_tool_events_carry_what_the_tool_touches(self):
        e = hook.to_event(payload("PreToolUse", tool_name="Bash", tool_input={"command": "git push"}), pid=1)
        self.assertEqual((e["event"], e["tool"], e["summary"]), ("tool_start", "Bash", "git push"))
        e = hook.to_event(payload("PermissionRequest", tool_name="Edit", tool_input={"file_path": "/a/b.py"}), pid=1)
        self.assertEqual((e["event"], e["tool"], e["summary"]), ("permission_request", "Edit", "/a/b.py"))
        e = hook.to_event(payload("PreToolUse", tool_name="WebFetch", tool_input={"url": "https://x"}), pid=1)
        self.assertEqual(e["summary"], "https://x")

    def test_a_permission_shows_the_whole_input_and_activity_stays_short(self):
        write = {"tool_name": "Write", "tool_input": {"file_path": "/a/b.py", "content": "import os"}}
        self.assertEqual(hook.to_event(payload("PermissionRequest", **write), pid=1)["summary"], "/a/b.py\ncontent: import os")
        self.assertEqual(hook.to_event(payload("PreToolUse", **write), pid=1)["summary"], "/a/b.py")

    def test_an_unknown_tool_shows_its_input(self):
        e = hook.to_event(payload("PreToolUse", tool_name="mcp__x__y", tool_input={"q": 1}), pid=1)
        self.assertEqual(e["summary"], '{"q": 1}')

    def test_unknown_hook_events_are_ignored(self):
        self.assertIsNone(hook.to_event(payload("PreCompact"), pid=1))


class Decision(unittest.TestCase):
    def test_allow_and_deny_become_claude_decisions(self):
        allow = hook.decision_output("allow")
        self.assertEqual(allow, {"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": {"behavior": "allow"}}})
        deny = hook.decision_output("deny")["hookSpecificOutput"]["decision"]
        self.assertEqual(deny["behavior"], "deny")
        self.assertTrue(deny["message"])

    def test_ask_leaves_the_decision_to_claude(self):
        self.assertIsNone(hook.decision_output("ask"))
        self.assertIsNone(hook.decision_output("always"))


class FakeEmitter:
    def __init__(self, answer="ask"):
        self.answer, self.emitted, self.requested = answer, [], []

    def emit(self, event):
        self.emitted.append(event)

    def request(self, event, timeout=600):
        self.requested.append((event, timeout))
        return self.answer


class Handle(unittest.TestCase):
    def test_a_permission_request_waits_for_the_island(self):
        fake = FakeEmitter("allow")
        out = hook.handle(json.dumps(payload("PermissionRequest", tool_name="Bash", tool_input={"command": "ls"})), 7, fake)
        self.assertEqual(json.loads(out)["hookSpecificOutput"]["decision"]["behavior"], "allow")
        self.assertLess(fake.requested[0][1], 610, "the island answers before Claude kills the hook")

    def test_other_events_only_notify(self):
        fake = FakeEmitter()
        self.assertEqual(hook.handle(json.dumps(payload("Stop")), 7, fake), "")
        self.assertEqual(fake.emitted[0]["event"], "stop")
        self.assertEqual(fake.requested, [])

    def test_garbage_on_stdin_never_breaks_claude(self):
        fake = FakeEmitter()
        self.assertEqual(hook.handle("{nope", 7, fake), "")
        self.assertEqual(hook.handle("[]", 7, fake), "")
        self.assertEqual((fake.emitted, fake.requested), ([], []))


class Codex(unittest.TestCase):
    """Codex 0.179 sends the same snake_case payloads and takes the same decision JSON."""
    CODEX = {"session_id": "cx", "cwd": "/home/g/hub", "model": "gpt", "permission_mode": "default",
             "turn_id": "t1", "transcript_path": None}

    def test_the_same_adapter_tags_codex_events(self):
        e = hook.to_event({**self.CODEX, "hook_event_name": "PermissionRequest", "tool_name": "Bash",
                           "tool_input": {"command": "git push"}}, pid=3, agent="codex")
        self.assertEqual((e["agent"], e["session"], e["event"], e["summary"]), ("codex", "cx", "permission_request", "git push"))

    def test_the_codex_shim_answers_through_the_island(self):
        import os, subprocess, sys, tempfile, threading, socket
        shim = HOOK.parents[1] / "codex" / "hook.py"
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "XDG_RUNTIME_DIR": tmp}
            req = json.dumps({**self.CODEX, "hook_event_name": "PermissionRequest", "tool_name": "Bash", "tool_input": {"command": "ls"}})
            no_island = subprocess.run([sys.executable, str(shim)], input=req, capture_output=True, text=True, env=env, timeout=10)
            self.assertEqual((no_island.returncode, no_island.stdout), (0, ""), "no island: Codex asks on its own")

            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            server.bind(os.path.join(tmp, "rice-island.sock"))
            server.listen(1)
            seen = []

            def island():
                conn, _ = server.accept()
                with conn:
                    event = json.loads(conn.makefile().readline())
                    seen.append(event)
                    conn.sendall(json.dumps({"request_id": event["request_id"], "decision": "deny"}).encode() + b"\n")

            threading.Thread(target=island, daemon=True).start()
            answered = subprocess.run([sys.executable, str(shim)], input=req, capture_output=True, text=True, env=env, timeout=10)
            server.close()
            self.assertEqual(seen[0]["agent"], "codex")
            self.assertEqual(json.loads(answered.stdout)["hookSpecificOutput"]["decision"]["behavior"], "deny")


if __name__ == "__main__":
    unittest.main()


class Bots(unittest.TestCase):
    """Com RICE_BOT no ambiente, o hook sabe que é um bot do rice."""

    def env(self, tmp):
        return {"RICE_BOT": "gepeto", "RICE_BOT_DECISIONS": str(Path(tmp) / "d" / "gepeto-1.decisions.jsonl")}

    def test_a_bot_event_carries_the_bot_id(self):
        fake = FakeEmitter()
        hook.handle(json.dumps(payload("PreToolUse", tool_name="Read", tool_input={"file_path": "a.py"})), 7, fake,
                    env={"RICE_BOT": "claudio"})
        hook.handle(json.dumps(payload("Stop")), 7, fake, env={})
        self.assertEqual(fake.emitted[0]["bot"], "claudio")
        self.assertNotIn("bot", fake.emitted[1])

    def test_a_terminal_left_open_by_a_finished_bot_is_not_that_bot(self):
        import os, subprocess
        from unittest import mock
        done = subprocess.Popen(["true"])
        done.wait()
        for runner, bot in ((str(os.getpid()), "maestro"), (str(done.pid), None), (None, None)):
            env = {"RICE_BOT": "maestro", "RICE_PERM_SOCK": "/x", **({"RICE_BOT_RUNNER": runner} if runner else {})}
            fake = FakeEmitter()
            with mock.patch.dict(os.environ, env), mock.patch.object(hook, "_emitter", lambda: fake), \
                    mock.patch("sys.stdin.read", lambda: json.dumps(payload("PreToolUse", tool_name="Read"))), \
                    self.assertRaises(SystemExit):
                hook.run("claude")
            self.assertEqual(fake.emitted[0].get("bot"), bot)

    def test_a_bot_permission_decision_is_logged_for_rice_bot(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            env = self.env(tmp)
            req = json.dumps(payload("PermissionRequest", tool_name="Bash", tool_input={"command": "rm x"}))
            out = hook.handle(req, 7, FakeEmitter("deny"), agent="codex", env=env)
            self.assertEqual(json.loads(out)["hookSpecificOutput"]["decision"]["behavior"], "deny")
            self.assertEqual(hook.handle(req, 7, FakeEmitter("ask"), agent="codex", env=env), "")
            rows = [json.loads(x) for x in Path(env["RICE_BOT_DECISIONS"]).read_text().splitlines()]
            self.assertEqual([(r["bot"], r["tool"], r["summary"], r["decision"]) for r in rows],
                             [("gepeto", "Bash", "rm x", "deny"), ("gepeto", "Bash", "rm x", "ask")])

    def test_a_bot_never_speaks_even_under_the_maestro(self):
        said = []
        stop = json.dumps(payload("Stop", last_assistant_message="oi"))
        hook.handle(stop, 7, FakeEmitter(), env={"RICE_BOT": "claudio", "RICE_MAESTRO": "1"}, speak=said.append)
        self.assertEqual(said, [])
        hook.handle(stop, 7, FakeEmitter(), env={"RICE_MAESTRO": "1"}, speak=said.append)
        self.assertEqual(said, ["oi"])

    def test_a_claude_bot_permission_is_left_to_the_rice_bot_tool(self):
        fake = FakeEmitter("allow")
        req = json.dumps(payload("PermissionRequest", tool_name="Bash", tool_input={"command": "rm x"}))
        self.assertEqual(hook.handle(req, 7, fake, env={"RICE_BOT": "claudio"}), "")
        self.assertEqual((fake.emitted, fake.requested), ([], []))
