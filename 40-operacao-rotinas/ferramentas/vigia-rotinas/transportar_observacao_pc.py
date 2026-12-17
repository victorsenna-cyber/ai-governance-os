"""Transporta as observações já conciliadas dos leitores do PC."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
try:
    import sem_janela  # noqa: F401  (no PC, todo filho sem janela)
except ImportError:  # o receptor da VPS (/opt/vigia-observacoes-pc) leva este arquivo sem o sem_janela
    pass
import sys
from tempfile import NamedTemporaryFile

from vigia_rotinas import BRT, catalogo, instante, janelas, unicos

ROTINAS = frozenset({
    "amostra-revisao",
    "trafego-painel",
    "t-2026-10-27-001",
    "t-2026-11-03-001",
    "t-2026-11-09-001",
    "t-2026-11-09-003",
    "t-2026-11-09-006",
    "t-2026-11-09-020",
    "t-2026-11-10-016",
    "t-2026-11-12-010",
    "t-2026-11-20-901",
})
MOTIVOS = {
    hashlib.sha256(m.encode()).hexdigest()[:16]: m for m in (
        "entrega obrigatória sem obrigação na origem",
        "obrigação ausente no destino",
        "versão divergente no destino",
        "entrega sem conjunto completo de provas",
    )
}
MAX_BYTES = 4096
IDADE_MAXIMA = timedelta(minutes=30)
CAMPOS = {"rotina", "janela", "observado_em", "completa", "itens"}


def ler_dados(dados):
    if len(dados) > MAX_BYTES:
        raise ValueError("observação excede o limite")
    doc = json.loads(dados.decode("utf-8"), object_pairs_hook=unicos)
    if not isinstance(doc, dict) or set(doc) != CAMPOS:
        raise ValueError("formato de observação inválido")
    return doc


def validar(dados, linhas, agora, *, permitidas=ROTINAS):
    doc = ler_dados(dados)
    rotina = doc["rotina"]
    if not isinstance(rotina, str) or rotina not in permitidas:
        raise ValueError("rotina fora da lista autorizada")
    linha = linhas[rotina]
    if linha["modo"] != "vigiar" or linha["adaptador"] != "conciliar":
        raise ValueError("rotina sem conciliação no catálogo")
    janela = instante(doc["janela"])
    em = instante(doc["observado_em"])
    if janela not in janelas(linha, janela.astimezone(BRT).date()):
        raise ValueError("janela fora do catálogo")
    if (not janela <= em <= janela + timedelta(minutes=int(linha["tolerancia_min"]))
            or not agora - IDADE_MAXIMA <= em <= agora):
        raise ValueError("observação fora da janela de transporte")
    itens = doc["itens"]
    if (type(doc["completa"]) is not bool or not isinstance(itens, dict)
            or not doc["completa"] and itens):
        raise ValueError("cobertura ou achados inválidos")
    for chave, achado in itens.items():
        if (chave not in MOTIVOS or not isinstance(achado, dict) or set(achado) != {"motivo", "n"}
                or achado["motivo"] != MOTIVOS[chave] or type(achado["n"]) is not int or achado["n"] < 1):
            raise ValueError("achado fora do contrato do conciliador")
    return doc, janela, em


def caminho(evidencias, rotina, janela):
    chave = janela.astimezone(timezone.utc).strftime("%Y%m%dT%H%MZ")
    return evidencias / rotina / chave / "observacao.json"


def ler_arquivo(arq):
    with arq.open("rb") as f:
        return f.read(MAX_BYTES + 1)


def gravar_publicavel(arq, dados):
    with NamedTemporaryFile(dir=arq.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(dados)
            f.flush()
            if os.name == 'posix':
                os.fchmod(f.fileno(), 0o640)
            os.fsync(f.fileno())
            f.close()
            os.replace(tmp, arq)
        finally:
            tmp.unlink(missing_ok=True)


def conferir_recibo(recibo, dados, doc):
    if (not isinstance(recibo, dict) or set(recibo) != {"rotina","janela","sha256","recebido_em"}
            or recibo["rotina"] != doc["rotina"]
            or recibo["janela"] != instante(doc["janela"]).astimezone(timezone.utc).isoformat()
            or recibo["sha256"] != hashlib.sha256(dados).hexdigest()):
        raise ValueError("recibo incompatível com a observação")
    em = instante(recibo["recebido_em"])
    if em.isoformat() != recibo["recebido_em"] or em < instante(doc["observado_em"]):
        raise ValueError("horário de recebimento inválido")


def confirmar_recibo(arq, dados, doc, agora):
    caminho = arq.with_name("recibo.json")
    if caminho.is_symlink():
        raise ValueError("destino de recibo inválido")
    try:
        recibo = json.loads(ler_arquivo(caminho), object_pairs_hook=unicos)
        conferir_recibo(recibo, dados, doc)
        return recibo
    except (FileNotFoundError, ValueError, KeyError, TypeError):
        pass
    recibo = dict(rotina=doc["rotina"], janela=instante(doc["janela"]).astimezone(timezone.utc).isoformat(),
                  sha256=hashlib.sha256(dados).hexdigest(), recebido_em=agora.astimezone(timezone.utc).isoformat())
    gravar_publicavel(caminho, json.dumps(recibo).encode())
    return recibo


def receber(evidencias, dados, linhas, agora, *, permitidas=ROTINAS, confirmar=None):
    import fcntl

    doc, janela, em = validar(dados, linhas, agora, permitidas=permitidas)
    arq = caminho(evidencias, doc["rotina"], janela)
    raiz_rotina = arq.parent.parent
    if raiz_rotina.is_symlink() or not raiz_rotina.is_dir():
        raise ValueError("pasta da rotina não provisionada")
    try:
        arq.parent.mkdir(mode=0o750)
    except FileExistsError:
        pass
    # O diretório da janela serializa reenvios sem criar outro artefato.
    fd = os.open(arq.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        pasta = os.fstat(fd)
        if (pasta.st_gid != raiz_rotina.stat().st_gid
                or pasta.st_mode & (stat.S_ISGID | stat.S_IRGRP | stat.S_IXGRP) != 0o2050):
            raise ValueError("janela sem o grupo e as permissões provisionados")
        if arq.is_symlink():
            raise ValueError("observação existente não é um arquivo direto")
        try:
            bytes_anteriores = ler_arquivo(arq)
            anterior = ler_dados(bytes_anteriores)
        except FileNotFoundError:
            anterior = None
        regravar = True
        if anterior is not None and instante(anterior["observado_em"]) >= em:
            if anterior != doc:
                raise ValueError("observação anterior ou conflitante com a já recebida")
            existente = arq.stat()
            regravar = (bytes_anteriores != dados or existente.st_gid != pasta.st_gid
                        or stat.S_IMODE(existente.st_mode) != 0o640)
        if regravar:
            gravar_publicavel(arq, dados)
        confirmar_recibo(arq, dados, doc, agora)
        return confirmar(arq) if confirmar is not None else arq
    finally:
        os.close(fd)


def enviar(arq, rotina, janela, linhas, agora, destino, identidade, known_hosts, executar=subprocess.run):
    if not re.fullmatch(r"coletor@[A-Za-z0-9][A-Za-z0-9_.-]*", destino):
        raise ValueError("destino SSH inválido")
    dados = ler_arquivo(arq)
    doc, observada, _ = validar(dados, linhas, agora)
    if doc["rotina"] != rotina or observada != janela:
        raise ValueError("arquivo local pertence a outra rotina ou janela")
    arquivo_hosts = known_hosts.resolve().as_posix()
    cmd = ["ssh", "-T", "-i", str(identidade.resolve()), "-o", "BatchMode=yes",
           "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=yes",
           "-o", f'UserKnownHostsFile="{arquivo_hosts}"', "-o", "ConnectTimeout=10", destino]
    proc = executar(cmd, input=dados, capture_output=True, timeout=25, check=False)
    if proc.returncode:
        raise ValueError("transporte rejeitou a observação")
    if not proc.stdout or len(proc.stdout) > MAX_BYTES:
        raise ValueError("recibo ausente ou grande")
    recibo = json.loads(proc.stdout, object_pairs_hook=unicos)
    conferir_recibo(recibo, dados, doc)
    gravar_publicavel(arq.with_name("recibo-transporte.json"), json.dumps(recibo).encode())


def janelas_transportaveis(linha, agora):
    inicio = agora - timedelta(minutes=int(linha["tolerancia_min"])) - IDADE_MAXIMA
    dia = inicio.astimezone(BRT).date()
    while dia <= agora.astimezone(BRT).date():
        yield from (janela for janela in janelas(linha, dia) if inicio <= janela <= agora)
        dia += timedelta(days=1)


def encaminhar_checklist(dados):
    # A cópia isolada do receptor não importa código do clone. O serviço confere tudo novamente.
    import socket
    doc = json.loads(dados, object_pairs_hook=unicos)
    if type(doc.get("checklist")) is not int or doc["checklist"] not in (1, 2, 3):
        raise ValueError
    if doc["checklist"] == 1 and set(doc) == {"checklist", "tarefas"}:
        itens = doc["tarefas"]
        if itens is not None and (not isinstance(itens, list) or not 1 <= len(itens) <= 512 or any(
                not isinstance(t, list) or len(t) != 5 or any(type(n) is not int for n in t) for t in itens)):
            raise ValueError
    elif set(doc) != {"checklist"}:
        raise ValueError
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        sock.settimeout(5)
        sock.connect("/run/checklist-pc.sock")
        sock.sendall(dados)
        sock.shutdown(socket.SHUT_WR)
        resposta = json.loads(sock.makefile("rb").read(256))
        if type(resposta) is not bool and not (isinstance(resposta, list) and len(resposta) == 4
                                               and all(type(n) is int for n in resposta)):
            raise ValueError
        print(json.dumps(resposta))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--catalogo", type=Path, default=Path(__file__).with_name("rotinas.tsv"))
    sub = p.add_subparsers(dest="lado", required=True)
    r = sub.add_parser("receber")
    r.add_argument("--evidencias", type=Path, required=True)
    e = sub.add_parser("enviar")
    e.add_argument("--rotina", choices=sorted(ROTINAS), action="append", required=True)
    for nome in ("evidencias", "identidade", "known-hosts"):
        e.add_argument("--" + nome, type=Path, required=True)
    e.add_argument("--destino", required=True)
    a = p.parse_args()
    agora = datetime.now(timezone.utc)
    erros = (OSError, ValueError, OverflowError, KeyError, TypeError, subprocess.TimeoutExpired)
    try:
        linhas = {r["id"]: r for r in catalogo(a.catalogo)}
        if a.lado == "receber":
            if os.environ.get("SSH_ORIGINAL_COMMAND"):
                raise ValueError("o receptor recebe somente stdin")
            os.umask(0o027)
            dados = sys.stdin.buffer.read(65537)
            if len(dados) > 65536:
                raise ValueError
            doc = json.loads(dados, object_pairs_hook=unicos)
            if isinstance(doc, dict) and "checklist" in doc:
                return encaminhar_checklist(dados)
            def devolver(arq):
                sys.stdout.buffer.write(ler_arquivo(arq.with_name("recibo.json")) + b"\n")
            receber(a.evidencias, dados, linhas, agora, confirmar=devolver)
            return
        falhas = 0
        for rotina in dict.fromkeys(a.rotina):
            linha = linhas[rotina]
            tolerancia = timedelta(minutes=int(linha["tolerancia_min"]))
            for janela in janelas_transportaveis(linha, agora):
                arq = caminho(a.evidencias, rotina, janela)
                if agora > janela + tolerancia and not arq.is_file():
                    continue
                try:
                    enviar(arq, rotina, janela, linhas, agora, a.destino, a.identidade, a.known_hosts)
                except erros:
                    falhas += 1
                    print(f"{rotina} {janela.isoformat()} sem observação aceita", file=sys.stderr)
        if falhas:
            p.exit(1)
    except erros:
        p.exit(1, "observação do PC rejeitada\n")


if __name__ == "__main__":
    main()
