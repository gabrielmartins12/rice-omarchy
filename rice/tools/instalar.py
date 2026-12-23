#!/usr/bin/env python3
"""As edições delicadas do install.sh em arquivos que são do usuário.

  instalar.py hypr-put <arquivo> <corpo>    põe ou troca o bloco do rice
  instalar.py hypr-drop <arquivo>           tira o bloco
  instalar.py hypr-legacy <arquivo>         tira as linhas do rice postas à mão, sem marcador
  instalar.py entry-set <shell.json> <id> <chave> <json>
  instalar.py entry-get <shell.json> <id>   imprime a entrada; sai com 3 se não houver
  instalar.py codex-add <config.toml> <mcp> <notify...>
  instalar.py codex-remove <config.toml>

Só grava se o texto mudou, depois de copiar o arquivo para arquivo.bak.<hora>.
Na dúvida (marcador sem par, arquivo que não dá para ler) não grava nada.
Só hypr-put e codex-add criam o arquivo que falta; entry-set exige que exista.
O shell.json sai no formato do próprio Omarchy, que o regrava a cada mudança
(2 espaços e quebra no fim); chave repetida ou número que mudaria abortam.
"""
import copy
import json
import os
import re
import stat
import sys
import tempfile
import time
import tomllib
from decimal import Decimal
from functools import partial
from pathlib import Path

MARK_START = "-- >>> rice-omarchy"
MARK_END = "-- <<< rice-omarchy"

# O que foi posto à mão antes dos marcadores; é história, não acompanha hypr/*.lua.
LEGACY_BINDS = {  # linha da bind: o comentário que vinha logo acima
    'o.bind("SUPER + GRAVE", "Visão geral das janelas", "omarchy-shell rice.overview toggle")':
        "-- rice: Mission Control (also on DP-1's top-left hot corner).",
    'o.bind("SUPER + ALT + M", "Falar com o Maestro", os.getenv("HOME") .. "/.config/omarchy/rice/bin/rice-maestro falar")':
        "-- rice: fala com o Maestro (grava; de novo, para; o texto vai sozinho quando o superwhisper cola).",
}
# nan e inf viram texto, senão nan != nan reprova um arquivo que não mudou.
_loads = partial(tomllib.loads, parse_float=str)
LEGACY_MOTION = """\
-- Mac-style motion: windows grow in on a spring with no bounce, close quickly,
-- and workspaces slide sideways like macOS Spaces. Overrides Omarchy's defaults.
hl.curve("macSpring", { type = "spring", mass = 1, stiffness = 320, dampening = 34 })
hl.curve("macOut", { type = "bezier", points = { { 0.32, 0.72 }, { 0, 1 } } })
hl.curve("macClose", { type = "bezier", points = { { 0.4, 0 }, { 1, 1 } } })

hl.animation({ leaf = "windows", enabled = true, speed = 4, spring = "macSpring" })
hl.animation({ leaf = "windowsIn", enabled = true, speed = 4, spring = "macSpring", style = "popin 85%" })
hl.animation({ leaf = "windowsOut", enabled = true, speed = 1.8, bezier = "macClose", style = "popin 85%" })
hl.animation({ leaf = "windowsMove", enabled = true, speed = 4, spring = "macSpring" })
hl.animation({ leaf = "layersIn", enabled = true, speed = 3, bezier = "macOut", style = "popin 95%" })
hl.animation({ leaf = "workspaces", enabled = true, speed = 4.5, bezier = "macOut", style = "slide" })
hl.animation({ leaf = "specialWorkspace", enabled = true, speed = 4, bezier = "macOut", style = "slidevert" })
""".splitlines()


# --- trechos de texto ---------------------------------------------------------

def _lines(text: str) -> list[str]:
    """Linhas com a quebra junto, partidas só em \\n (splitlines parte também em U+2028, \\x0c...)."""
    return re.findall(r"[^\n]*\n|[^\n]+", text)


