#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Hooks por papel no Maestri (26/11/2026, Orquestrador, caminho A). Chamado pelo verificar-propagacao.py.

As sessões do Maestri abrem em .maestri/roles/<id>/ e não carregam o .claude/settings.json da raiz. Cada papel tem o
seu .maestri/roles/<id>/.claude/settings.json com o perfil dele (00-core/PROTOCOLO-MULTI-MODELO.md):
  execução (todo papel que não é Fable nem Orquestrador): gate-idade-meta + gate-delegacao com GATE_DELEGACAO=0
      (regras 3-5) + gate-fecho no SubagentStop;
  Fable: gate-idade-meta + gate-delegacao completo (1-5, com UserPromptSubmit) + gate-fecho no SubagentStop;
  Orquestrador (e o papel Maestro, que orquestra os orquestradores): gate-idade-meta + gate-delegacao com GATE_DELEGACAO=0 + gate-fecho no Stop e no SubagentStop.
Em nenhum papel: sincronizar.py em hook (a sincronia é do ritual de fecho). Papel sem o arquivo ou fora do perfil
REPROVA, para papel novo não nascer sem os gates (Regra Nº 1).
Isento (27/11/2026): papel cujos terminais não são Claude Code e não leem .claude/settings.json: o que tem pasta de
outro agente (.gemini, .codex) e nenhuma .claude, ou está em ISENTOS pelo nome. Papel sem pasta de agente nenhuma
continua reprovando sem o settings.json.

    python3 -X utf8 hooks_por_papel.py      (relatório sozinho)
"""
import json, os, sys

# Papéis de terminal que não é Claude Code (o preset do terminal não é Claude). Gemini pelo Antigravity: 27/11/2026.
# Codex · Executor (b5837dce, 28/11/2026): terminal do Codex CLI, não carrega .claude/settings.json; o prompt já o prende à 915.
ISENTOS = {"gemini · executor", "claude google · engenheiro", "codex · executor"}  # agy (Antigravity): idem
OUTROS_AGENTES = (".gemini", ".codex")


def isento(pasta, nome):
    if (nome or "").casefold() in ISENTOS:
        return True
    return not os.path.isdir(os.path.join(pasta, ".claude")) and any(
        os.path.isdir(os.path.join(pasta, d)) for d in OUTROS_AGENTES)


def _comandos(hooks, evento, matcher=None):
    saida = []
    for bloco in hooks.get(evento) or []:
        if matcher is not None and matcher not in str(bloco.get("matcher") or ""):
            continue
        saida += [str(h.get("command") or "") for h in bloco.get("hooks") or []]
    return saida


def perfil(nome):
    n = (nome or "").casefold()
    # Maestro: orquestra os orquestradores e fala direto com o operador; tem o perfil do Orquestrador.
    return "orquestrador" if n.startswith(("orquestrador", "maestro")) else "decisor" if "fable" in n else "execucao"


def conferir_papel(pasta):
    """Lista de faltas do papel (vazia = ok)."""
    try:
        nome = json.load(open(os.path.join(pasta, "role.json"), encoding="utf-8")).get("name", "")
    except (OSError, ValueError):
        return "?", ["role.json ilegível"]
    arq = os.path.join(pasta, ".claude", "settings.json")
    if not os.path.isfile(arq):
        return nome, ["sem .claude/settings.json"]
    try:
        hooks = json.load(open(arq, encoding="utf-8")).get("hooks") or {}
    except (OSError, ValueError) as e:
        return nome, [f"settings.json inválido ({e})"]
    faltas, p = [], perfil(nome)
    todos = [c for ev in hooks for c in _comandos(hooks, ev)]
    if any("sincronizar.py" in c for c in todos):
        faltas.append("sincronizar.py em hook (proibido em papel do Maestri)")
    if not any("gate-idade-meta.py" in c for c in _comandos(hooks, "PreToolUse", "Facebook")):
        faltas.append("falta gate-idade-meta no PreToolUse do Facebook")
    deleg = [c for c in _comandos(hooks, "PreToolUse") if "gate-delegacao.py" in c]
    if not deleg:
        faltas.append("falta gate-delegacao no PreToolUse")
    elif p == "decisor" and any("GATE_DELEGACAO=0" in c for c in deleg):
        faltas.append("Fable deve ter a delegação completa (sem GATE_DELEGACAO=0)")
    elif p != "decisor" and not all("GATE_DELEGACAO=0" in c for c in deleg):
        faltas.append("delegação deve rodar com GATE_DELEGACAO=0 (só regras 3-5)")
    if p == "decisor" and not any("gate-delegacao.py" in c for c in _comandos(hooks, "UserPromptSubmit")):
        faltas.append("Fable sem gate-delegacao no UserPromptSubmit (zera o contador do turno)")
    if not any("gate-fecho.py" in c for c in _comandos(hooks, "SubagentStop")):
        faltas.append("falta gate-fecho no SubagentStop")
    fecho_stop = any("gate-fecho.py" in c for c in _comandos(hooks, "Stop"))
    if p == "orquestrador" and not fecho_stop:
        faltas.append("Orquestrador sem gate-fecho no Stop")
    if p != "orquestrador" and fecho_stop:
        faltas.append("gate-fecho no Stop só vale para o Orquestrador")
    return nome, faltas


def conferir(raiz):
    base = os.path.join(raiz, ".maestri", "roles")
    if not os.path.isdir(base):
        return True, ["- sem `.maestri/roles` neste checkout: nada a conferir"]
    ok, linhas = True, []
    for ident in sorted(os.listdir(base)):
        pasta = os.path.join(base, ident)
        if not os.path.isfile(os.path.join(pasta, "role.json")):
            continue
        try:
            nome_papel = json.load(open(os.path.join(pasta, "role.json"), encoding="utf-8")).get("name", "")
        except (OSError, ValueError):
            nome_papel = ""
        if isento(pasta, nome_papel):
            linhas.append(f"- ⚪ `{nome_papel}` ({ident[:8]}): isento, terminal não é Claude Code")
            continue
        nome, faltas = conferir_papel(pasta)
        if faltas:
            ok = False
            linhas.append(f"- 🔴 `{nome}` ({ident[:8]}): " + "; ".join(faltas))
        else:
            linhas.append(f"- ✅ `{nome}` ({ident[:8]}): perfil {perfil(nome)}")
    return ok, linhas or ["- nenhum papel em `.maestri/roles`"]


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ok, linhas = conferir(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    print("\n".join(linhas))
    sys.exit(0 if ok else 1)
