#!/usr/bin/env python3
"""Mostra as alterações atuais dos caminhos registrados por uma chamada do Codex."""

import argparse
import json
import subprocess
import sys
from pathlib import Path


def carregar_escritas(log):
    escritas = []
    try:
        with log.open(encoding="utf-8") as arquivo:
            for linha in arquivo:
                if linha.strip():
                    entrada = json.loads(linha)
                    if entrada.get("modo") == "escrita":
                        escritas.append(entrada)
    except FileNotFoundError:
        pass
    return escritas


def git(raiz, *argumentos):
    return subprocess.run(
        [
            "git", "--no-optional-locks", "--literal-pathspecs",
            "-c", "core.quotepath=false", "-c", "color.ui=false", *argumentos,
        ],
        cwd=raiz,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )


def mostrar_caminho(raiz, caminho, proibidos, args, base=None):
    prefixo = "🔴 " if caminho in proibidos else ""
    print(f"\n{prefixo}{caminho}")
    arquivo = raiz / caminho
    if not arquivo.exists() and not arquivo.is_symlink():
        print("APAGADO")
        return

    rastreado = git(raiz, "ls-files", "--", caminho).stdout
    if rastreado:
        # 09/12/2026: contra a base da chamada (head_antes), o que outra sincronia já commitou também aparece
        diff = ("diff", "--no-ext-diff", "--no-textconv", *((base,) if base else ()))
        print(git(raiz, *diff, "--stat", "--", caminho).stdout, end="")
        if not args.so_stat:
            print(git(raiz, *diff, "--", caminho).stdout, end="")
        return

    primeiras = []
    total = 0
    with arquivo.open(encoding="utf-8", errors="replace") as texto:
        for total, linha in enumerate(texto, 1):
            if not args.so_stat and total <= args.linhas:
                primeiras.append(linha)
    print(f"NOVO ({total} linhas)")
    for linha in primeiras:
        print(linha.rstrip("\n"))


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raiz", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--log", type=Path)
    parser.add_argument("--indice", type=int, default=1)
    parser.add_argument("--so-stat", action="store_true")
    parser.add_argument("--linhas", type=int, default=200)
    args = parser.parse_args()
    if args.indice < 1:
        parser.error("--indice deve ser maior ou igual a 1")
    if args.linhas < 0:
        parser.error("--linhas deve ser maior ou igual a 0")

    log = args.log if args.log is not None else args.raiz / "40-operacao-rotinas/tokens/CODEX.jsonl"
    escritas = carregar_escritas(log)
    if args.indice > len(escritas):
        print(f"Nenhuma entrada de escrita para o índice {args.indice}.", file=sys.stderr)
        return 2

    entrada = escritas[-args.indice]
    print(f"Quando: {entrada['quando']}")
    print(f"Perfil: {entrada['perfil']}")
    print(f"Modelo: {entrada['modelo']}")
    print(f"Pasta: {entrada['pasta']}")
    print(f"Escritas: {entrada.get('escritas', entrada['pasta'])}")
    print(f"Saída: {entrada['saida']}")
    print(f"Prompt: {entrada['prompt']}")

    proibidos = set(entrada["proibidos"])
    for caminho in entrada["tocados"]:
        mostrar_caminho(args.raiz, caminho, proibidos, args, entrada.get("head_antes"))
    return int(bool(proibidos))


if __name__ == "__main__":
    sys.exit(main())
