"""A ferramenta de permissão dos bots Claude (`--permission-prompt-tool`): pergunta pela ilha e responde.

Formato conferido na sonda (Tarefa 2): liberar devolve a entrada original; qualquer outra resposta nega.
"""
import json
import os

from ..saidas import permissoes

INSTRUCTIONS = "Pede ao usuário, pela ilha, permissão para um bot usar uma ferramenta."


def tools() -> dict:
    def pedir(a):
        tool, inp = str(a.get("tool_name", "")), a.get("input") or {}
        summary = permissoes.request_text(tool, inp)  # inteiro: o que se aprova é a entrada inteira
        bot, job = os.environ.get("RICE_BOT", ""), os.environ.get("RICE_BOT_JOB", "")
        decision = permissoes.ask(bot, job, tool, summary) if bot else "ask"
        unseen = permissoes.too_long(bot, job, tool, summary)
        if os.environ.get("RICE_BOT_DECISIONS"):
            permissoes.record(os.environ["RICE_BOT_DECISIONS"], bot, tool, summary, decision, unseen)
        if decision == "allow":
            return json.dumps({"behavior": "allow", "updatedInput": inp}), False
        why = "O usuário não aprovou."
        if unseen:
            why = (f"Negado sem perguntar: o pedido é longo demais para o usuário ler inteiro na ilha (cabem uns "
                   f"{permissoes.SHOW_LIMIT} caracteres). Faça em partes menores.")
        return json.dumps({"behavior": "deny", "message": why}), False

    schema = {"description": "Pergunta ao usuário se o bot pode usar a ferramenta.", "type": "object",
              "properties": {"tool_name": {"type": "string"}, "input": {"type": "object"},
                             "tool_use_id": {"type": "string"}},
              "required": ["tool_name", "input"]}
    return {"pedir_permissao": (schema, pedir)}
