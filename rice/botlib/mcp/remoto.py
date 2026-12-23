"""O balcão do maestro remoto: os bots pedem permissão a ele (RICE_PERM_SOCK), não à ilha.

Um pedido só é liberado com bot, ferramenta e comando exatamente iguais aos do
pedido. Sem resposta em 600 s, ou com o servidor fechando, a resposta é não.
"""
import json
import os
import secrets
import socket
import threading

from ..equipe import load_team
from ..saidas import ilha
from ..saidas.permissoes import SHOW_LIMIT


class Desk:
    def __init__(self, path=None, timeout=600):
        run = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
        self.path = path or os.path.join(run, f"rice-bots-{os.getpid()}.sock")
        self.timeout = timeout
        self.lock = threading.Lock()
        self.requests = {}
        if os.path.exists(self.path):
            os.unlink(self.path)
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        old = os.umask(0o177)  # 0600 desde o nascimento, sem janela aberta
        try:
            self.server.bind(self.path)
        finally:
            os.umask(old)
        self.server.listen(8)
        os.environ["RICE_PERM_SOCK"] = self.path
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            try:
                conn, _ = self.server.accept()
            except OSError:
                return
            threading.Thread(target=self._serve, args=(conn,), daemon=True).start()

    def _serve(self, conn):
        with conn:
            conn.settimeout(5)
            data = b""
            try:
                while not data.endswith(b"\n"):
                    chunk = conn.recv(4096)
                    if not chunk:
                        return
                    data += chunk
                event = json.loads(data)
            except (OSError, ValueError):
                return
            if not isinstance(event, dict) or event.get("event") != "permission_request":
                return
            if len(str(event.get("summary", ""))) > SHOW_LIMIT:  # comprido demais para o usuário ler inteiro
                self._reply(conn, event, "ask")
                return
            req = {"id": secrets.token_hex(3), "bot": str(event.get("bot", "")), "tool": str(event.get("tool", "")),
                   "summary": str(event.get("summary", "")), "job": str(event.get("session", "")),
                   "done": threading.Event(), "decision": "deny"}
            with self.lock:
                self.requests[req["id"]] = req
            ilha.state(req["bot"], "waiting", task=f"{req['tool']} — {req['summary']}"[:120])
            req["done"].wait(self.timeout)
            with self.lock:
                self.requests.pop(req["id"], None)
            self._reply(conn, event, req["decision"])

    @staticmethod
    def _reply(conn, event, decision):
        try:
            conn.sendall(json.dumps({"request_id": event.get("request_id"), "decision": decision}).encode() + b"\n")
        except OSError:
            pass

    def pending(self, job=None) -> list:
        with self.lock:
            return [{k: r[k] for k in ("id", "bot", "tool", "summary", "job")}
                    for r in self.requests.values() if job is None or r["job"] == job]

    def release(self, req_id, bot, tool, command) -> str:
        with self.lock:
            req = self.requests.get(req_id)
            if req is None:
                raise ValueError(f"pedido {req_id} não existe ou já foi respondido")
            names = {b["id"]: b["name"] for b in load_team()}
            if bot not in (req["bot"], names.get(req["bot"])) or tool != req["tool"] or command != req["summary"]:
                raise ValueError(f"os dados não batem com o pedido {req_id}: nada foi liberado")
            req["decision"] = "allow"
            req["done"].set()
        return f"Liberado: {names.get(req['bot'], req['bot'])} pode usar {tool} — {command}."

    def deny(self, req_id) -> str:
        with self.lock:
            req = self.requests.get(req_id)
            if req is None:
                raise ValueError(f"pedido {req_id} não existe ou já foi respondido")
            req["done"].set()
        return f"Negado o pedido {req_id}."

    def close(self):
        with self.lock:
            for req in self.requests.values():
                req["done"].set()
        self.server.close()
        try:
            os.unlink(self.path)
        except FileNotFoundError:
            pass
