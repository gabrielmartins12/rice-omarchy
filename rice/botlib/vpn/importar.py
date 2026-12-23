"""Trazer uma conf para o NM sem ligar (o `nmcli connection import` liga na hora): libnm com
BLOCK_AUTOCONNECT e ligar sozinha desligado."""
import os
import secrets
import shutil
import tempfile
from pathlib import Path

from . import nmlib
from .nm import run


def flags(NM):
    return NM.SettingsAddConnection2Flags.TO_DISK | NM.SettingsAddConnection2Flags.BLOCK_AUTOCONNECT


def nome_livre(base, taken):
    n, nome = 2, base
    while nome in taken:
        nome, n = f"{base} {n}", n + 1
    return nome


def _taken():
    return [line.replace("\\:", ":") for line in run(["nmcli", "-g", "NAME", "connection", "show"])[1].splitlines()]


def _ler(NM, caminho):
    if caminho.endswith(".conf"):
        # o nome do arquivo vira a interface (até 15 letras, sem espaço): lê de uma cópia com nome curto
        tmp = tempfile.mkdtemp()
        try:
            short = Path(tmp) / f"wg-{secrets.token_hex(3)}.conf"
            shutil.copyfile(caminho, short)
            return NM.conn_wireguard_import(str(short))
        finally:
            shutil.rmtree(tmp)
    for info in NM.VpnPluginInfo.list_load():
        if info.get_name() == "openvpn":
            return info.load_editor_plugin().import_(caminho)
    raise ValueError("O suporte a OpenVPN não está instalado.")


def _add(GLib, NM, conn):
    client = NM.Client.new(None)
    data = conn.to_dbus(NM.ConnectionSerializationFlags.ALL)
    nmlib._wait(GLib, nmlib._Call(lambda cb: client.add_connection2(data, flags(NM), None, False, None, cb),
                                  lambda obj, res: obj.add_connection2_finish(res)))
    return client


def de_arquivo(caminho, nome=None):
    if not str(caminho).endswith((".conf", ".ovpn")):
        return {"ok": False, "erro": "Tipo não suportado: use .conf ou .ovpn."}
    GLib, NM = nmlib._nm()
    try:
        conn = _ler(NM, str(caminho))
        s = conn.get_setting_connection()
        final = nome_livre(nome or Path(caminho).stem, _taken())
        s.set_property("id", final)
        s.set_property("autoconnect", False)
        _add(GLib, NM, conn)
    except Exception as e:  # GLib.Error do libnm ou conf ruim: o texto vai para a ilha
        return {"ok": False, "erro": str(e)}
    return {"ok": True, "erro": "", "nome": final}


def substituir(nome, caminho):
    """Troca uma OpenVPN pela conf do arquivo, mantendo nome, usuário, senha e ligar sozinha.
    Se a conf nova não entrar, a antiga fica como estava."""
    GLib, NM = nmlib._nm()
    try:
        client = NM.Client.new(None)
        old = client.get_connection_by_id(nome)
        if old is None:
            return {"ok": False, "erro": f"VPN não encontrada: {nome}"}
        conn = _ler(NM, str(caminho))
        s = conn.get_setting_connection()
        s.set_property("id", nome)
        s.set_property("autoconnect", old.get_setting_connection().get_autoconnect())
        was, now = old.get_setting_vpn(), conn.get_setting_vpn()
        for key in ("username", "password-flags"):
            if was.get_data_item(key) is not None and now.get_data_item(key) is None:
                now.add_data_item(key, was.get_data_item(key))
        conn.update_secrets("vpn", old.get_secrets("vpn", None))
        _add(GLib, NM, conn)
        nmlib._wait(GLib, nmlib._Call(lambda cb: old.delete_async(None, cb), lambda obj, res: obj.delete_finish(res)))
    except Exception as e:
        return {"ok": False, "erro": str(e)}
    return {"ok": True, "erro": ""}


def de_texto(texto, tipo, nome=None):
    """Conf colada: vai para um arquivo 0600 em $XDG_RUNTIME_DIR só durante o import."""
    ext = ".conf" if tipo == "wireguard" else ".ovpn"
    fd, path = tempfile.mkstemp(suffix=ext, prefix="vpn-", dir=os.environ.get("XDG_RUNTIME_DIR") or None)
    try:
        with os.fdopen(fd, "w") as f:
            f.write(texto)
        return de_arquivo(path, nome or ("WireGuard" if tipo == "wireguard" else "OpenVPN"))
    finally:
        os.unlink(path)


def esquecer(nome):
    ok, _, err = run(["nmcli", "connection", "delete", "id", nome])
    return {"ok": ok, "erro": "" if ok else err}
