"""Ditado para o maestro: o superwhisper grava e cola; aqui se espera o texto colado para enviar."""
import json
import subprocess
import time


def _json(argv):
    try:
        return json.loads(subprocess.run(argv, capture_output=True, text=True, timeout=10).stdout) or {}
    except (OSError, subprocess.SubprocessError, ValueError):
        return {}


STOPPED = ("", "idle", "cancelled", "unloaded")  # o superwhisper não está gravando nem transcrevendo


def phase():
    return _json(["superwhisper", "status"]).get("phase", "")


def ready():
    return _json(["superwhisper", "status"]).get("ready") is True


def load():
    _json(["superwhisper", "models", "load"])  # se falhar, o start diz por quê


def wake(ready=ready, load=load, sleep=time.sleep, now=time.monotonic, limit=30):
    """Modelos liberados da placa (autoUnloadModels): carrega e espera ficarem prontos; o start recusa antes."""
    if ready():
        return True
    load()
    start = now()
    while now() - start < limit:
        sleep(0.3)
        if ready():
            return True
    return False


def newest():
    items = _json(["superwhisper", "history", "list", "--limit", "1"]).get("items") or []
    return items[0] if items else {}


def wait_pasted(before, phase=phase, newest=newest, sleep=time.sleep, now=time.monotonic, limit=900):
    """O ditado novo depois de colado; None se foi cancelado, só copiado ou o superwhisper parou."""
    start, idle_since = now(), None
    while now() - start < limit:
        entry = newest()
        if entry.get("timestamp") and entry["timestamp"] != before:
            delivery = ((entry.get("metadata") or {}).get("linux") or {}).get("delivery")
            if delivery:
                return entry if delivery == "pasted" else None
        if phase() not in STOPPED:
            idle_since = None
        elif idle_since is None:
            idle_since = now()
        elif now() - idle_since > 5:  # parado sem ditado novo: cancelado
            return None
        sleep(0.4)
    return None
