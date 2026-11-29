"""Lê proveniência de fin.* em uma transação PostgreSQL somente leitura."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sem_janela  # noqa: F401  (no PC, todo filho sem janela)

from coletar_importacoes import ID_PORTAL
from vigia_rotinas import gravar, unicos

TIPOS = ("erp-receber", "erp-pagar")
SQL_ID = re.compile(r"[a-z_][a-z0-9_]{0,62}")


def referencia(texto):
    nomes = texto.split(":")
    if len(nomes) != 2 or not all(SQL_ID.fullmatch(n) for n in nomes):
        raise ValueError("informe tabela:coluna de proveniência em fin")
    return nomes


def consulta(receber, pagar):
    termos = []
    for tipo, nomes in zip(TIPOS, (receber, pagar), strict=True):
        tabela, coluna = referencia(nomes)
        termos.append(f"""
          SELECT '{tipo}' AS tipo, "{coluna}"::text AS origem, count(*) AS n
          FROM fin."{tabela}"
          WHERE "{coluna}" IS NOT NULL
          GROUP BY "{coluna}"
        """)
    return (
        "BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;\n"
        "SET LOCAL statement_timeout = '20s';\n"
        "SELECT coalesce(json_agg(r), '[]'::json) FROM ("
        + " UNION ALL ".join(termos) + ") AS r;\nCOMMIT;\n"
    )


def projetar(linhas, agora):
    by_type = {tipo: {} for tipo in TIPOS}
    by_id = {}
    for linha in linhas:
        tipo, ident, n = linha["tipo"], linha["origem"], linha["n"]
        if tipo not in by_type or not ID_PORTAL.fullmatch(ident) or type(n) is not int or n < 1 or ident in by_id:
            raise ValueError("proveniência de linha inválida ou ambígua")
        by_type[tipo][ident] = n
        by_id[ident] = n
    return dict(completa=True, observado_em=agora.isoformat(), tipos=list(TIPOS),
                linhas_por_importacao=by_id, linhas_por_tipo=by_type)


def coletar(servico, receber, pagar, saida, executar=subprocess.run):
    if not SQL_ID.fullmatch(servico) or receber == pagar:
        raise ValueError("serviço ou mapeamento de tabelas inválido")
    sql = consulta(receber, pagar)
    agora = datetime.now(timezone.utc)
    gravar(saida, json.dumps(dict(completa=False, observado_em=agora.isoformat(),
                                 tipos=list(TIPOS), linhas_por_importacao={})))
    proc = executar(["psql", "-X", "-qAt", "-w", "-v", "ON_ERROR_STOP=1", "--dbname", f"service={servico}"],
                    input=sql, text=True, encoding="utf-8", capture_output=True, timeout=30, check=False)
    if proc.returncode:
        raise ValueError("consulta de proveniência indisponível")
    dados = json.loads(proc.stdout, object_pairs_hook=unicos)
    if not isinstance(dados, list):
        raise ValueError("resultado de proveniência inválido")
    gravar(saida, json.dumps(projetar(dados, agora)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--servico", required=True)
    p.add_argument("--receber", required=True, help="tabela:coluna_fin_importacao")
    p.add_argument("--pagar", required=True, help="tabela:coluna_fin_importacao")
    p.add_argument("--saida", type=Path, required=True)
    args = p.parse_args()
    try:
        coletar(**vars(args))
    except (OSError, KeyError, TypeError, ValueError, subprocess.TimeoutExpired):
        p.exit(1, "prova de fin.* incompleta\n")


if __name__ == "__main__":
    main()
