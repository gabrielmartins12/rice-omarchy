"""O Tailscale pelo CLI dele (não é do NetworkManager). Cada estado diz o passo que falta."""
import getpass
import json
import os
import re
import select
import shutil
import signal
import subprocess
import time

from .nm import run


def _json(text):
    try:
        return json.loads(text)
    except ValueError:
        return None


def estado():
    out = {"instalado": False, "servico": False, "operador": False, "logado": False, "ligado": False,
           "saida": "", "saidas": [], "aparelhos": [], "falta": "instalar"}
    if not shutil.which("tailscale"):
        return out
    out["instalado"] = True
    ok, text, err = run(["tailscale", "status", "--json"])
    status = _json(text)
    if status is None:  # o CLI avisa no stdout, com código 0, quando o tailscaled não roda
        out["falta"] = "servico"
        return out
    out["servico"] = True
    prefs = _json(run(["tailscale", "debug", "prefs"])[1]) or {}
    out["operador"] = prefs.get("OperatorUser") == (os.environ.get("USER") or getpass.getuser())
    state = status.get("BackendState", "")
    out["logado"] = state in ("Running", "Stopped", "Starting")
    out["ligado"] = state == "Running"
    peers = list((status.get("Peer") or {}).values())
    out["saida"] = next((p.get("HostName", "") for p in peers if p.get("ExitNode")), "")
    out["saidas"] = [p.get("HostName", "") for p in peers if p.get("ExitNodeOption")]
    out["aparelhos"] = [{"nome": p.get("HostName", ""), "ip": (p.get("TailscaleIPs") or [""])[0],
                         "online": bool(p.get("Online"))} for p in [status.get("Self") or {}] + peers if p]
    out["falta"] = "" if out["operador"] and out["logado"] else ("operador" if not out["operador"] else "entrar")
    return out


def _do(argv):
    ok, _, err = run(argv)
    r = {"ok": ok, "erro": "" if ok else err}
    if not ok and "access denied" in err.lower():
        r["falta"] = "operador"
    return r


def ligar():
    return _do(["tailscale", "up"])


def desligar():
    return _do(["tailscale", "down"])


def saida(nome):
    return _do(["tailscale", "set", "--exit-node=" + ("" if nome == "-" else nome)])


def entrar(prazo=30):
    """O `tailscale login` espera o navegador: fica rodando sozinho; aqui só se pega a URL e abre.
    Sem URL dentro do prazo (servidor fora do ar), desiste e encerra o login."""
    try:
        p = subprocess.Popen(["tailscale", "login"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             start_new_session=True, stdin=subprocess.DEVNULL)
    except OSError as e:
        return {"ok": False, "erro": str(e)}
    end, seen = time.monotonic() + prazo, ""
    while time.monotonic() < end:
        ready, _, _ = select.select([p.stdout], [], [], max(0.0, end - time.monotonic()))
        if not ready:
            break
        chunk = os.read(p.stdout.fileno(), 4096).decode(errors="replace")
        if not chunk:  # o login acabou sem URL: já estava logado, ou falhou
            p.wait()
            return {"ok": p.returncode == 0, "erro": "" if p.returncode == 0 else seen.strip()[-200:]}
        seen += chunk
        url = re.search(r"https://\S+", seen)
        if url:
            subprocess.Popen(["xdg-open", url.group(0)], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return {"ok": True, "erro": "", "url": url.group(0)}
    os.killpg(p.pid, signal.SIGTERM)
    return {"ok": False, "erro": "O Tailscale não respondeu. Tente de novo em instantes."}
