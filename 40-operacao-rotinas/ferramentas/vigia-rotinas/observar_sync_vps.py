"""Confere pelo vigia a agenda, o resultado do serviço e a revisão recebida no clone."""
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sem_janela  # noqa: F401  (no PC, todo filho sem janela)
import sys

from observar import publicar
from vigia_rotinas import unicos

ROTINA = "governanca-sync-vps"
IDADE_MAXIMA_S = 180


def propriedades(unidade, nomes):
    cmd = ["systemctl", "show", "--no-pager", "--property=" + ",".join(nomes), unidade]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=5, check=True)
    valores = dict(linha.split("=", 1) for linha in r.stdout.splitlines())
    if not all(valores.get(n) for n in nomes):
        raise ValueError("leitura incompleta do systemd")
    return valores


def conferir(agora, repo, recibo):
    timer = propriedades(ROTINA + ".timer", ("LoadState", "ActiveState", "UnitFileState"))
    if timer != {"LoadState": "loaded", "ActiveState": "active", "UnitFileState": "enabled"}:
        return Counter({"timer de sincronia inativo ou desabilitado": 1})
    if propriedades(ROTINA + ".service", ("Result",))["Result"] != "success":
        return Counter({"última execução da sincronia falhou": 1})
    doc = json.loads(recibo.read_bytes(), object_pairs_hook=unicos)
    remoto, em = doc["main"], doc["em"]
    if not isinstance(remoto, str) or not re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", remoto):
        raise ValueError("recibo sem revisão válida")
    if type(em) is not int or not 0 < em <= agora.timestamp():
        raise ValueError("recibo com horário inválido")
    if agora.timestamp() - em > IDADE_MAXIMA_S:
        return Counter({"sincronia sem confirmação recente da main": 1})
    git = ["git", "-C", str(repo)]
    ramo = subprocess.run(git + ["symbolic-ref", "-q", "HEAD"], capture_output=True, text=True, timeout=5)
    if ramo.returncode not in (0, 1):
        raise ValueError("clone indisponível")
    if ramo.stdout.strip() != "refs/heads/main":
        return Counter({"clone fora da main": 1})
    # A sessão pode ter avançado o HEAD depois do recibo.
    r = subprocess.run(git + ["merge-base", "--is-ancestor", remoto, "HEAD"], capture_output=True, timeout=5)
    if r.returncode == 1:
        return Counter({"main recebida ausente no clone": 1})
    if r.returncode:
        raise ValueError("revisão não verificável no clone")
    return Counter()


def main():
    evidencias = Path(os.environ.get("VIGIA_ESTADO", "/srv/ordens/vigia-entregas")) / "evidencias"
    agora = datetime.now(timezone.utc)
    try:
        publicar(ROTINA, evidencias, agora, lambda: conferir(
            agora, Path("/srv/governanca"), Path("/var/lib/governanca-sync-vps/ultima.json")))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        print("sincronia da VPS sem prova completa", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
