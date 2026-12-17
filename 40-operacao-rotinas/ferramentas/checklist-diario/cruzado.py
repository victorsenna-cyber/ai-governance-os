"""Protocolo numérico do PC. O único texto de saída é composto pelo servidor."""
from datetime import datetime
import json
import sys
from pathlib import Path

from checklist import BRT, ESTADO, gravar, trava
from verificadores.rotinas_pc import validar

LER, ALERTAR, NORMALIZAR = 1, 2, 3


def decodificar(dados):
    if len(dados) > 65536:
        raise ValueError
    pedido = json.loads(dados)
    if (not isinstance(pedido, dict) or type(pedido.get("checklist")) is not int
            or pedido["checklist"] not in (LER, ALERTAR, NORMALIZAR)):
        raise ValueError
    if pedido["checklist"] == LER and set(pedido) == {"checklist", "tarefas"}:
        if pedido["tarefas"] is not None:
            validar(pedido["tarefas"])
    elif set(pedido) != {"checklist"}:
        raise ValueError
    return pedido


def ler(arq):
    try:
        doc = json.loads(arq.read_text(encoding="utf-8"))
        return doc if isinstance(doc, dict) else {}
    except (ValueError, OSError):
        return {}


def resumo(doc):
    def hora(chave):
        try:
            dt = datetime.fromisoformat(doc[chave])
            return int(dt.timestamp()) if dt.tzinfo else 0
        except (KeyError, TypeError, ValueError, OSError, OverflowError):
            return 0
    return [hora("rodou_em"), hora("enviado_em"), hora("entregue_em"), int(doc.get("erro") in ("motor", "tabela_invalida"))]


def motivo(sinal, agora):
    if not 735 <= agora.hour * 100 + agora.minute <= 2135:
        return ""
    rodou, enviado, entregue, erro = sinal
    idade = agora.timestamp() - rodou
    if not rodou or idade < -60:
        return "Não há registro válido da última execução do checklist."
    if idade > 3600:
        return f"O checklist está há {int(idade // 60)} minutos sem rodar."
    if erro:
        return "A última execução do checklist falhou."
    inicio = agora.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    if agora.hour * 60 + agora.minute >= 510:
        if enviado < inicio or enviado > agora.timestamp() + 60:
            return "O envio do checklist de hoje ainda não foi aceito."
        if entregue < inicio or entregue > agora.timestamp() + 60:
            return "Ainda falta o recibo de entrega do checklist de hoje."
    return ""


def avisar(texto):
    from checklist import PASTA
    import os
    import re
    sys.path.insert(0, str(PASTA.parent / "evolution"))
    import _comum
    numeros = sorted(n for x in os.environ.get("COMANDANTE", "").split(",") if (n := re.sub(r"\D", "", x)))
    if not numeros:
        return False
    status, _ = _comum.mensageiro(os.environ, "POST", "/fila/interno",
                                  dict(para=numeros[0], texto=texto, origem="vigia-checklist", por="cruzado.py",
                                       tipo="acao_urgente"), tempo=3)   # sem o tipo, o mensageiro segura 30 min para agrupar
    return status == 201


def atender(dados, agora, pasta=ESTADO, enviar=avisar):
    pedido = decodificar(dados)
    op = pedido["checklist"]
    agora_s = int(agora.timestamp())
    sinal = resumo(ler(pasta / "ultima.json"))
    if op == LER:
        if "tarefas" in pedido:
            gravar(pasta / "tarefas-pc.json", dict(em=agora_s, tarefas=pedido["tarefas"]))
        # Enquanto a queda durar, cada leitura do PC pede o religamento de novo; o intervalo mínimo é do reparo.py.
        if ler(pasta / "cruzado-vps.json").get("aberto") and motivo(sinal, agora):
            gravar(pasta / "retomar.json", {"em": agora_s})
        return sinal
    if not 735 <= agora.hour * 100 + agora.minute <= 2135:
        return False
    estado = pasta / "cruzado-vps.json"
    memoria = ler(estado)
    falha = motivo(sinal, agora)
    if op == ALERTAR and falha:
        if memoria.get("aberto") and agora_s - memoria["em"] < 10800:
            return memoria["aceito"]
        if not memoria.get("aberto"):
            gravar(pasta / "retomar.json", {"em": agora_s})
        texto = falha + " Pedimos o religamento. A recuperação ainda não foi confirmada."
    elif op == NORMALIZAR and not falha and memoria.get("aberto"):
        texto = "O checklist voltou a funcionar. A conferência do computador passou."
    else:
        return False
    try:
        aceito = enviar(texto)
    except Exception:
        aceito = False
    gravar(estado, dict(aberto=bool(falha), em=agora_s, aceito=aceito))
    return aceito


if __name__ == "__main__":
    dados = sys.stdin.buffer.read(65537)
    controle = ESTADO / "controle-pc"
    controle.mkdir(mode=0o700, exist_ok=True)
    with trava(controle):
        print(json.dumps(atender(dados, datetime.now(BRT))))
