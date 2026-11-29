#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reserva de obra automática (26/11/2026). Hook do Claude Code; a reserva não depende de alguém lembrar (Regra Nº 1).

PreToolUse (Edit|Write|MultiEdit|NotebookEdit): arquivo sob 40-operacao-rotinas/ferramentas/ de um checkout que tem o
reserva_obra.py → reserva (ou renova) em nome desta sessão. Se outra sessão já tem a obra, o hook barra a edição
(saída 2) e diz de quem é. Fora desse caminho, ou num checkout sem reserva_obra.py, não faz nada.

Stop (--liberar-limpos): libera as reservas desta sessão cujo arquivo já está limpo (igual ao HEAD, sem nada no
índice), isto é, a obra já foi publicada ou descartada. O que ainda está sujo continua reservado (vence em 2 h sem edição).

Identidade: a mesma do reserva_obra.sessao() (MAESTRI_TERMINAL_ID, CODEX_THREAD_ID, CLAUDE_CODE_SESSION_ID,
OBRA_SESSAO; por fim o session_id do evento). Nome do agente: OBRA_AGENTE, se definido; no Maestri, o "You: name" do
`maestri list` (em cache por terminal); senão "sessão <8 primeiros do id>".

Mora no ~/.claude/settings.json do PC, porque as sessões do Maestri abrem em .maestri/roles/<id>/ e não carregam os
hooks do .claude/settings.json da raiz. Infra indisponível (livro ocupado além do prazo, git ausente) não barra a
edição: avisa no stderr e deixa seguir.
"""
import io, json, os, re, subprocess, sys, tempfile
from pathlib import Path

FERRAMENTAS = "40-operacao-rotinas/ferramentas"


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def topo_de(caminho):
    pasta = caminho.parent
    while not pasta.exists() and pasta != pasta.parent:
        pasta = pasta.parent
    r = git(pasta, "rev-parse", "--show-toplevel")
    return Path(r.stdout.strip()).resolve() if r.returncode == 0 and r.stdout.strip() else None


def modulo(topo):
    alvo = topo / FERRAMENTAS / "reserva_obra.py"
    if not alvo.is_file():
        return None
    sys.path.insert(0, str(alvo.parent))
    try:
        import reserva_obra
    finally:
        sys.path.pop(0)
    return reserva_obra


def nome_do_agente(evento):
    if os.environ.get("OBRA_AGENTE", "").strip():
        return os.environ["OBRA_AGENTE"].strip()
    terminal = os.environ.get("MAESTRI_TERMINAL_ID", "")
    if terminal and re.fullmatch(r"[0-9A-Za-z-]{8,64}", terminal):
        cache = Path(tempfile.gettempdir()) / f"maestri-nome-{terminal}.txt"
        try:
            nome = cache.read_text(encoding="utf-8").strip()
            if nome:
                return nome
        except OSError:
            pass
        try:
            saida = subprocess.run([os.environ.get("MAESTRI_CLI") or "maestri", "list"], capture_output=True,
                                   text=True, encoding="utf-8", errors="replace", timeout=10).stdout
            m = re.search(r'You:\s*\n\s*-\s*name:\s*"([^"]+)"', saida)
            if m:
                cache.write_text(m.group(1), encoding="utf-8")
                return m.group(1)
        except (OSError, subprocess.SubprocessError):
            pass
    ident = os.environ.get("MAESTRI_TERMINAL_ID") or os.environ.get("CLAUDE_CODE_SESSION_ID") or evento.get("session_id") or "?"
    return "sessão " + str(ident)[:8]


def alvo(evento):
    entrada = evento.get("tool_input") or {}
    valor = entrada.get("file_path") or entrada.get("notebook_path")
    if not valor:
        return None
    p = Path(valor)
    if not p.is_absolute():
        p = Path(evento.get("cwd") or os.getcwd()) / p
    return p.resolve()


def reservar(evento):
    caminho = alvo(evento)
    if caminho is None:
        return 0
    topo = topo_de(caminho)
    if topo is None:
        return 0
    try:
        relativo = caminho.relative_to(topo).as_posix()
    except ValueError:
        return 0
    if not relativo.startswith(FERRAMENTAS + "/"):
        return 0
    obra = modulo(topo)
    if obra is None:
        return 0
    identidade = obra.sessao(evento)
    try:
        relativo = obra.arquivo(topo, relativo)
        with obra.livro(topo) as db:
            obra.alterar(db, "reservar", [relativo], identidade, nome_do_agente(evento))
    except ValueError as e:
        if "reservado por" in str(e):
            print(f"Reserva de obra: {e}. Esta sessão não edita esse arquivo enquanto a reserva valer (até 2 h sem "
                  f"renovação). Combine com quem reservou (maestri ask) ou trabalhe numa worktree própria. "
                  f"Para ver as reservas: python {FERRAMENTAS}/reserva_obra.py listar", file=sys.stderr)
            return 2
        print(f"reserva de obra não feita ({e}); a edição segue sem reserva", file=sys.stderr)
        return 0
    except Exception as e:  # noqa: BLE001 — infra do hook nunca trava a edição
        print(f"reserva de obra indisponível ({type(e).__name__}: {e}); a edição segue sem reserva", file=sys.stderr)
        return 0
    return 0


def liberar_limpos(evento):
    topo = topo_de(Path(evento.get("cwd") or os.getcwd()) / "x")
    if topo is None:
        return 0
    obra = modulo(topo)
    if obra is None:
        return 0
    identidade = obra.sessao(evento)
    if not identidade:
        return 0
    try:
        with obra.livro(topo) as db:
            minhas = [c for (c,) in db.execute("SELECT caminho FROM obra WHERE sessao=?", (identidade,))]
            limpos = [c for c in minhas if not git(topo, "status", "--porcelain", "--", c).stdout.strip()]
            if limpos:
                obra.alterar(db, "liberar", limpos, identidade)
    except Exception as e:  # noqa: BLE001
        print(f"liberação de reservas não feita ({type(e).__name__}: {e})", file=sys.stderr)
        return 0
    if limpos:
        print("reservas liberadas (arquivo já publicado ou descartado): " + ", ".join(limpos), file=sys.stderr)
    return 0


def main():
    sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    try:
        evento = json.load(sys.stdin)
    except (ValueError, OSError):
        return 0
    if "--liberar-limpos" in sys.argv[1:]:
        return liberar_limpos(evento)
    return reservar(evento)


if __name__ == "__main__":
    sys.exit(main())
