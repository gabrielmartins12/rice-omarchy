"""MCP por stdio, à mão: JSON-RPC 2.0, um objeto por linha. Só o que o maestro usa: ferramentas."""
import json
import sys


def _send(out, msg):
    out.write(json.dumps(msg) + "\n")
    out.flush()


def _listing(tools):
    listed = []
    for name, (schema, _) in tools.items():
        schema = dict(schema)
        listed.append({"name": name, "description": schema.pop("description", ""), "inputSchema": schema})
    return listed


def _call(tools, params):
    name, args = params.get("name"), params.get("arguments") or {}
    if name not in tools:
        text, error = f"ferramenta desconhecida: {name}", True
    else:
        try:
            text, error = tools[name][1](args)
        except Exception as e:  # o servidor segue vivo; o maestro vê o erro
            text, error = str(e) or type(e).__name__, True
    return {"content": [{"type": "text", "text": text}], "isError": bool(error)}


def _answer(msg, tools, instructions):
    method, params = msg.get("method"), msg.get("params") or {}
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                "serverInfo": {"name": "rice-bots", "version": "1"}, "instructions": instructions}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": _listing(tools)}
    if method == "tools/call":
        return _call(tools, params)
    return None


def serve(tools, instructions, stdin=None, stdout=None, on_close=None):
    stdin, stdout = stdin or sys.stdin, stdout or sys.stdout
    try:
        for line in stdin:
            if not line.strip():
                continue
            try:
                msg = json.loads(line)
            except ValueError:
                _send(stdout, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON inválido"}})
                continue
            if not isinstance(msg, dict) or "id" not in msg:
                continue  # notificação: sem resposta
            result = _answer(msg, tools, instructions)
            if result is None:
                _send(stdout, {"jsonrpc": "2.0", "id": msg["id"],
                               "error": {"code": -32601, "message": f"método desconhecido: {msg.get('method')}"}})
            else:
                _send(stdout, {"jsonrpc": "2.0", "id": msg["id"], "result": result})
    finally:
        if on_close:
            on_close()
