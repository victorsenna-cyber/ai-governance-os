"""Concilia operações aceitas do host com o histórico do caso em SQLite só leitura."""
import argparse
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sqlite3

from coletar_controles import anterior, publicar
from vigia_rotinas import catalogo, instante, unicos

ROTINA = "atendente-retencao"


def conferir(db_path, desde, janela, agora):
    problemas = Counter()
    try:
        with closing(sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True, timeout=3)) as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            consulta = """
                SELECT a.id, a.estado, a.tipo, a.doc, c.doc, o.nome
                FROM acoes a
                LEFT JOIN casos c ON c.id = a.caso
                LEFT JOIN operacoes o ON o.id = a.id
                WHERE a.tipo IN ('defeito', 'operacao')
            """
            for ident, estado, tipo, bruto, caso_bruto, operacao in db.execute(consulta):
                acao = json.loads(bruto, object_pairs_hook=unicos)
                criado = acao.get("criado_em")
                if criado is None:
                    if estado in {"pendente", "aguarda_recibo"}:
                        raise ValueError("há ação legada em curso sem data de aceite")
                    continue
                if type(criado) not in (int, float) or not math.isfinite(criado) or criado > agora:
                    raise ValueError("ação sem data de aceite válida")
                if criado > janela:
                    continue
                if estado in {"pendente", "aguarda_recibo"}:
                    problemas["ação do host pendente"] += 1
                    continue
                if criado <= desde:
                    continue
                if estado not in {"executada", "recusada"} or acao.get("estado") != estado:
                    problemas["ação do host sem desfecho válido"] += 1
                    continue
                if caso_bruto is None:
                    problemas["ação do host sem caso persistido"] += 1
                    continue
                caso = json.loads(caso_bruto, object_pairs_hook=unicos)
                resultado = acao["resultado"]
                if not resultado or not any(
                    h.get("acao") == ident and h.get("estado") == estado
                    and h.get("resultado") == resultado
                    and criado <= h["em"] <= agora
                    for h in caso["historico"]
                ):
                    problemas["desfecho ausente no histórico do caso"] += 1
                if estado == "executada" and tipo == "operacao" and (
                    not operacao or operacao != resultado.get("operacao")
                ):
                    problemas["operação executada sem registro de efeito"] += 1
    except sqlite3.Error:
        raise ValueError("livro de retenção indisponível") from None
    return problemas


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--catalogo", type=Path, default=Path(__file__).with_name("rotinas.tsv"))
    p.add_argument("--banco", type=Path, required=True)
    p.add_argument("--janela", type=instante, required=True)
    p.add_argument("--evidencias", type=Path, required=True)
    args = p.parse_args()
    agora = datetime.now(timezone.utc)
    try:
        linha = next(r for r in catalogo(args.catalogo) if r["id"] == ROTINA)
        inicio = anterior(linha, args.janela)
        print(publicar(linha, args.janela, agora, args.evidencias,
                       lambda: conferir(args.banco, inicio.timestamp(),
                                        args.janela.timestamp(), agora.timestamp())))
    except (OSError, StopIteration, ValueError, KeyError, TypeError):
        p.exit(1, "coleta de retenção sem prova completa\n")


if __name__ == "__main__":
    main()
