#!/usr/bin/env python3
"""Gera o JSON privado da área a partir do clone local, pela saída padrão."""
import argparse
import json
import re
import sys
from pathlib import Path

CALENDARIO = Path("20-areas/JURIDICO-E-CONFORMIDADE.md")
CASO = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}-caso-[a-z0-9-]+[.]md")


def calendario(repo):
    texto = (repo / CALENDARIO).read_text(encoding="utf-8-sig")
    secoes = re.split(r"^## ", texto, flags=re.M)
    secao = next((s for s in secoes[1:] if s.startswith("2. Calendário de obrigações")), "")
    linhas = [re.split(r"(?<!\\)[|]", l.strip()[1:-1]) for l in secao.splitlines()
              if l.startswith("|") and l.rstrip().endswith("|")]
    if len(linhas) < 3 or any(len(l) != 7 for l in linhas):
        raise ValueError("Tabela do calendário ausente ou com colunas inesperadas")
    if [c.strip() for c in linhas[0][:6]] != ["#", "Obrigação", "Base", "Frequência / prazo", "Dono", "Prova guardada"]:
        raise ValueError("Cabeçalho do calendário mudou")
    if any(not linha[0].strip().isdigit() for linha in linhas[2:]):
        raise ValueError("Linha de obrigação sem número")
    def celulas(linha):
        return [c.strip().replace("**", "").replace(chr(96), "").replace("\\|", "|") for c in linha[1:]]
    return {"colunas": celulas(linhas[0]), "linhas": [celulas(l) for l in linhas[2:]],
            "nota": next((l.strip() for l in secoes[0].splitlines() if l.startswith("> 🟡")), "")
            .removeprefix("> ").replace("**", "")}


def gerar(repo):
    dossies = []
    registros = repo / "registros"
    if registros.resolve() != repo.resolve() / "registros" or (repo / CALENDARIO).resolve() != repo.resolve() / CALENDARIO:
        raise ValueError("Fontes jurídicas fora do caminho esperado")
    for arquivo in sorted(registros.iterdir(), reverse=True):
        if arquivo.is_symlink() or not arquivo.is_file() or not CASO.fullmatch(arquivo.name):
            continue
        titulo, _, texto = arquivo.read_text(encoding="utf-8-sig").strip().partition("\n")
        if not titulo.startswith("# ") or not texto.strip():
            raise ValueError(f"Dossiê sem título ou conteúdo: {arquivo.name}")
        dossies.append({"titulo": titulo[2:].strip(), "texto": texto.strip()})
    return {"calendario": calendario(repo), "dossies": dossies}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("repo", type=Path)
    args = cli.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(gerar(args.repo), ensure_ascii=False, indent=2))
