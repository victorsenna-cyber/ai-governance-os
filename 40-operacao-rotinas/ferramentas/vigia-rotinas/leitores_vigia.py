"""Grava as pontas de uma janela sem copiar dados de conta para a evidência."""
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import hashlib
import hmac
import json
import math
from pathlib import Path
import sqlite3

from coletar_controles import MAX_ITENS, anterior
from vigia_rotinas import gravar, instante, minutos, unicos
from zoneinfo import ZoneInfo


def digest(*partes, chave=None):
    dados = json.dumps(partes, separators=(",", ":")).encode()
    return (hmac.digest(chave, dados, "sha256") if chave is not None else hashlib.sha256(dados).digest()).hex()


def data(ts):
    if type(ts) not in (int, float) or not math.isfinite(ts):
        raise ValueError("data de evento inválida")
    return datetime.fromtimestamp(ts, timezone.utc)


def data_servico(ts):
    return instante(ts) if isinstance(ts, str) else data(ts)


@contextmanager
def abrir_banco(pasta):
    try:
        with closing(sqlite3.connect(pasta.resolve().as_uri() + "?mode=ro", uri=True, timeout=3)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            yield db
    except sqlite3.Error:
        raise ValueError("base de prova indisponível") from None


def ler_json(arq):
    return json.loads(arq.read_text("utf-8-sig"), object_pairs_hook=unicos)


def item_origem(ident, versao, em):
    return dict(id=ident, versao=versao, devido_em=em.isoformat())


def item_destino(ident, versao, em, provas):
    return dict(id=ident, versao=versao, efetivado_em=em.isoformat(), provas=provas)


def exportar(linha, lado, janela, agora, saida, ler):
    fuso = ZoneInfo(linha["fuso"])
    local = janela.astimezone(fuso)
    if (linha["modo"] != "vigiar" or linha["adaptador"] != "conciliar"
            or not janela <= agora or local.second or local.microsecond
            or local.hour * 60 + local.minute not in minutos(linha["horario"])
            or linha["dias"] != "*" and str(local.weekday()) not in linha["dias"].split(",")):
        raise ValueError("janela de exportação inválida")
    inicio = anterior(linha, janela)
    janela_id = janela.astimezone(timezone.utc).strftime("%Y%m%dT%H%MZ")
    arq = saida / linha["id"] / janela_id / (lado + ".json")
    doc = dict(rotina=linha["id"], lado=lado, desde=inicio.isoformat(), janela=janela.isoformat(),
               observado_em=agora.isoformat(), completa=False, total=0, paginas=[])
    try:
        itens = []
        vistos = set()
        for item in ler(inicio, janela, agora):
            if item["id"] in vistos or len(itens) == MAX_ITENS:
                raise ValueError("itens repetidos ou limite de cobertura excedido")
            vistos.add(item["id"])
            itens.append(item)
        paginas = [itens[i:i + 1000] for i in range(0, len(itens), 1000)] or [[]]
        doc.update(completa=True, total=len(itens), paginas=[
            dict(numero=i, ultima=i == len(paginas), itens=pagina)
            for i, pagina in enumerate(paginas, 1)
        ])
    finally:
        gravar(arq, json.dumps(doc, ensure_ascii=False))
    return arq
