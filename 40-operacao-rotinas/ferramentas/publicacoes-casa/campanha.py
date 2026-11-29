"""Reserva durável antes de /fire; aceitação do executor e ativação da campanha têm recibos distintos."""
from hashlib import sha256
import http.client
import json
import os
from pathlib import PurePosixPath
import re


FILA = "40-operacao-rotinas/tarefas/fila/"
LIVRO = "controle-campanha.json"
TIPO = re.compile(rb"^tipo:[\t\v\f\r ]*campanha[\t\v\f\r ]*$", re.M)
ESTADO = re.compile(rb"^estado:[\t\v\f\r ]*fila[\t\v\f\r ]*$", re.M)


def desarmar(estado, sha, gravar, ler):
    p = estado / LIVRO
    livro = ler(p)
    if livro.get("armada") or not livro:
        livro.update(armada=False, cursor=sha)
        gravar(p, livro)


def candidatas(repo, antes, sha, git):
    git(repo, "merge-base", "--is-ancestor", antes, sha)
    novos = git(repo, "diff", "--name-only", "--diff-filter=A", "-z", antes, sha, "--", FILA)
    ids = set()
    for caminho in novos.split(b"\0"):
        if caminho:
            nome = caminho.decode("utf-8")
            if not (repo / nome).is_file() or (repo / nome).is_symlink():
                continue
            blob = git(repo, "show", sha + ":" + nome)
            if TIPO.search(blob) and ESTADO.search(blob):
                ids.add(PurePosixPath(nome).name.removesuffix(".md"))
    return sorted(ids)


def disparar(ids, token):
    corpo = json.dumps({"text": "tasks de campanha: " + " ".join(ids)}).encode()
    conn = http.client.HTTPSConnection("api.anthropic.com", timeout=60)
    try:
        conn.request("POST", "/v1/claude_code/routines/trig_01B4QBWpFSRkBeBKmZXptiuu/fire", body=corpo,
                     headers={"Authorization": "Bearer " + token, "Content-Type": "application/json",
                              "anthropic-version": "2023-06-01", "anthropic-beta": "experimental-cc-routine-2026-04-01"})
        resposta = conn.getresponse()
        return resposta.status, sha256(resposta.read()).hexdigest()
    finally:
        conn.close()


def conciliar(estado, operacao, decisao, prova, em, gravar, ler):
    if decisao not in ("aceito", "dispensado") or not re.fullmatch(r"[0-9a-f]{64}", prova):
        raise ValueError("decisao_ou_prova_invalida")
    p = estado / LIVRO
    livro = ler(p)
    reserva = livro.get("pendente")
    if not reserva or reserva["operacao"] != operacao:
        raise ValueError("reserva_divergente")
    reserva.update(conciliacao=decisao, prova_sha256=prova, em=em)
    if decisao == "aceito":
        livro["ultimo_aceite"] = reserva
    livro["ultima_conciliacao"] = reserva
    # A decisão encerra esta tentativa. Uma task nova exige autorização própria.
    livro["tarefas_aceitas_ou_encerradas"] = sorted(set(livro.get("tarefas_aceitas_ou_encerradas", [])).union(reserva["tarefas"]))
    livro["cursor"] = reserva["ate"]
    del livro["pendente"]
    gravar(p, livro)


def ciclo(repo, estado, sha, em, git, gravar, ler):
    if os.environ.get("PUBLICACOES_CAMPANHA_ATIVA") != "1":
        raise ValueError("campanha_desligada")
    p = estado / LIVRO
    livro = ler(p)
    if livro.get("pendente"):
        return dict(estado="aguarda_conciliacao", operacao=livro["pendente"]["operacao"])
    if not livro.get("armada"):
        livro.update(armada=True, cursor=sha)
        gravar(p, livro)
        return dict(estado="marco_inicial")
    antes = livro["cursor"]
    if antes == sha:
        return dict(estado="sem_mudanca")
    feitas = set(livro.get("tarefas_aceitas_ou_encerradas", []))
    ids = [i for i in candidatas(repo, antes, sha, git) if sha256(i.encode()).hexdigest() not in feitas]
    if not ids:
        livro["cursor"] = sha
        gravar(p, livro)
        return dict(estado="sem_task")
    token = os.environ.get("ROTINA_CAMPANHA_TOKEN", "").strip()
    if not token:
        raise ValueError("credencial_da_rotina_ausente")
    chaves = [sha256(i.encode()).hexdigest() for i in ids]
    operacao = sha256(json.dumps([antes, sha, chaves]).encode()).hexdigest()
    reserva = dict(operacao=operacao, de=antes, ate=sha, tarefas=chaves)
    livro["pendente"] = reserva
    gravar(p, livro)
    try:
        status, retorno = disparar(ids, token)
    except (OSError, http.client.HTTPException):
        return dict(estado="aguarda_conciliacao", operacao=operacao)
    reserva.update(http=status, retorno_sha256=retorno, em=em)
    if status != 200:
        gravar(p, livro)
        return dict(estado="aguarda_conciliacao", operacao=operacao, http=status)
    livro.update(cursor=sha, tarefas_aceitas_ou_encerradas=sorted(feitas.union(chaves)), ultimo_aceite=reserva)
    del livro["pendente"]
    gravar(p, livro)
    return dict(estado="ok", operacao=operacao, http=status, retorno_sha256=retorno, tarefas=len(ids))
