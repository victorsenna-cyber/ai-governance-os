"""Confere a entrega local do dia sem executar a produção das rotinas."""
import argparse
import datetime as dt
import json
import re
from pathlib import Path

BRT = dt.timezone(dt.timedelta(hours=-3))
CALENDAR = "⚠️ Calendar NÃO entregue — rotina local sem conector · brief só em arquivo"
BLOCOS = ("O NÚMERO", "AS 3 DE HOJE", "ESPERANDO", "BLOCO SAGRADO", "MELHORIA", "HOJE NÃO")


def conferir_seguranca(pasta, agora):
    dados = json.loads((pasta / "seguranca/SINAIS.json").read_text(encoding="utf-8-sig"))
    if not isinstance(dados, dict):
        return "Formato inválido de SINAIS.json."
    em = dt.datetime.fromisoformat(dados.get("em") or "")
    if em.tzinfo is None or em.astimezone(BRT).date() != agora.date() or em > agora:
        return "SINAIS.json fora da data da rodada."
    itens = dados.get("itens")
    if not isinstance(itens, list) or not itens or any(
        not isinstance(i, dict) or not i.get("id") or i.get("estado") not in {"ok", "aberto", "nao_conferido"}
        for i in itens
    ):
        return "SINAIS.json sem itens válidos."
    return ""


def conferir_brief(pasta, agora):
    caminho = pasta / "rotinas" / f"BRIEF-{agora.date()}.md"
    linhas = (caminho.read_text(encoding="utf-8-sig").strip()).splitlines()
    titulos = [l[3:].strip() for l in linhas if l.startswith("## ")]
    if len(titulos) != len(BLOCOS) or any(
        not re.match(rf"(?:{n}\.\s*)?{re.escape(bloco)}(?:\s|$)", titulo, flags=re.I)
        for n, (bloco, titulo) in enumerate(zip(BLOCOS, titulos), 1)
    ):
        return "Brief sem os seis blocos na ordem."
    if len(linhas) > 40 or linhas[-1] != CALENDAR:
        return "Brief ultrapassa 40 linhas ou falta o fechamento do Calendar."
    return ""


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("rotina", choices=("seguranca", "brief"))
    args = ap.parse_args()
    conferir = conferir_seguranca if args.rotina == "seguranca" else conferir_brief
    try:
        falha = conferir(Path(__file__).resolve().parents[1], dt.datetime.now(BRT))
    except (OSError, ValueError, TypeError) as exc:
        falha = f"Entrega ausente ou ilegível ({type(exc).__name__})."
    print(falha or "Entrega do dia verificada.")
    return bool(falha)


if __name__ == "__main__":
    raise SystemExit(main())
