"""Reservas locais por arquivo e sessão. O livro pertence ao checkout, dentro do gitdir."""
import argparse
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import os
from pathlib import Path, PureWindowsPath
import sqlite3
import subprocess
import sys
import time

FERRAMENTAS = "40-operacao-rotinas/ferramentas"
VALIDADE = 2 * 3600


def sessao(evento=None):
    for nome in ("MAESTRI_TERMINAL_ID", "CODEX_THREAD_ID", "CLAUDE_CODE_SESSION_ID", "OBRA_SESSAO"):
        if valor := os.environ.get(nome):
            return nome + "/" + valor
    if evento and evento.get("session_id"):
        return "CLAUDE_CODE_SESSION_ID/" + str(evento["session_id"])
    return None


def arquivo(raiz, valor):
    relativo = Path(valor.replace("\\", "/"))
    if relativo.is_absolute() or PureWindowsPath(valor).drive or ".." in relativo.parts:
        raise ValueError("informe o caminho do arquivo a partir da raiz")
    pasta = raiz / FERRAMENTAS
    p = raiz / relativo
    if not p.is_relative_to(pasta) or p == pasta or p.is_dir() or p.resolve() != p:
        raise ValueError(f"esperado arquivo direto sob {FERRAMENTAS}: {valor}")
    if any(ord(c) < 32 or c == ":" for c in valor):
        raise ValueError("caminho inválido")
    return relativo.as_posix()


def chave(caminho):
    # Um mesmo checkout do PC pode ser aberto por Python do Windows ou pelo WSL.
    return caminho.replace("\\", "/").casefold()


@contextmanager
def livro(raiz):
    resultado = subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=raiz,
                               stdout=subprocess.PIPE, check=True)
    diretorio = Path(os.fsdecode(resultado.stdout.rstrip(b"\r\n")))
    # BEGIN IMMEDIATE ordena inclusive reserva contra git add/commit de outra sessão.
    with closing(sqlite3.connect(diretorio / "reservas-de-obra.sqlite3", timeout=120)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS obra (
            chave TEXT PRIMARY KEY, caminho TEXT NOT NULL, sessao TEXT NOT NULL,
            agente TEXT NOT NULL, renovada REAL NOT NULL)""")
        db.execute("DELETE FROM obra WHERE renovada <= ?", (time.time() - VALIDADE,))
        yield db


def alheias(db, identidade):
    return dict(db.execute("SELECT caminho,agente FROM obra WHERE sessao IS NOT ? ORDER BY caminho",
                           (identidade,)))


def alterar(db, operacao, caminhos, identidade, agente=None):
    if not identidade:
        raise ValueError("sessão sem identificador: defina OBRA_SESSAO nesta sessão")
    if operacao == "reservar" and (not agente or not agente.strip() or not agente.isprintable()):
        raise ValueError("informe o nome do agente")
    for caminho in caminhos:
        ident = chave(caminho)
        atual = db.execute("SELECT sessao,agente FROM obra WHERE chave=?", (ident,)).fetchone()
        if atual and atual[0] != identidade:
            raise ValueError(f"{caminho} reservado por {atual[1]}")
        if operacao != "reservar" and not atual:
            raise ValueError(f"sem reserva vigente: {caminho}")
        if operacao == "liberar":
            db.execute("DELETE FROM obra WHERE chave=?", (ident,))
        elif atual:
            db.execute("UPDATE obra SET renovada=? WHERE chave=?", (time.time(), ident))
        else:
            db.execute("INSERT INTO obra VALUES(?,?,?,?,?)", (ident, caminho, identidade, agente, time.time()))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="operacao", required=True)
    sub.add_parser("listar")
    for op in ("reservar", "renovar", "liberar"):
        cmd = sub.add_parser(op)
        if op == "reservar":
            cmd.add_argument("--agente", required=True)
        cmd.add_argument("arquivos", nargs="+")
    args = ap.parse_args()
    raiz = Path(__file__).resolve().parents[2]
    try:
        with livro(raiz) as db:
            if args.operacao == "listar":
                for caminho, agente, em in db.execute("SELECT caminho,agente,renovada FROM obra ORDER BY caminho"):
                    vence = datetime.fromtimestamp(em + VALIDADE, timezone.utc).isoformat(timespec="seconds")
                    renovada = datetime.fromtimestamp(em, timezone.utc).isoformat(timespec="seconds")
                    print(f"{caminho} · {agente} · reservada/renovada {renovada} · vence {vence}")
            else:
                caminhos = list(dict.fromkeys(arquivo(raiz, v) for v in args.arquivos))
                alterar(db, args.operacao, caminhos, sessao(), getattr(args, "agente", None))
                print(args.operacao, *caminhos, sep="\n")
    except (ValueError, OSError, sqlite3.Error, subprocess.CalledProcessError) as erro:
        ap.exit(1, f"reserva de obra: {erro}\n")


if __name__ == "__main__":
    main()
