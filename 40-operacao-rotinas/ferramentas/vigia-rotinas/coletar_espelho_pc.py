"""Executa o observador no PC e recebe somente a observação do espelho na casa."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sem_janela  # noqa: F401  (no PC, todo filho sem janela)
import sys

from observar import observar_espelho, publicar
from vigia_rotinas import gravar, instante, unicos

ROTINA = "governanca-backup"
MOTIVO = "referência ausente ou desatualizada no espelho"
CHAVE = hashlib.sha256(MOTIVO.encode()).hexdigest()[:16]
MAX_BYTES = 4096


def receber(evidencias, dados, agora):
    if len(dados) > MAX_BYTES:
        raise ValueError("observação excede o limite")
    doc = json.loads(dados, object_pairs_hook=unicos)
    requeridos = {"rotina", "janela", "observado_em", "completa", "itens"}
    if set(doc) != requeridos or doc["rotina"] != ROTINA or type(doc["completa"]) is not bool:
        raise ValueError("formato de observação inválido")
    janela = instante(doc["janela"]).astimezone(timezone.utc)
    em = instante(doc["observado_em"])
    if (janela.minute % 5 or janela.second or janela.microsecond
            or not janela <= em < janela + timedelta(minutes=5)
            or not agora - timedelta(minutes=30) <= em <= agora):
        raise ValueError("observação fora da janela de transporte")
    itens = doc["itens"]
    if not isinstance(itens, dict) or (itens and (set(itens) != {CHAVE} or not doc["completa"])):
        raise ValueError("achado desconhecido")
    if itens:
        achado = itens[CHAVE]
        if set(achado) != {"motivo", "n"} or achado["motivo"] != MOTIVO or type(achado["n"]) is not int or achado["n"] < 1:
            raise ValueError("achado de espelho inválido")
    destino = evidencias / ROTINA / janela.strftime("%Y%m%dT%H%MZ") / "observacao.json"
    gravar(destino, json.dumps(doc, ensure_ascii=False))
    return destino


def enviar(bare, evidencias, destino, identidade, known_hosts, executar=subprocess.run):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+@[A-Za-z0-9][A-Za-z0-9_.-]*", destino):
        raise ValueError("destino SSH inválido")
    agora = datetime.now(timezone.utc)
    janela = agora.replace(minute=(agora.minute // 5) * 5, second=0, microsecond=0)
    pasta = evidencias / ROTINA / janela.strftime("%Y%m%dT%H%MZ")
    completo = True
    try:
        publicar(ROTINA, evidencias, agora, lambda: observar_espelho(bare))
    except (ValueError, OSError, subprocess.TimeoutExpired):
        completo = False
    arq = pasta / "observacao.json"
    dados = arq.read_bytes()
    # Falha de relógio, leitura ou arquivo antigo para a mesma janela não vira confirmação.
    doc = json.loads(dados, object_pairs_hook=unicos)
    if instante(doc["observado_em"]) != agora or doc["completa"] is not completo:
        raise ValueError("arquivo local não pertence à execução")
    cmd = ["ssh", "-T", "-i", str(identidade.resolve()), "-o", "BatchMode=yes",
           "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=yes",
           "-o", f"UserKnownHostsFile={known_hosts.resolve()}", "-o", "ConnectTimeout=10", destino]
    proc = executar(cmd, input=dados, capture_output=True, timeout=25, check=False)
    if proc.returncode:
        raise ValueError("transporte rejeitou a observação")
    return completo


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="lado", required=True)
    r = sub.add_parser("receber")
    r.add_argument("--evidencias", type=Path, required=True)
    e = sub.add_parser("enviar")
    for nome in ("bare", "evidencias", "identidade", "known-hosts"):
        e.add_argument("--" + nome, type=Path, required=True)
    e.add_argument("--destino", required=True)
    args = vars(p.parse_args())
    lado = args.pop("lado")
    try:
        if lado == "receber":
            receber(args["evidencias"], sys.stdin.buffer.read(MAX_BYTES + 1), datetime.now(timezone.utc))
        elif not enviar(**args):
            p.exit(1, "observação sem cobertura, publicada no vigia\n")
    except (OSError, ValueError, TypeError, KeyError, subprocess.TimeoutExpired):
        p.exit(1, "prova de espelho indisponível\n")


if __name__ == "__main__":
    main()