def _eol(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


def _swap(lines: list[str], start: int, end: int, line: str) -> str:
    """Troca lines[start:end] por uma linha, com a mesma quebra no fim."""
    last = lines[end - 1]
    return "".join(lines[:start]) + line + last[len(last.rstrip("\r\n")):] + "".join(lines[end:])


def _append(text: str, body: list[str], blank: bool = True) -> str:
    """Acrescenta linhas no fim. O resultado só termina em quebra se o original terminava (ou era vazio)."""
    eol = _eol(text)
    block = eol.join(body)
    if not text:
        return block + eol
    gap = eol if blank else ""
    return text + gap + block + eol if text.endswith("\n") else text + eol + gap + block


def _cut(lines: list[str], start: int, end: int, blank: bool = True) -> str:
    """Desfaz o _append: tira lines[start:end], a linha em branco antes e a quebra que foi posta."""
    head, gone, tail = lines[:start], lines[start:end], lines[end:]
    added = None
    if blank and head and head[-1] in ("\n", "\r\n"):
        added = head.pop()
    if head and not tail and not gone[-1].endswith("\n"):
        # só a quebra que foi posta: um \r que já estava no fim fica
        head[-1] = head[-1].removesuffix(added or ("\r\n" if head[-1].endswith("\r\n") else "\n"))
    return "".join(head + tail)


# --- blocos do Hyprland -------------------------------------------------------

def _block(lines: list[str]) -> tuple[int, int] | None:
    """(início, fim exclusivo) do bloco marcado; marcador sem par, trocado ou repetido é erro."""
    starts = [i for i, l in enumerate(lines) if l.strip() == MARK_START]
    ends = [i for i, l in enumerate(lines) if l.strip() == MARK_END]
    if not starts and not ends:
        return None
    if len(starts) != 1 or len(ends) != 1 or ends[0] < starts[0]:
        raise ValueError(f"marcadores '{MARK_START}' / '{MARK_END}' sem par ou repetidos; arrume o arquivo")
    return starts[0], ends[0] + 1


def _ends_in_return(text: str) -> bool:
    """Se o Lua acaba num return de fora de tudo: nada pode vir depois dele."""
    code = re.sub(r"--\[(=*)\[.*?\]\1\]", "", text, flags=re.S)
    code = [l for l in code.split("\n") if l.strip() and not l.lstrip().startswith("--")]
    # shortcut: julga pela indentação (return na coluna 0, depois só linhas recuadas ou fechando);
    # se um dia enganar, conferir o resultado com `luac -p`.
    for line in reversed(code):
        if re.match(r"return\b", line):
            return True
        if not line.startswith((" ", "\t", "}", ")")):
            break
    return False


def put_block(text: str, body: str) -> str:
    lines = _lines(text)
    block = [MARK_START, *(l.rstrip("\r\n") for l in _lines(body)), MARK_END]
    found = _block(lines)
    if not found:
        if _ends_in_return(text):
            raise ValueError("o arquivo acaba num 'return'; o bloco depois dele quebraria o Lua")
        return _append(text, block)
    start, end = found
    eol = "\r\n" if lines[start].endswith("\r\n") else "\n"
    return _swap(lines, start, end, eol.join(block))


def drop_block(text: str) -> str:
    lines = _lines(text)
    found = _block(lines)
    return _cut(lines, *found) if found else text


def _legacy(lines: list[str]) -> list[str]:
    bare = [l.rstrip() for l in lines]
    drop = set()
    for i, line in enumerate(bare):
        # O trecho das animações sai só inteiro: metade dele deixaria curvas sem definição.
        if bare[i:i + len(LEGACY_MOTION)] == LEGACY_MOTION:
            drop.update(range(i, i + len(LEGACY_MOTION)))
        if line in LEGACY_BINDS:
            drop.add(i)
            if i and bare[i - 1] == LEGACY_BINDS[line]:
                drop.add(i - 1)
    return [l for i, l in enumerate(lines) if i not in drop]


def drop_legacy(text: str) -> str:
    lines = _lines(text)
    start, end = _block(lines) or (len(lines), len(lines))
    return "".join(_legacy(lines[:start]) + lines[start:end] + _legacy(lines[end:]))


# --- shell.json ---------------------------------------------------------------

def _lists(config) -> list[list]:
    """As listas de entradas; tipo errado (null incluso) é erro, ausência não."""
    def get(data: dict, key: str, kind: type):
        value = data.get(key, kind())
        if not isinstance(value, kind):
            raise ValueError(f'"{key}" não é {"um objeto" if kind is dict else "uma lista"}')
        return value

    if not isinstance(config, dict):
        raise ValueError("o topo do arquivo não é um objeto")
    layout = get(get(config, "bar", dict), "layout", dict)
    return [get(config, "plugins", list), *(get(layout, section, list) for section in layout)]


def entry_set(config: dict, plugin_id: str, key: str, value) -> dict:
    config = copy.deepcopy(config)
    for entries in _lists(config):
        for i, entry in enumerate(entries):
            if entry == plugin_id:
                entries[i] = {"id": plugin_id, key: value}
            elif isinstance(entry, dict) and entry.get("id") == plugin_id:
                entry[key] = value
    return config


def _unique(pairs: list) -> dict:
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("JSON com chave repetida")
    return data


def _exact(literal: str) -> float:
    number = float(literal)
    if Decimal(repr(number)) != Decimal(literal):
        raise ValueError(f"o número {literal} não sobreviveria à regravação")
    return number


def _json(text: str):
    return json.loads(text, object_pairs_hook=_unique, parse_float=_exact)


# --- config.toml do Codex -----------------------------------------------------

def _statements(lines: list[str]):
    """(início, fim, o que o tomllib lê) de cada comando TOML; strings e listas de várias linhas ficam juntas."""
    start = 0
    for end in range(1, len(lines) + 1):
        try:
            data = _loads("".join(lines[start:end]))
        except tomllib.TOMLDecodeError:
            continue
        yield start, end, data
        start = end


def _is_header(lines: list[str], start: int) -> bool:
    return lines[start].lstrip().startswith("[")


def _ours(notify) -> bool:
    return isinstance(notify, list) and bool(notify) and str(notify[0]).endswith("/rice/bin/rice-maestro")


def _rice_bots(config: dict) -> tuple[object, bool]:
    """(o servidor rice-bots registrado ou None, se é deste rice, mesmo que de outro lugar)."""
    servers = config.get("mcp_servers", {})
    if not isinstance(servers, dict):
        raise ValueError("mcp_servers não é uma tabela")
    server = servers.get("rice-bots")
    command = server.get("command") if isinstance(server, dict) else None
    return server, isinstance(command, str) and command.endswith("/rice/bin/rice-bots-mcp")


def _top_notify(lines: list[str]):
    """(início, fim) do notify de cima (ou None) e a linha onde pôr um novo, antes da primeira tabela."""
    after = 0
    for start, end, data in _statements(lines):
        if _is_header(lines, start):
            break
        if "notify" in data:
            return (start, end), after
        if data:
            after = end
    return None, after


def _rice_tables(lines: list[str]):
    """(início, fim) de cada tabela [mcp_servers.rice-bots...], sem os comentários que sobram no fim."""
    found, inside = [], False
    for start, end, data in _statements(lines):
        if _is_header(lines, start):
            servers = data.get("mcp_servers")
            inside = isinstance(servers, dict) and "rice-bots" in servers
            if inside:
                found.append([start, end])
        elif inside and data:
            found[-1][1] = end
    return found


def _check(text: str, expected: dict) -> str:
    """Só deixa passar o texto que é TOML e difere do original exatamente no que se quis mudar."""
    got = _loads(text)
    for data in (got, expected):
        if data.get("mcp_servers") == {}:
            del data["mcp_servers"]
    if got != expected:
        raise ValueError("não sei editar este config.toml sem mexer no que não é do rice; edite à mão")
    return text


def codex_add(text: str, mcp_cmd: str, notify_cmd: list[str]) -> tuple[str, bool]:
    expected = _loads(text)
    old = expected.get("notify")
    put = "notify" not in expected or _ours(old)
    server, ours = _rice_bots(expected)
    new = text
    # O nosso com argumentos a mais ou trocados é do usuário: conta como instalado e fica.
    if put and old != notify_cmd and (old is None or old[1:] == notify_cmd[1:len(old)]):
        lines = _lines(text)
        line = f"notify = {json.dumps(notify_cmd, ensure_ascii=False)}"
        found, after = _top_notify(lines)
        if found:
            new = _swap(lines, *found, line)
        elif after:
            new = _append("".join(lines[:after]), [line], blank=False) + "".join(lines[after:])
        else:
            new = line + _eol(text) + text
        expected["notify"] = notify_cmd
    command = f"command = {json.dumps(mcp_cmd, ensure_ascii=False)}"
    if ours and server["command"] != mcp_cmd:
        lines = _lines(new)
        for start, end, data in _statements(lines):
            if data == {"command": server["command"]} and any(a < start < b for a, b in _rice_tables(lines)):
                new = _swap(lines, start, end, command)
                break
        server["command"] = mcp_cmd
    elif server is None:
        new = _append(new, ["[mcp_servers.rice-bots]", command, "tool_timeout_sec = 960"])
        expected.setdefault("mcp_servers", {})["rice-bots"] = {"command": mcp_cmd, "tool_timeout_sec": 960}
    return _check(new, expected), put


def codex_remove(text: str) -> str:
    expected = _loads(text)
    new = text
    lines = _lines(new)
    if _rice_bots(expected)[1]:
        for start, end in reversed(_rice_tables(lines)):
            new = _cut(lines, start, end)
            lines = _lines(new)
        del expected["mcp_servers"]["rice-bots"]
    if _ours(expected.get("notify")):
        found, _ = _top_notify(lines)
        if found:
            new = _cut(lines, *found, blank=False)
        del expected["notify"]
    return _check(new, expected)


# --- arquivos -----------------------------------------------------------------

def ler(path: Path) -> bytes | None:
    return path.read_bytes() if path.exists() else None  # bytes: o CRLF fica como está


def _backup(path: Path, data: bytes, mode: int) -> Path:
    base = f"{path.name}.bak.{time.strftime('%Y%m%d-%H%M%S')}"
    name, n = base, 0
    while True:
        try:
            fd = os.open(path.with_name(name), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            break
        except FileExistsError:
            n += 1
            name = f"{base}-{n}"
    with os.fdopen(fd, "wb") as f:
        f.write(data)
        os.fchmod(f.fileno(), mode)
    return path.with_name(name)


def gravar(path: Path, text: str, lido: bytes | None) -> Path | None:
    """Backup (o caminho dele é a resposta) e troca atômica; num link, grava no alvo e o link continua link.
    `lido` é o que se leu antes de editar (None: não existia); se o arquivo mudou desde então, não grava."""
    target = path.resolve()
    data = text.encode()
    if data == (lido or b""):
        return None
    mode = 0o644 if lido is None else stat.S_IMODE(target.stat().st_mode)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=target.name + ".")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            os.fchmod(f.fileno(), mode)
            f.flush()
            os.fsync(f.fileno())
        backup = None if lido is None else _backup(path, lido, mode)
        if ler(target) != lido:
            if backup:
                backup.unlink()
            raise ValueError("o arquivo mudou enquanto era editado; rode de novo")
        os.replace(tmp, target)
        return backup
    finally:
        Path(tmp).unlink(missing_ok=True)


def run(command: str, path: Path, args: list[str]) -> None:
    lido = ler(path)
    if lido is None and command.startswith("entry-"):
        raise FileNotFoundError("arquivo não existe")
    text = (lido or b"").decode()
    if command == "hypr-put":
        new = put_block(text, Path(args[0]).read_text(encoding="utf-8"))
    elif command == "hypr-drop":
        new = drop_block(text)
    elif command == "hypr-legacy":
        new = drop_legacy(text)
    elif command == "codex-add":
        new, put = codex_add(text, args[0], args[1:])
        if not put:
            print(f"{path}: o notify já é de outro programa; ficou como estava, e o Maestro não fala no Codex",
                  file=sys.stderr)
    elif command == "codex-remove":
        new = codex_remove(text)
    elif command == "entry-get":
        for entry in (e for entries in _lists(_json(text)) for e in entries):
            if entry == args[0] or isinstance(entry, dict) and entry.get("id") == args[0]:
                print(json.dumps(entry, ensure_ascii=False))
                return
        sys.exit(3)
    else:  # entry-set
        config = _json(text)
        updated = entry_set(config, args[0], args[1], _json(args[2]))
        dump = lambda c: json.dumps(c, indent=2, ensure_ascii=False)
        if dump(updated) == dump(config):
            return  # não reformata o arquivo à toa
        new = (dump(updated) + "\n").replace("\n", _eol(text))
    if command.startswith("codex-"):
        server, ours = _rice_bots(_loads(text))
        if server is not None and not ours:
            what = server.get("command") or server.get("url") if isinstance(server, dict) else server
            print(f"{path}: o rice-bots daqui é de outro programa ({what}); ficou como estava. "
                  "Para usar o do rice, apague [mcp_servers.rice-bots] e instale de novo", file=sys.stderr)
    gravar(path, new, lido)


# comando: quantos argumentos depois do arquivo (mínimo)
COMMANDS = {"hypr-put": 1, "hypr-drop": 0, "hypr-legacy": 0, "entry-set": 3, "entry-get": 1, "codex-add": 2, "codex-remove": 0}


def main(argv: list[str]) -> None:
    if len(argv) < 2 or argv[0] not in COMMANDS or len(argv) - 2 < COMMANDS[argv[0]]:
        sys.exit(__doc__)
    command, path, *args = argv
    try:
        run(command, Path(path), args)
    except (OSError, ValueError) as error:
        sys.exit(f"{path}: {error}; nada foi mudado")


if __name__ == "__main__":
    main(sys.argv[1:])
