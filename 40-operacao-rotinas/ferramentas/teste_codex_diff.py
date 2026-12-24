#!/usr/bin/env python3
"""Exercita o CLI do codex_diff.py em um repositório temporário."""

import json
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from uuid import uuid4


SCRIPT = Path(__file__).with_name("codex_diff.py").resolve()
RASTREADO = "nota rastreável.txt"
NOVO = "edição nova.txt"
APAGADO = "arquivo apagado.txt"


def git(raiz, *argumentos):
    subprocess.run(["git", *argumentos], cwd=raiz, check=True)


def gravar_log(log, *entradas):
    texto = "".join(json.dumps(entrada, ensure_ascii=False) + "\n" for entrada in entradas)
    log.write_text(texto, encoding="utf-8")


def rodar(raiz, log, *argumentos):
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(SCRIPT), "--raiz", str(raiz), "--log", str(log), *argumentos],
        capture_output=True,
        encoding="utf-8",
    )


def checar(resultado, codigo, presentes=(), ausentes=()):
    assert resultado.returncode == codigo, (
        f"Saída esperada {codigo}, recebida {resultado.returncode}.\n"
        f"{resultado.stdout}{resultado.stderr}"
    )
    for trecho in presentes:
        assert trecho in resultado.stdout, f"Faltou {trecho!r}.\n{resultado.stdout}"
    for trecho in ausentes:
        assert trecho not in resultado.stdout, f"Trecho inesperado {trecho!r}.\n{resultado.stdout}"


def remover_somente_leitura(remover, caminho, erro):
    if not isinstance(erro[1], PermissionError):
        raise erro[1]
    Path(caminho).chmod(stat.S_IWRITE)
    remover(caminho)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raiz = Path(tempfile.gettempdir()) / f"teste-codex-diff-{uuid4().hex}"
    raiz.mkdir()
    try:
        git(raiz, "init", "-q")
        git(raiz, "config", "--local", "user.name", "Teste Codex Diff")
        git(raiz, "config", "--local", "user.email", "teste@example.com")
        git(raiz, "config", "--local", "core.autocrlf", "false")

        rastreado = raiz / RASTREADO
        apagado = raiz / APAGADO
        rastreado.write_text("texto original\n", encoding="utf-8")
        apagado.write_text("texto a apagar\n", encoding="utf-8")
        git(raiz, "add", "--", RASTREADO, APAGADO)
        git(raiz, "commit", "-q", "--no-gpg-sign", "-m", "Base do teste")
        rastreado.write_text("alteração rastreada\n", encoding="utf-8")
        apagado.unlink()
        (raiz / NOVO).write_text("primeira linha nova\nsegunda linha nova", encoding="utf-8")

        log = raiz / "CODEX.jsonl"
        escrita = {
            "quando": "2026-12-09T12:00:00-03:00",
            "perfil": "teste",
            "modelo": "modelo de teste",
            "modo": "escrita",
            "pasta": "pasta de teste",
            "escritas": ["pasta autorizada"],
            "tocados": [RASTREADO, NOVO],
            "proibidos": [],
            "saida": 0,
            "prompt": "Prompt de escrita",
        }
        leitura = dict(escrita, modo="leitura", prompt="Prompt de leitura")
        gravar_log(log, leitura, escrita)
        normal = rodar(raiz, log)
        somente_stat = rodar(raiz, log, "--so-stat")
        limitado = rodar(raiz, log, "--linhas", "1")
        alem_do_fim = rodar(raiz, log, "--indice", "9")

        gravar_log(log, leitura, dict(escrita, proibidos=[RASTREADO]))
        proibido = rodar(raiz, log)
        gravar_log(log, leitura)
        sem_escrita = rodar(raiz, log)
        antiga = dict(escrita, tocados=[APAGADO], prompt="Prompt antigo")
        del antiga["escritas"]
        gravar_log(log, antiga, leitura, escrita)
        anterior = rodar(raiz, log, "--indice", "2")

        casos = [
            (
                "diff completo do arquivo rastreado", normal, 0,
                (RASTREADO, "-texto original", "+alteração rastreada",
                 "Escritas: ['pasta autorizada']", "Prompt: Prompt de escrita"),
                ("Prompt de leitura",),
            ),
            (
                "arquivo novo com total e conteúdo", normal, 0,
                (f"{NOVO}\nNOVO (2 linhas)", "primeira linha nova", "segunda linha nova"), (),
            ),
            (
                "--so-stat omite o corpo do diff e o conteúdo novo", somente_stat, 0,
                (f"{RASTREADO} |", "NOVO (2 linhas)"),
                ("diff --git", "+alteração rastreada", "primeira linha nova"),
            ),
            ("caminho proibido é marcado", proibido, 1, (f"🔴 {RASTREADO}",), (f"🔴 {NOVO}",)),
            ("log sem entrada de escrita", sem_escrita, 2, (), ("Prompt de leitura",)),
            ("índice além do fim", alem_do_fim, 2, (), ("Prompt de escrita",)),
            (
                "--linhas limita a prévia do arquivo novo", limitado, 0,
                ("NOVO (2 linhas)", "primeira linha nova"), ("segunda linha nova",),
            ),
            (
                "índice anterior ignora leitura e mostra arquivo apagado e pasta histórica",
                anterior, 0,
                (f"{APAGADO}\nAPAGADO", "Escritas: pasta de teste", "Prompt: Prompt antigo"),
                ("Prompt de leitura", "Prompt de escrita"),
            ),
        ]
        aprovados = 0
        for nome, resultado, codigo, presentes, ausentes in casos:
            try:
                checar(resultado, codigo, presentes, ausentes)
            except AssertionError as erro:
                print(f"❌ {nome}: {erro}")
            else:
                print(f"✅ {nome}")
                aprovados += 1
        print(f"\nTotal: {aprovados}/{len(casos)} casos passaram.")
        return int(aprovados != len(casos))
    finally:
        shutil.rmtree(raiz, onerror=remover_somente_leitura)


if __name__ == "__main__":
    sys.exit(main())
