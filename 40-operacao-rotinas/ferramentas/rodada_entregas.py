"""Rodadas da rotina `producao-entregaveis` (nuvem): diz se a última foi feita, se falta ou se parou no meio.

16/12/2026: as rodadas das 07h30 e das 13h30 BSB bateram no limite de uso antes do primeiro passo, e ninguém soube.
A rotina agora tem dois horários de repescagem. Toda rodada começa por `--situacao` e termina por `--fechar`.
O registro é o `tarefas/triagem/VARREDURA-<AAAA-MM-DD-HHMM>.md` (hora UTC) com a linha de fechamento.

    python3 rodada_entregas.py --situacao   DEVIDA | RETOMAR <arquivo> | EM CURSO | FEITA
    python3 rodada_entregas.py --fechar     carimba o fim no registro da rodada (cria o registro se não houver)
"""
import argparse
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
import re
import subprocess

UTC = timezone.utc
TRIAGEM = Path(__file__).resolve().parents[1] / "tarefas/triagem"
HORARIOS = (time(7, 30), time(10, 30), time(16, 30))      # UTC: 04h30, 07h30 e 13h30 BSB
REPESCAGENS = (time(12, 30), time(18, 30))                # UTC: 09h30 e 15h30 BSB, depois da virada do limite de uso
FOLGA = timedelta(minutes=45)                             # o que a repescagem tem para terminar antes de virar achado
VIVA = timedelta(minutes=40)                              # rodada aberta que publicou há menos disso ainda está rodando
INICIO = datetime(2026, 12, 17, 19, tzinfo=UTC)           # antes daqui o registro não levava fechamento
FECHO = "> ✅ Rodada fechada: "


def marcos(agora, dias=2):
    """Horários normais já passados, do mais novo para o mais antigo."""
    agora = agora.astimezone(UTC)
    todos = (datetime.combine(agora.date() - timedelta(days=d), h, UTC) for d in range(dias + 1) for h in HORARIOS)
    return sorted((m for m in todos if m <= agora), reverse=True)


def registros(pasta=TRIAGEM):
    """[(hora, arquivo, fechada)] em ordem de hora."""
    saida = []
    for arq in Path(pasta).glob("VARREDURA-*.md"):
        m = re.fullmatch(r"VARREDURA-(\d{4}-\d\d-\d\d-\d{4})", arq.stem)
        try:
            hora = datetime.strptime(m[1], "%Y-%m-%d-%H%M").replace(tzinfo=UTC) if m else None
        except ValueError:
            hora = None
        if hora:
            saida.append((hora, arq, hora < INICIO or FECHO in arq.read_text(encoding="utf-8")))
    return sorted(saida)


def ultima_publicacao(pasta=TRIAGEM):
    """Última publicação de uma máquina da nuvem, ou None."""
    r = subprocess.run(["git", "log", "-1", "--format=%ct", "--fixed-strings", "--grep=sync (vm)"],
                       cwd=pasta, capture_output=True, text=True)
    return datetime.fromtimestamp(int(r.stdout), UTC) if r.returncode == 0 and r.stdout.strip() else None


def situacao(agora, pasta=TRIAGEM, publicou=ultima_publicacao):
    marco = marcos(agora)[0]
    desta = [r for r in registros(pasta) if marco - timedelta(minutes=5) <= r[0] <= agora]
    if any(fechada for _, _, fechada in desta):
        return "FEITA", None
    if not desta:
        return "DEVIDA", None
    viva = publicou(pasta)
    if viva and agora - viva < VIVA:
        return "EM CURSO", desta[-1][1]
    return "RETOMAR", desta[-1][1]


def perdidas(agora, pasta=TRIAGEM, desde=timedelta(days=1)):
    """Horários das últimas 24 h sem rodada fechada, nem na própria hora nem numa rodada depois. Só depois da repescagem."""
    feitas = [hora for hora, _, fechada in registros(pasta) if fechada]
    saida = []
    for marco in marcos(agora):
        if marco < agora - desde:
            continue
        prazo = next(p for d in (0, 1) for h in REPESCAGENS
                     if (p := datetime.combine(marco.date() + timedelta(days=d), h, UTC)) > marco) + FOLGA
        if agora >= prazo and not any(hora >= marco - timedelta(minutes=5) for hora in feitas):
            saida.append(marco)
    return saida


def fechar(agora, pasta=TRIAGEM):
    marco = marcos(agora)[0]
    desta = [r for r in registros(pasta) if r[0] >= marco - timedelta(minutes=5)]
    if desta:
        _, arq, fechada = desta[-1]
        if fechada and FECHO in arq.read_text(encoding="utf-8"):
            return arq
    else:
        arq = Path(pasta) / f"VARREDURA-{agora.astimezone(UTC):%Y-%m-%d-%H%M}.md"
        arq.write_text(f"# VARREDURA DE PROMESSAS · {agora.astimezone(UTC):%d/%m/%Y, %Hh%M} UTC\n", encoding="utf-8", newline="\n")
    with arq.open("a", encoding="utf-8", newline="\n") as saida:
        saida.write(f"\n{FECHO}{agora.astimezone(UTC):%Y-%m-%d %H:%M} UTC.\n")
    return arq


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    modo = ap.add_mutually_exclusive_group(required=True)
    modo.add_argument("--situacao", action="store_true")
    modo.add_argument("--fechar", action="store_true")
    a = ap.parse_args()
    agora = datetime.now(UTC)
    if a.fechar:
        print("rodada fechada:", fechar(agora).name)
        return
    estado, arq = situacao(agora)
    print(estado + (f" {arq.name}" if arq else ""))


if __name__ == "__main__":
    main()
