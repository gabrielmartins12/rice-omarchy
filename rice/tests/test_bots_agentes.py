"""Os agentes: um arquivo por CLI, no mesmo molde (build, new_session_id, parse)."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RICE))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import isolado  # noqa: E402,F401
from botlib.agentes import agy, claude, codex, copilot, for_agent, opencode  # noqa: E402
from botlib.agentes.base import PERM_TOOL, Reply, login_problem  # noqa: E402
from botlib.equipe import find_bot, load_team  # noqa: E402

FIX = RICE / "tests" / "fixtures" / "bots"
team = load_team()
claudio, eugenio, gepeto, otavio = (find_bot(team, i) for i in ("claudio", "eugenio", "gepeto", "otavio"))


def fx(name):
    return (FIX / name).read_text()


class Build(unittest.TestCase):
    def test_a_claude_reviewer_only_reads(self):
        argv, _ = claude.build(claudio, "revise", "ler", "S", False, "/w")
        self.assertFalse(any(a.startswith("Bash") for a in argv))
        self.assertNotIn("acceptEdits", argv)
        allowed = argv[argv.index("--allowedTools") + 1:argv.index("--")]
        self.assertEqual(allowed, ["Read", "Glob", "Grep"])
        self.assertEqual(argv[-2:], ["--", "revise"])
        self.assertIn("--strict-mcp-config", argv)
        self.assertEqual(argv[argv.index("--permission-prompt-tool") + 1], PERM_TOOL)
        mcp = json.loads(argv[argv.index("--mcp-config") + 1])
        self.assertEqual(mcp["mcpServers"]["rice-perm"]["args"], ["--permissao"])

    def test_claude_commands_are_allowed_one_by_one(self):
        argv, _ = claude.build(claudio, "x", "editar+comandos", "S", False, "/w")
        self.assertIn("Bash(python3 -m pytest:*)", argv)
        self.assertIn("Bash(npm test)", argv)
        self.assertNotIn("Bash", argv)
        allowed = argv[argv.index("--allowedTools") + 1:argv.index("--")]
        for tool in ("Read", "Glob", "Grep", "Edit", "Write"):
            self.assertIn(tool, allowed)
        self.assertTrue(all(a in ("Read", "Glob", "Grep", "Edit", "Write") or a.startswith("Bash(") for a in allowed), allowed)
        # com comandos liberados o Claude decide sozinho e só pergunta o que for arriscado
        self.assertEqual(argv[argv.index("--permission-mode") + 1], "auto")
        editar, _ = claude.build(claudio, "x", "editar", "S", False, "/w")
        self.assertEqual(editar[editar.index("--permission-mode") + 1], "acceptEdits")

    def test_a_claude_that_only_edits_is_not_given_the_whole_disk(self):
        # Edit e Write soltos valem no disco inteiro; acceptEdits já cobre a pasta do trabalho e o resto vai à ilha
        for resume in (False, True):
            argv, _ = claude.build({**claudio, "files": ["/home/u/foto.png"]}, "x", "editar", "S", resume, "/w")
            self.assertEqual(argv[argv.index("--allowedTools") + 1:argv.index("--")], ["Read", "Glob", "Grep"])
            self.assertIn("Write", argv[argv.index("--tools") + 1].split(","))
            # a pasta de um anexo viraria pasta de trabalho, com as edições aceitas; ler o anexo não precisa dela
            self.assertNotIn("--add-dir", argv)

    def test_a_new_task_uses_our_id_and_a_message_resumes_it(self):
        new, _ = claude.build(claudio, "x", "ler", "S", False, "/w")
        again, _ = claude.build(claudio, "x", "ler", "S", True, "/w")
        self.assertEqual(new[new.index("--session-id") + 1], "S")
        self.assertEqual(again[again.index("--resume") + 1], "S")
        self.assertNotIn("--session", opencode.build(otavio, "x", "ler", "", False, "/w")[0])
        oc, _ = opencode.build(otavio, "x", "ler", "ses_1", True, "/w")
        self.assertEqual(oc[oc.index("--session") + 1], "ses_1")
        ag, _ = agy.build(eugenio, "x", "ler", "c1", True, "/w")
        self.assertEqual(ag[ag.index("--conversation") + 1], "c1")
        self.assertEqual(codex.build(gepeto, "x", "ler", "t1", True, "/w")[0][:4], ["codex", "exec", "resume", "t1"])

    def test_the_task_text_is_one_argument_never_shell(self):
        for evil in ('oi; rm -rf ~ $(whoami) `id`', "--dangerously-skip-permissions"):
            for bot in team:
                argv, env = for_agent(bot["agent"]).build(bot, evil, "ler", "S", False, "/w")
                self.assertEqual(argv.count(evil), 1, bot["id"])
                self.assertEqual(argv[-1], evil, bot["id"])
                self.assertIn(argv[-2], ("--", "-p"), bot["id"])
                self.assertTrue(all(isinstance(a, str) for a in argv))

    def test_only_the_maestro_bot_gets_the_tools_to_give_tasks(self):
        maestro = find_bot(team, "maestro")
        argv, _ = claude.build(maestro, "reja", "ler", "S", False, "/w")
        mcp = json.loads(argv[argv.index("--mcp-config") + 1])
        self.assertEqual(mcp["mcpServers"]["rice-bots"]["args"], [])
        self.assertIn("mcp__rice-bots", argv[argv.index("--allowedTools"):])
        self.assertEqual(argv[argv.index("--model") + 1], "claude-opus-5-5")
        self.assertIn("espere", argv[argv.index("--append-system-prompt") + 1])
        self.assertEqual(argv[-2:], ["--", "reja"])
        argv, _ = claude.build(claudio, "x", "editar+comandos", "S", False, "/w")
        self.assertNotIn("rice-bots", json.loads(argv[argv.index("--mcp-config") + 1])["mcpServers"])
        self.assertNotIn("mcp__rice-bots", argv)
        self.assertNotIn("--append-system-prompt", argv)

    def test_a_codex_bot_never_loads_the_maestro_tools(self):
        argv = codex.build(gepeto, "x", "ler", "", False, "/w")[0]
        self.assertIn("mcp_servers.rice-bots.enabled=false", argv)
        self.assertEqual(argv[argv.index("-s") + 1], "read-only")

    def test_codex_only_leaves_the_sandbox_with_commands_new_or_resumed(self):
        for profile, level in (("ler", "read-only"), ("editar", "workspace-write"), ("editar+comandos", "danger-full-access")):
            argv = codex.build(gepeto, "x", profile, "", False, "/w")[0]
            self.assertEqual(argv[argv.index("-s") + 1], level, profile)
            # `codex exec resume` rejects -C and -s with exit code 2: the level goes as config
            resumed = codex.build(gepeto, "x", profile, "t1", True, "/w")[0]
            self.assertEqual(resumed[:4], ["codex", "exec", "resume", "t1"])
            self.assertNotIn("-C", resumed)
            self.assertNotIn("-s", resumed)
            self.assertIn(f'sandbox_mode="{level}"', resumed)
            self.assertEqual(resumed[resumed.index(f'sandbox_mode="{level}"') - 1], "-c")
            self.assertIn("mcp_servers.rice-bots.enabled=false", resumed)
            # sem isto, `approvals_reviewer="auto_review"` do dono deixaria o bot sair do sandbox
            for args in (argv, resumed):
                # o `command` antes do `enabled=false`: sem registro nenhum, o Codex recusa a configuração
                at = args.index('mcp_servers.rice-bots.command="true"')
                self.assertEqual((args[at - 1], args[at + 1:at + 3]), ("-c", ["-c", "mcp_servers.rice-bots.enabled=false"]))
                self.assertEqual(args[args.index('approval_policy="never"') - 1], "-c", profile)

    def test_agy_profiles_map_to_modes_and_an_allow_list(self):
        ler, _ = agy.build(eugenio, "x", "ler", "", False, "/w")
        self.assertEqual(ler[ler.index("--mode") + 1], "plan")
        ler_allow = json.loads(ler[ler.index("--settings") + 1])["permissions"]["allow"]
        self.assertEqual(ler_allow, ["read_file(/)"])
        cmd, _ = agy.build(eugenio, "x", "editar+comandos", "", False, "/w")
        self.assertEqual(cmd[cmd.index("--mode") + 1], "auto")  # sem a lista curta: comando fora dela era negado na hora
        allow = json.loads(cmd[cmd.index("--settings") + 1])["permissions"]["allow"]
        self.assertIn("read_file(/)", allow)
        self.assertIn("write_file(/)", allow)
        self.assertIn("command(python3 -m unittest)", allow)

    def test_opencode_runs_free_with_commands_and_isolated_below_that(self):
        argv, env = opencode.build(otavio, "x", "editar+comandos", "", False, "/w")
        # pelo serviço de fundo: é onde o modelo "auto" existe; nada fica esperando resposta
        self.assertNotIn("--standalone", argv)
        self.assertIn("--auto", argv)
        self.assertEqual(json.loads(env["OPENCODE_CONFIG_CONTENT"])["permission"], {"read": "allow", "edit": "allow", "bash": "allow"})
        argv, env = opencode.build(otavio, "x", "ler", "", False, "/w")
        self.assertIn("--standalone", argv)
        self.assertNotIn("--auto", argv)
        self.assertEqual(json.loads(env["OPENCODE_CONFIG_CONTENT"])["permission"], {"read": "allow", "edit": "ask", "bash": "ask"})

    def test_copilot_profiles_become_tool_rules_and_it_never_asks(self):
        bot = {"id": "c", "commands": ["python3 -m unittest"], "model": "auto", "effort": "high", "files": ["/a/b.png"]}
        ler, env = copilot.build(bot, "--oi", "ler", "S", False, "/w")
        self.assertEqual(env, {})
        self.assertEqual(ler[ler.index("-p") + 1], "--oi")  # o texto é o valor de -p, nunca uma opção
        for flag in ("--no-ask-user", "--no-auto-update"):
            self.assertIn(flag, ler)
        self.assertEqual(ler[ler.index("--output-format") + 1], "json")
        self.assertEqual(ler[ler.index("--session-id") + 1], "S")
        self.assertIn("--deny-tool=shell", ler)
        self.assertIn("--deny-tool=write", ler)
        self.assertFalse([a for a in ler if a.startswith("--allow-tool")])
        self.assertEqual((ler[ler.index("--model") + 1], ler[ler.index("--reasoning-effort") + 1]), ("auto", "high"))
        self.assertEqual(ler[ler.index("--add-dir") + 1], "/a")
        edit, _ = copilot.build(bot, "x", "editar", "S", True, "/w")
        self.assertEqual(edit[edit.index("--session-id") + 1], "S")  # o mesmo id retoma a conversa
        self.assertIn("--allow-tool=write", edit)
        self.assertIn("--deny-tool=shell", edit)
        cmd, _ = copilot.build(bot, "x", "editar+comandos", "S", False, "/w")
        self.assertIn("--allow-tool=write", cmd)
        self.assertIn("--allow-tool=shell(python3 -m unittest:*)", cmd)
        self.assertNotIn("--deny-tool=shell", cmd)

    def test_an_agent_error_is_told_as_it_is(self):
        quota = json.dumps({"conversation_id": "c", "status": "ERROR", "response": "", "error": "Individual quota reached."})
        self.assertEqual(agy.parse(quota).error, "Individual quota reached.")
        model = json.dumps({"type": "error", "sessionID": "ses_1", "error": {"type": "provider.no-route", "message": "Model unavailable: x/auto"}})
        self.assertEqual(opencode.parse(model).error, "Model unavailable: x/auto")
        self.assertEqual(claude.parse('{"result":"ok","session_id":"S"}').error, "")


class Choice(unittest.TestCase):
    """O que o dono escolhe no chat para uma mensagem: modelo, esforço, modo e arquivos."""

    def test_claude_takes_the_effort_the_files_folder_and_plans_when_only_reading(self):
        bot = {**claudio, "model": "opus", "effort": "high", "files": ["/tmp/a/foto.png", "/tmp/a/b.pdf"]}
        argv, _ = claude.build(bot, "x", "ler", "S", False, "/w")
        self.assertEqual(argv[argv.index("--model") + 1], "opus")
        self.assertEqual(argv[argv.index("--effort") + 1], "high")
        self.assertEqual(argv[argv.index("--add-dir") + 1], "/tmp/a")
        self.assertEqual(argv.count("--add-dir"), 1)
        self.assertEqual(argv[argv.index("--permission-mode") + 1], "plan")
        self.assertEqual(argv[-2:], ["--", "x"])

    def test_without_a_choice_nothing_new_shows_up(self):
        argv, _ = claude.build(claudio, "x", "editar", "S", False, "/w")
        self.assertNotIn("--effort", argv)
        self.assertNotIn("--add-dir", argv)

    def test_agy_codex_and_opencode_take_what_each_understands(self):
        ag, _ = agy.build({**eugenio, "effort": "low"}, "x", "editar+comandos", "", False, "/w")
        self.assertEqual(ag[ag.index("--effort") + 1], "low")
        cx, _ = codex.build({**gepeto, "effort": "high", "files": ["/tmp/a/foto.png", "/tmp/a/b.pdf"]}, "x", "editar", "", False, "/w")
        self.assertIn("model_reasoning_effort=high", cx)
        self.assertEqual(cx[cx.index("-i") + 1], "/tmp/a/foto.png")
        self.assertEqual(cx.count("-i"), 1)  # só imagem vai como imagem; o resto o agente lê pelo caminho
        self.assertEqual(cx[-2:], ["--", "x"])
        oc, _ = opencode.build({**otavio, "effort": "high", "files": ["/tmp/a/b.pdf"]}, "x", "editar", "", False, "/w")
        self.assertEqual(oc[oc.index("-f") + 1], "/tmp/a/b.pdf")
        self.assertNotIn("high", " ".join(oc))  # o OpenCode não tem esforço geral: fica de fora


class Lean(unittest.TestCase):
    """Um bot Claude não carrega os plugins, skills e hooks do Claude do dono: só o hook do rice."""

    def test_claude_runs_without_the_owners_plugins_but_keeps_the_rice_hook(self):
        argv, _ = claude.build(claudio, "x", "editar+comandos", "S", False, "/w")
        self.assertEqual(argv[argv.index("--setting-sources") + 1], "")
        self.assertIn("--disable-slash-commands", argv)
        tools = argv[argv.index("--tools") + 1].split(",")
        self.assertIn("Bash", tools)
        self.assertNotIn("Agent", tools)
        hooks = json.loads(argv[argv.index("--settings") + 1])["hooks"]
        for event in ("SessionStart", "PreToolUse", "PostToolUse", "Stop"):
            self.assertIn("rice/adapters/claude/hook.py", hooks[event][0]["hooks"][0]["command"])

    def test_the_hook_command_survives_a_clone_folder_with_spaces(self):
        code = "import json, sys; sys.path.insert(0, sys.argv[1]); from botlib.agentes import claude; print(claude.HOOK['hooks'][0]['command'])"
        with tempfile.TemporaryDirectory() as tmp:
            rice = Path(tmp) / "com espaco; $(x)" / "rice"
            (rice / "adapters" / "claude").mkdir(parents=True)
            shutil.copytree(RICE / "botlib", rice / "botlib", ignore=shutil.ignore_patterns("__pycache__"))
            (rice / "adapters" / "claude" / "hook.py").write_text("print('ok')")
            command = subprocess.run([sys.executable, "-c", code, str(rice)], capture_output=True, text=True, check=True).stdout
            self.assertEqual(subprocess.run(["sh", "-c", command], capture_output=True, text=True).stdout, "ok\n")

    def test_a_reader_gets_no_tool_to_edit_or_run(self):
        argv, _ = claude.build(claudio, "x", "ler", "S", False, "/w")
        tools = argv[argv.index("--tools") + 1].split(",")
        for tool in ("Edit", "Write", "Bash"):
            self.assertNotIn(tool, tools)


class Parse(unittest.TestCase):
    def test_parse_reads_text_session_and_denials_per_agent(self):
        self.assertEqual(claude.parse('{"result":"ok","session_id":"S","permission_denials":[{"tool_name":"Bash"}]}'),
                         Reply("ok", "S", ["Bash"]))
        self.assertEqual(claude.parse(fx("claude-perm-deny.txt")).denials, ["Bash"])
        self.assertEqual(agy.parse(fx("agy-ler.txt")), Reply("linha a", "00000000-0000-4000-8000-000000000004", []))
        self.assertEqual(agy.parse(fx("agy-comando.txt")).denials, ["Bash"])
        self.assertEqual(agy.parse(fx("agy-comando-curinga.txt")).denials, ["Bash"])  # command(python3*) não casa
        r = opencode.parse(fx("opencode-ler.txt"))
        self.assertEqual((r.text, r.session, r.denials), ("linha a", "ses_00000000000000000000000003", []))
        self.assertEqual(opencode.parse(fx("opencode-editar.txt")).text, "Adicionada a linha `linha b` ao fim de `a.txt`.")
        self.assertEqual(opencode.parse(fx("opencode-comando-ask.txt")).denials, ["shell"])
        events = "\n".join(json.dumps(e) for e in (
            {"type": "thread.started", "thread_id": "t9"},
            {"type": "item.completed", "item": {"type": "agent_message", "text": "pronto"}}))
        self.assertEqual(codex.parse(events), Reply("pronto", "t9", []))
        self.assertEqual(copilot.parse(fx("copilot-ok.txt")), Reply("ok", "00000000-0000-4000-8000-000000000011", []))
        r = copilot.parse(fx("copilot-ler.txt"))
        self.assertEqual(r.denials, ["apply_patch", "bash"])
        self.assertTrue(r.text.startswith("Não consegui criar os arquivos"))
        bad = json.dumps({"type": "session.error", "data": {"message": "Execution failed: Model \"x\" is not available."}})
        self.assertEqual(copilot.parse(bad).error, 'Execution failed: Model "x" is not available.')

    def test_garbage_output_never_raises(self):
        for name in ("claude", "codex", "agy", "opencode", "copilot"):
            self.assertIsInstance(for_agent(name).parse("não é json\n{quebrado"), Reply)

    def test_the_agy_login_prompt_is_a_failure(self):
        self.assertTrue(login_problem("Waiting for authentication (timeout 60s)..."))
        self.assertTrue(login_problem("Invalid API key · Please run /login"))
        self.assertFalse(login_problem("Revisei: falta tratar texto vazio."))

    def test_every_agent_follows_the_mold(self):
        for name in ("claude", "codex", "agy", "opencode", "copilot"):
            self.assertTrue(all(callable(getattr(for_agent(name), f)) for f in ("build", "new_session_id", "parse")))
        self.assertEqual(len(claude.new_session_id()), 36)
        self.assertEqual(len(copilot.new_session_id()), 36)  # o Copilot aceita o nosso id (--session-id)
        self.assertEqual((agy.new_session_id(), opencode.new_session_id(), codex.new_session_id()), ("", "", ""))
        with self.assertRaises(ValueError):
            for_agent("gpt")
        from botlib import agentes, equipe
        self.assertEqual(equipe.AGENTS, agentes.NAMES)  # todo agente com adaptador pode virar bot


if __name__ == "__main__":
    unittest.main()
