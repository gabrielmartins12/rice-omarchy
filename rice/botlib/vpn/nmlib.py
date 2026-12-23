"""O que o nmcli não faz sem expor segredo: gravar e editar pelo libnm, dentro deste processo.
Editar mantém os segredos que já estão no NM (chave privada, chave pré-compartilhada, senha)."""


def _nm():
    import gi
    gi.require_version("NM", "1.0")
    from gi.repository import GLib, NM
    return GLib, NM


def _wait(GLib, start):
    """Roda uma chamada assíncrona do libnm até o fim; devolve o resultado ou levanta GLib.Error."""
    loop, box = GLib.MainLoop(), {}

    def done(obj, res):
        try:
            box["ok"] = start.finish(obj, res)
        except GLib.Error as e:
            box["err"] = e
        loop.quit()

    start.begin(done)
    loop.run()
    if "err" in box:
        raise box["err"]
    return box.get("ok")


class _Call:
    def __init__(self, begin, finish):
        self.begin, self.finish = begin, finish


def editar(nome, fn):
    """fn(conexão) muda a cópia; ela volta ao NM com os segredos de antes."""
    GLib, NM = _nm()
    try:
        client = NM.Client.new(None)
        rc = client.get_connection_by_id(nome)
        if rc is None:
            return {"ok": False, "erro": f"VPN não encontrada: {nome}"}
        new = NM.SimpleConnection.new_clone(rc)
        setting = "wireguard" if rc.get_connection_type() == "wireguard" else "vpn"
        new.update_secrets(setting, rc.get_secrets(setting, None))
        fn(new, NM)
        flags = NM.SettingsUpdate2Flags.TO_DISK
        _wait(GLib, _Call(lambda cb: rc.update2(new.to_dbus(NM.ConnectionSerializationFlags.ALL), flags, None, None, cb),
                          lambda obj, res: obj.update2_finish(res)))
    except Exception as e:  # GLib.Error, TypeError do libnm: vira texto para a ilha
        return {"ok": False, "erro": str(e)}
    return {"ok": True, "erro": ""}
