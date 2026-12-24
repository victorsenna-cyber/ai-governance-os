"""Executável de root instalado fora do clone. Não aceita argumentos ou comandos no pedido."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import time

PERMITIDAS = frozenset({"vigia-entregas", "sonda-credenciais", "governanca-sync-vps",
                        "comercial-nao-para-boletim", "vigia-publicar-paineis", "l4-sinal"})
BASE = Path("/srv/ordens/checklist-diario")
HISTORICO = Path("/var/lib/checklist-reparo")


def solicitar(arquivo, historico, dia, executar=subprocess.run):
    # Nenhum conteúdo controla caminho, sufixo, opções ou executável.
    fd = os.open(arquivo, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(fd, "rb") as arq:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > 2048:
            raise ValueError
        pedido = json.loads(arq.read(2049))
    if (not isinstance(pedido, dict) or set(pedido) != {"dia", "unidades"} or pedido["dia"] != dia
            or not isinstance(pedido["unidades"], list) or not pedido["unidades"]
            or any(not isinstance(u, str) or u not in PERMITIDAS for u in pedido["unidades"])):
        raise ValueError
    erros = 0
    for nome in sorted(set(pedido["unidades"])):
        marcador = historico / (dia + "-" + nome)
        try:
            marcador.touch(mode=0o600, exist_ok=False)
        except FileExistsError:
            continue
        try:
            executar(["/usr/bin/systemctl", "restart", nome + ".timer"], check=True, timeout=10)
            executar(["/usr/bin/systemctl", "start", "--no-block", nome + ".service"], check=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            erros += 1
    return int(bool(erros))


def retomar(historico, agora, executar=subprocess.run):
    # Caminho separado do reparo de rotinas. A unidade é constante, sem entrada do coletor.
    # Espaço mínimo entre tentativas, nunca uma por dia: a segunda queda de 16/12 ficou sem religar por isso.
    marca = historico / "motor"
    if marca.exists() and 0 <= agora - marca.stat().st_mtime < 1500:
        return 0
    marca.touch(mode=0o600)
    os.utime(marca, (agora, agora))
    executar(["/usr/bin/systemctl", "restart", "checklist-diario.timer"], check=True, timeout=10)
    executar(["/usr/bin/systemctl", "start", "--no-block", "checklist-diario.service"], check=True, timeout=10)
    return 0


if __name__ == "__main__":
    hoje = datetime.now(timezone(timedelta(hours=-3))).date().isoformat()
    if sys.argv[1:] == ["--retomar"]:
        raise SystemExit(retomar(HISTORICO, time.time()))
    raise SystemExit(solicitar(BASE / "reparo.json", HISTORICO, hoje))
