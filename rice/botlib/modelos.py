"""Os modelos de cada agente, lidos sempre da fonte, para o chat da ilha.

Claude: o catálogo que o próprio Claude Code baixa e guarda em ~/.claude/cache/model-catalog
(o mais novo, se houver mais de uma conta). Codex: `codex debug models`, só os que o seletor
dele mostra. Antigravity: `agy models`, e o esforço de `agy --help`. OpenCode: `opencode models`.
Copilot: só "auto" (veja from_copilot).
Cada modelo: {"id", "name", "efforts"}; efforts vazio quando o agente não tem esforço.
Nada aqui levanta erro: uma fonte que não responde vira lista vazia.
"""
import json
import re
import subprocess
from pathlib import Path

CLAUDE_CATALOG = Path.home() / ".claude" / "cache" / "model-catalog"


def _json(text):
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        return None


def from_claude_catalog(text):
    data = _json(text)
    try:
        models = data["catalog"]["config"]["models"]
    except (TypeError, KeyError):
        return []
    out = []
    for m in models:
        if not isinstance(m, dict) or not m.get("id"):
            continue
        thinking = m.get("thinking") or {}
        efforts = [o["id"] for o in thinking.get("effort_options") or [] if isinstance(o, dict) and o.get("id")]
        out.append({"id": m["id"], "name": m.get("name") or m["id"], "efforts": efforts})
    return out


def claude(folder=CLAUDE_CATALOG):
    files = sorted((p for p in Path(folder).glob("*-cc.json")), key=lambda p: p.stat().st_mtime) if Path(folder).is_dir() else []
    return from_claude_catalog(files[-1].read_text()) if files else []


def from_codex(text):
    data = _json(text)
    models = data.get("models") if isinstance(data, dict) else None
    out = []
    for m in models or []:
        if isinstance(m, dict) and m.get("slug") and m.get("visibility") == "list":
            levels = [r.get("effort") for r in m.get("supported_reasoning_levels") or [] if isinstance(r, dict)]
            out.append({"id": m["slug"], "name": m.get("display_name") or m["slug"], "efforts": [e for e in levels if e]})
    return out


def agy_efforts(help_text):
    found = re.search(r"--effort\b.*?\(([a-z|]+)\)", help_text or "")
    return found.group(1).split("|") if found else []


def from_agy(text, efforts):
    out = []
    for line in (text or "").splitlines():
        parts = line.split("\t")
        if len(parts) == 2 and parts[0].strip() and " " not in parts[0].strip():
            out.append({"id": parts[0].strip(), "name": parts[1].strip(), "efforts": list(efforts)})
    return out


def from_opencode(text):
    if (text or "").lstrip().startswith(("{", "[")):
        return []
    return [{"id": line.strip(), "name": line.strip(), "efforts": []}
            for line in (text or "").splitlines() if "/" in line and " " not in line.strip()]


def from_copilot():
    # shortcut: só "auto" (que recusa esforço); a lista real vem só pelo /model ou pelo ACP, que deixa uma
    # sessão vazia no histórico do usuário a cada consulta. Trocar quando o Copilot tiver um `models` sem sessão.
    return [{"id": "auto", "name": "Auto", "efforts": []}]


def _run(argv):
    try:
        out = subprocess.run(argv, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        return out.stdout or out.stderr  # `agy --help` escreve no stderr
    except (OSError, subprocess.SubprocessError):
        return ""


def for_agent(agent):
    if agent == "claude":
        return claude()
    if agent == "codex":
        return from_codex(_run(["codex", "debug", "models"]))
    if agent == "agy":
        return from_agy(_run(["agy", "models"]), agy_efforts(_run(["agy", "--help"])))
    if agent == "opencode":
        return from_opencode(_run(["opencode", "models"]))
    if agent == "copilot":
        return from_copilot()
    return []
