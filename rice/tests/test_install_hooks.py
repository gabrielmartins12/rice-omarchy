"""install_hooks: add the island's hooks to Claude's settings.json or Codex's hooks.json, touching nothing else."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import install_hooks as inst  # noqa: E402

CMD = inst.AGENTS["claude"]["command"]
EVENTS = ["SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse",
          "PermissionRequest", "Notification", "Stop", "SessionEnd"]


def ours(settings, event):
    return [h for e in settings["hooks"].get(event, []) for h in e["hooks"] if h.get("command") == CMD]


class Install(unittest.TestCase):
    def test_adds_one_hook_per_event(self):
        merged = inst.merge("claude", {})
        for event in EVENTS:
            self.assertEqual(len(ours(merged, event)), 1, event)

    def test_permission_waits_long_and_the_rest_do_not_block(self):
        merged = inst.merge("claude", {})
        self.assertGreaterEqual(ours(merged, "PermissionRequest")[0]["timeout"], 600)
        self.assertNotIn("async", ours(merged, "PermissionRequest")[0])
        for event in set(EVENTS) - {"PermissionRequest"}:
            self.assertIs(ours(merged, event)[0]["async"], True, event)

    def test_keeps_other_settings_and_other_hooks(self):
        plugin = {"matcher": "Bash", "hooks": [{"type": "command", "command": "plugin-guard"}]}
        before = {"model": "opus", "hooks": {"PreToolUse": [plugin]}}
        merged = inst.merge("claude", json.loads(json.dumps(before)))
        self.assertEqual(merged["model"], "opus")
        self.assertIn(plugin, merged["hooks"]["PreToolUse"])
        self.assertEqual(len(ours(merged, "PreToolUse")), 1)

    def test_running_twice_changes_nothing(self):
        once = inst.merge("claude", {})
        self.assertEqual(inst.merge("claude", json.loads(json.dumps(once))), once)

    def test_main_backs_up_then_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            path.write_text('{"theme": "dark"}')
            inst.main("claude", path)
            backups = list(Path(tmp).glob("settings.json.bak.*"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(json.loads(backups[0].read_text()), {"theme": "dark"})
            written = json.loads(path.read_text())
            self.assertEqual(written["theme"], "dark")
            self.assertEqual(len(ours(written, "Stop")), 1)

    def test_main_refuses_a_broken_settings_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            path.write_text("{not json")
            with self.assertRaises(SystemExit):
                inst.main("claude", path)
            self.assertEqual(path.read_text(), "{not json")

    def test_main_keeps_a_symlink_and_the_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            real, link = Path(tmp) / "dotfiles.json", Path(tmp) / "settings.json"
            real.write_text('{"theme": "dark"}')
            real.chmod(0o600)
            link.symlink_to(real)
            inst.main("claude", link)
            self.assertTrue(link.is_symlink())
            self.assertEqual(len(ours(json.loads(real.read_text()), "Stop")), 1)
            self.assertEqual(real.stat().st_mode & 0o777, 0o600)

    def test_main_without_a_change_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sub" / "settings.json"
            inst.main("claude", path, remove=True)
            self.assertFalse(path.parent.exists())
            inst.main("claude", path)
            inst.main("claude", path)
            self.assertEqual([p.name for p in path.parent.iterdir()], ["settings.json"])


class Codex(unittest.TestCase):
    CMD = inst.AGENTS["codex"]["command"]
    EVENTS = ["SessionStart", "UserPromptSubmit", "PreToolUse", "PermissionRequest", "PostToolUse", "Stop", "SessionEnd"]

    def mine(self, merged, event):
        return [h for e in merged["hooks"].get(event, []) for h in e["hooks"] if h.get("command") == self.CMD]

    def test_codex_gets_its_own_events_and_command(self):
        merged = inst.merge("codex", {})
        self.assertEqual(sorted(merged["hooks"]), sorted(self.EVENTS))
        self.assertIn("codex", self.CMD)
        for event in self.EVENTS:
            self.assertEqual(len(self.mine(merged, event)), 1, event)

    def test_codex_session_end_stays_under_its_3_second_cap(self):
        self.assertLessEqual(self.mine(inst.merge("codex", {}), "SessionEnd")[0]["timeout"], 3)


class Agy(unittest.TestCase):
    """agy reads ~/.gemini/config/hooks.json: named hook groups, each with its events."""

    def test_agy_gets_one_named_group_with_its_events(self):
        other = {"safety-gate": {"enabled": True, "PreToolUse": [{"matcher": "run_command", "hooks": [{"command": "gate"}]}]}}
        merged = inst.merge("agy", json.loads(json.dumps(other)))
        self.assertEqual(merged["safety-gate"], other["safety-gate"])
        group = merged["rice-island"]
        self.assertIs(group["enabled"], True)
        self.assertEqual(group["PreToolUse"][0]["matcher"], "*")
        self.assertIn("agy", group["PreToolUse"][0]["hooks"][0]["command"])
        for event in ("SessionStart", "PreInvocation", "Stop"):
            self.assertIn("agy", group[event][0]["command"], event)
        self.assertNotIn("hooks", merged)

    def test_agy_install_is_idempotent_and_removable(self):
        once = inst.merge("agy", {})
        self.assertEqual(inst.merge("agy", json.loads(json.dumps(once))), once)
        self.assertEqual(inst.unmerge(json.loads(json.dumps(once))), {})


class Upgrade(unittest.TestCase):
    def test_an_older_island_entry_is_replaced_not_duplicated(self):
        old = {"hooks": [{"type": "command", "command": "python3 /old/place/rice/adapters/claude/hook.py", "timeout": 5}]}
        merged = inst.merge("claude", {"hooks": {"Stop": [old]}})
        self.assertNotIn(old, merged["hooks"]["Stop"])
        self.assertEqual(len(ours(merged, "Stop")), 1)


if __name__ == "__main__":
    unittest.main()
