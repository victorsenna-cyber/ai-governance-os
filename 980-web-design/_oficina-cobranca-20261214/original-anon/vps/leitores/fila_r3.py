#!/usr/bin/env python3
"""R3 · a fila do resumo do dia, do lado da Qxfaby (manual: 70-sistema/rotinas/R3-TAREFAS-EQUIPE.md, "Enviar").

Este arquivo NÃO envia mensagem e não tem código de envio. Ele só lê e marca `ops.fila_envio` no banco da Qxfaby.
A entrega dos itens aprovados cabe ao agente do número da Qxfaby, nos grupos confirmados por alçada. A fila apenas registra essas transições.

Pedidos (JSON numa linha, pela entrada padrão; resposta em JSON na saída):
    {"op": "lote"}                                      os rascunhos da R3 de hoje (MT), em ordem: id, destino, texto
    {"op": "aprovar", "ids": [..], "textos": {"id": "texto novo"}}
                                                        rascunho → aprovado (com o texto corrigido); só os de hoje
    {"op": "marcar", "enviados": [..], "erros": {"id": "motivo"}}
                                                        aprovado → enviado (entrou na fila do mensageiro) ou erro

Para olhar à mão, no servidor: python3 fila_r3.py lote   (imprime; não muda nada)
"""
import json, os, re, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import resumo_papel  # noqa: E402  (carregar_env e carregar_portal: o mesmo acesso ao banco do resumo)

MT = ZoneInfo("America/Cuiaba")
GRUPO = re.compile(r"^[0-9]+(-[0-9]+)?@g\.us$")
LIMITE_TEXTO = 4000


def agora():
    return datetime.now(MT)


def janela(dia):
    """Início e fim do dia em MT, em ISO com fuso (o agendado_para da R3 é 06:30-04:00 do dia)."""
    ini = datetime.fromisoformat(dia).replace(tzinfo=MT)
    return ini.isoformat(), (ini + timedelta(days=1)).isoformat()


def do_dia(p, dia):
    ini, fim = janela(dia)
    q = ("fila_envio?select=id,destino,texto,status,exige_aprovacao,tipo,criado_por,pessoa_id,enviado_em"
         f"&criado_por=eq.R3&tipo=eq.brief&agendado_para=gte.{ini}&agendado_para=lt.{fim}&order=id")
    return p.rest_todas("ops", q.replace("+", "%2B"), None)


def lote(p, dia):
    return [{"id": x["id"], "destino": x["destino"], "texto": x["texto"], "status": x["status"]}
            for x in do_dia(p, dia) if x["status"] in ("rascunho", "aprovado")]


def _ids(valores):
    try:
        return {int(v) for v in valores}
    except (TypeError, ValueError):
        raise ValueError("id inválido")


def aprovar(p, dia, ids, textos):
    hoje = {x["id"]: x for x in do_dia(p, dia)}
    ids, textos = _ids(ids), {int(k): v for k, v in (textos or {}).items()}
    for i, t in textos.items():           # confere tudo antes de gravar qualquer coisa
        if not isinstance(t, str) or not t.strip() or len(t) > LIMITE_TEXTO:
            raise ValueError(f"texto corrigido inválido para {i}")
    feitos = []
    for i in sorted(ids | set(textos)):
        x = hoje.get(i)
        if not x or x["status"] != "rascunho":
            continue                      # só rascunho de hoje vira aprovado: o resto fica como está
        corpo = {"status": "aprovado"}
        t = textos.get(i)
        if t is not None:
            corpo["texto"] = t.strip()
        if p.rest_escrever("PATCH", "ops", f"fila_envio?id=eq.{i}&status=eq.rascunho", corpo):
            feitos.append(i)
    return feitos


def marcar(p, dia, enviados, erros):
    hoje = {x["id"]: x for x in do_dia(p, dia)}
    quando = agora().isoformat()
    feitos = []
    for i in sorted(_ids(enviados)):
        if (hoje.get(i) or {}).get("status") == "aprovado":
            corpo = {"status": "enviado", "enviado_em": quando, "erro": None}
            if p.rest_escrever("PATCH", "ops", f"fila_envio?id=eq.{i}&status=eq.aprovado", corpo):
                feitos.append(i)
    for k, motivo in (erros or {}).items():
        i = int(k)
        estado = (hoje.get(i) or {}).get("status")
        if estado in ("aprovado", "rascunho"):
            if p.rest_escrever("PATCH", "ops", f"fila_envio?id=eq.{i}&status=eq.{estado}",
                               {"status": "erro", "erro": str(motivo)[:300]}):
                feitos.append(i)
    return feitos


def ponte(p, entrada, dia=None):
    """Um pedido JSON da casa → uma resposta JSON. Qualquer coisa fora do formato é recusada sem tocar no banco."""
    dia = dia or agora().date().isoformat()
    try:
        pedido = json.loads(entrada)
        op = pedido.get("op") if isinstance(pedido, dict) else None
        if op == "lote":
            return {"ok": True, "dia": dia, "itens": lote(p, dia)}
        if op == "aprovar":
            return {"ok": True, "dia": dia, "aprovados": aprovar(p, dia, pedido.get("ids") or [], pedido.get("textos") or {})}
        if op == "marcar":
            return {"ok": True, "dia": dia, "marcados": marcar(p, dia, pedido.get("enviados") or [], pedido.get("erros") or {})}
        return {"ok": False, "erro": "pedido desconhecido"}
    except (ValueError, TypeError, AttributeError) as e:
        return {"ok": False, "erro": str(e)[:200] or "pedido inválido"}
    except p.Falha as f:
        return {"ok": False, "erro": f"banco: {getattr(f, 'frase', f)}"}


def main():
    resumo_papel.carregar_env()
    p = resumo_papel.carregar_portal()
    if sys.argv[1:2] == ["ponte"]:
        print(json.dumps(ponte(p, sys.stdin.read(65536)), ensure_ascii=False))
    elif sys.argv[1:2] == ["lote"]:
        for x in lote(p, agora().date().isoformat()):
            print(f"── {x['id']} · {x['status']} · {x['destino']}\n{x['texto']}\n")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
