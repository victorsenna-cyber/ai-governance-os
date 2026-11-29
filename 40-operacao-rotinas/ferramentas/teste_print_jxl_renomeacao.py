# -*- coding: utf-8 -*-
"""teste_print_jxl_renomeacao.py — V-JXL-1 segue renomeação no git.

Pasta de cliente renomeada (clientes/Conta Exemplo -> clientes/Conta Exemplo - prospect) leva os PNG junto: o caminho muda, o
print não é novo. Repo temporário; commit antigo (antes de DESDE) e commit da renomeação (depois). Contraprova: PNG novo de
verdade, no mesmo commit da renomeação, reprova.

  python3 -X utf8 40-operacao-rotinas/ferramentas/teste_print_jxl_renomeacao.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import print_jxl as PJ   # noqa: E402

FALHAS = []


def caso(nome, cond, porque=""):
    if not cond:
        FALHAS.append(nome)
    print(("ok    " if cond else "FALHA ") + nome + ("" if cond else f": {porque}"))


def git(d, *a, quando=None):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    if quando:
        env.update(GIT_AUTHOR_DATE=quando, GIT_COMMITTER_DATE=quando)
    subprocess.run(["git", "-C", d, *a], check=True, capture_output=True, env=env)


def main():
    d = tempfile.mkdtemp(prefix="teste-jxl-")
    try:
        git(d, "init", "-q")
        antigo = os.path.join(d, "clientes", "Conta Exemplo", "01 - contexto", "prints-2026-10-12")
        os.makedirs(antigo)
        for i in range(3):
            with open(os.path.join(antigo, f"0{i}-print.png"), "wb") as f:
                f.write(b"\x89PNG" + bytes([i]) * 200)
        git(d, "add", "-A")
        git(d, "commit", "-q", "-m", "antigo", quando="2026-11-10T12:00:00-03:00")
        ok0, _ = PJ.conferir_gate(d)
        caso("sem renomeação: legado não reprova", ok0)
        git(d, "mv", "clientes/Conta Exemplo", "clientes/Conta Exemplo - prospect")
        git(d, "add", "-A")
        git(d, "commit", "-q", "-m", "renomeia a pasta", quando="2026-11-20T12:00:00-03:00")
        ok1, linhas = PJ.conferir_gate(d)
        caso("pasta renomeada: os PNG que só mudaram de caminho não são novos", ok1, "\n".join(linhas))
        novo = os.path.join(d, "clientes", "Conta Exemplo - prospect", "01 - contexto", "prints-2026-10-12", "09-novo.png")
        with open(novo, "wb") as f:
            f.write(b"\x89PNG" + b"\x07" * 300)
        git(d, "add", "-A")
        git(d, "commit", "-q", "-m", "print novo de verdade", quando="2026-11-20T13:00:00-03:00")
        ok2, linhas2 = PJ.conferir_gate(d)
        caso("print realmente novo, depois da renomeação, reprova", not ok2 and any("1 print" in x for x in linhas2), "\n".join(linhas2))
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print(f"\n{'0 falha(s)' if not FALHAS else str(len(FALHAS)) + ' falha(s): ' + '; '.join(FALHAS)}")
    return 1 if FALHAS else 0


if __name__ == "__main__":
    sys.exit(main())
