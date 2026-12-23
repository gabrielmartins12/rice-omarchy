"""Os campos de uma OpenVPN no NM. Servidor e usuário mudam pelo libnm (vpn.data é um bloco só no nmcli)."""
import ipaddress
import os
import re
import tempfile

from . import importar, nmlib
from .nm import run

FIELDS = ("servidor", "usuario", "dns", "ligar_sozinha")
DATA = {"servidor": "remote", "usuario": "username"}


def _data(text):
    return dict(p.split(" = ", 1) for p in re.split(r", (?=[\w-]+ = )", text.strip()) if " = " in p)


def campos(nome):
    lines = run(["nmcli", "-g", "vpn.data,ipv4.dns,connection.autoconnect", "connection", "show", "id", nome])[1]
    lines = (lines.split("\n") + ["", "", ""])[:3]
    data = _data(re.sub(r"\\(.)", r"\1", lines[0]))
    return {"servidor": data.get("remote", ""), "usuario": data.get("username", ""),
            "dns": ", ".join(x.strip() for x in lines[1].split(",") if x.strip()),
            "ligar_sozinha": lines[2].strip() == "yes",
            "senha_guardada": data.get("password-flags") == "0" and "password" in data.get("connection-type", "")}


def check(campo, valor):
    v = str(valor).strip()
    if campo == "servidor":
        return "" if re.fullmatch(r"\S+([: ]\d{1,5})?", v) else "Servidor é host ou host:porta."
    if campo == "usuario":
        return "" if v else "Usuário vazio."
    if campo == "dns":
        try:
            [ipaddress.ip_address(x.strip()) for x in v.split(",") if x.strip()]
        except ValueError as e:
            return f"Endereço inválido: {e}"
        return ""
    if campo == "ligar_sozinha":
        return "" if v.lower() in ("true", "false", "yes", "no") else "Ligar sozinha é sim ou não."
    return f"Campo desconhecido: {campo}"


def mudar(nome, campo, valor):
    err = check(campo, valor)
    if err:
        return {"ok": False, "erro": err}
    v = str(valor).strip()
    if campo in DATA:
        return nmlib.editar(nome, lambda c, NM: c.get_setting_vpn().add_data_item(DATA[campo], v))
    args = (["ipv4.dns", ",".join(x.strip() for x in v.split(",") if x.strip())] if campo == "dns"
            else ["connection.autoconnect", "yes" if v.lower() in ("true", "yes") else "no"])
    ok, _, err = run(["nmcli", "connection", "modify", "id", nome] + args)
    return {"ok": ok, "erro": "" if ok else err}


def texto(nome):
    return run(["nmcli", "connection", "export", "id", nome])[1]


def aplicar(nome, text):
    fd, path = tempfile.mkstemp(suffix=".ovpn", prefix="vpn-", dir=os.environ.get("XDG_RUNTIME_DIR") or None)
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
        return importar.substituir(nome, path)
    finally:
        os.unlink(path)
