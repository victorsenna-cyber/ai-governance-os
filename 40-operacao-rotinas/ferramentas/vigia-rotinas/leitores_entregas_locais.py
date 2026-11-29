"""Coteja cards elegíveis com o resultado versionado e a etapa registrada."""
import argparse
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
import re
import subprocess
import sem_janela  # noqa: F401  (no PC, todo filho sem janela)

from leitores_fila_local import ID, PASTAS, TAREFAS, em_janela, fotografia, frontmatter, mtime
from leitores_medicoes_locais import fotografia_task, modulo
from leitores_publicacao import caminho_relativo, digest_arq, git, validar_revisao
from leitores_trabalho import chave_local
from leitores_vigia import digest, exportar, item_destino, item_origem
from vigia_rotinas import BRT, catalogo, instante

N0 = "n0-pontuais"
PRODUCAO = "producao-entregaveis"
MEDICAO = "t-2026-10-27-001"
FIM = re.compile(r"^- (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) · fim · nível (N\d) · \d+s · ok · .*"
                 r"verificação: (True|sem) → (entregue|revisao)$", re.M)
TOKENS = re.compile(r"^\| \*\*total\*\* \| ([\d.]+) \| ([\d.]+) \| ([\d.]+) \| ([\d.]+) \| ([\d.]+) \|", re.M)
CONTEXTO = re.compile(r"\*\*total: ([\d.]+) caracteres \(~[\d.]+ tokens\)\*\*")


def n0_devidos(repo, ref, janela):
    fila = fotografia(repo, ref, ("fila",))
    entregues = fotografia(repo, ref, ("entregue",))
    for fm in fila.values():
        if fm.get("nivel_minimo") != "N0" or fm.get("estado") != "pronta" or fm.get("recorrencia"):
            continue
        if not fm.get("comando"):
            continue
        if any(d.strip() not in entregues for d in fm.get("depende_de", "").split(",") if d.strip()):
            continue
        if data := fm.get("agendada_para"):
            dt = datetime.fromisoformat(data)
            if (dt if dt.utcoffset() is not None else dt.replace(tzinfo=BRT)) > janela:
                continue
        yield fm


def producao_devida(repo, ref):
    validar_revisao(repo, ref)
    if (git(repo, "rev-parse", "HEAD").decode().strip() != ref
            or git(repo, "--no-optional-locks", "status", "--porcelain", "--untracked-files=all")):
        raise ValueError("fila de produção exige cópia limpa anterior à rodada")
    m = modulo(repo, "entregaveis")
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        if m.fila(como_json=True) != 0:
            raise ValueError("fila de produção indisponível")
    dados = json.loads(buffer.getvalue())
    for candidato in dados:
        ident = candidato["id"]
        if not ID.fullmatch(ident):
            raise ValueError("ID inválido na fila de produção")
        caminho = caminho_relativo(candidato["arquivo"])
        if caminho.as_posix() != f"{TAREFAS}/fila/{ident}.md":
            raise ValueError("card de produção fora da fila")
        yield frontmatter((repo / caminho).read_text("utf-8-sig"), caminho)


def desfecho(repo, esperado, rotina, janela, agora, chave, inicio=None):
    ident = esperado["id"]
    caminhos = [p for pasta in PASTAS if (p := repo / TAREFAS / pasta / (ident + ".md")).is_file()]
    if len(caminhos) > 1:
        raise ValueError("card encontrado em mais de uma etapa")
    if not caminhos:
        return None
    caminho, = caminhos
    if not caminho.resolve().is_relative_to(repo.resolve()):
        raise ValueError("card de resultado fora do repositório")
    txt = caminho.read_text("utf-8-sig")
    fm = frontmatter(txt, caminho)
    if fm.get("saida") != esperado.get("saida"):
        return None
    # O despachante registra desfecho e o resultado da verificação no Log.
    log = txt.rpartition("\n## Log")[2]
    validos = []
    for m in FIM.finditer(log):
        em = datetime.strptime(m[1], "%Y-%m-%d %H:%M").replace(tzinfo=BRT)
        if not em_janela(em, janela, agora, inicio) or m[4] != caminho.parent.name:
            continue
        if rotina == N0 and (m[2] != "N0" or m[4] != "entregue"
                             or esperado.get("verificacao") and m[3] != "True"):
            continue
        validos.append((em, m.group(0)))
    if not validos:
        return None
    rel = caminho_relativo(fm["saida"])
    if len(rel.parts) < 2:
        raise ValueError("a saída do card não identifica um artefato específico")
    arq = (repo / rel).resolve()
    if not arq.is_relative_to(repo.resolve()):
        raise ValueError("saída fora do repositório")
    if not arq.is_file() or arq.stat().st_size == 0 or not em_janela(mtime(arq), janela, agora, inicio):
        return None
    em, fato = max(validos)
    sha = digest_arq(arq)
    chaves = ("artefato_da_task", "revisao_validada") if rotina == N0 else ("arquivo_versionado", "revisao_da_entrega")
    return max(mtime(arq), em), {chaves[0]: sha, chaves[1]: digest(ident, fato, sha, chave=chave)}


def medicao_esperada(repo):
    tokens = modulo(repo, "medir-tokens")
    chamadas, _, _ = tokens.ler(14)
    if not chamadas:
        raise ValueError("medição de tokens sem amostra confirmada")
    totais = (len(chamadas), *(sum(r["uso"][k] for r in chamadas) for k in tokens.CAMPOS))
    m = modulo(repo, "medir-contexto")
    return totais, m.medir(repo)["total"]


def medicao_entregue(repo, janela, agora, chave, inicio=None):
    local = janela.astimezone(BRT)
    ano, semana, _ = local.isocalendar()
    arq = repo / f"40-operacao-rotinas/tokens/SEMANA-{ano}-S{semana:02d}.md"
    if not arq.is_file() or not em_janela(mtime(arq), janela, agora, inicio):
        return None
    texto = arq.read_text("utf-8-sig")
    base = re.match(r"# TOKENS — 14 dias até (\d{2}/\d{2}/\d{4} \d{2}:\d{2})", texto)
    if not base:
        return None
    horario = datetime.strptime(base[1], "%d/%m/%Y %H:%M").replace(tzinfo=BRT)
    if not em_janela(horario, janela, agora, inicio):
        return None
    total = TOKENS.search(texto)
    contexto = CONTEXTO.search(texto)
    if not total or not contexto:
        return None
    for pasta in ("entregue", "revisao"):
        task = repo / TAREFAS / pasta / (MEDICAO.upper() + ".md")
        if not task.is_file():
            continue
        registro = task.read_text("utf-8-sig").rpartition("\n## Log")[2]
        for m in FIM.finditer(registro):
            em = datetime.strptime(m[1], "%Y-%m-%d %H:%M").replace(tzinfo=BRT)
            if em_janela(em, janela, agora, inicio) and m[2] == "N0" and m[3] == "True":
                prefixo = f"- {m[1]} · verificação:"
                prova = next((l for l in registro[m.end():].splitlines()
                              if l.startswith(prefixo) and "nada a propagar" in l), None)
                if prova:
                    medida = (tuple(int(x.replace(".", "")) for x in total.groups()),
                              int(contexto[1].replace(".", "")))
                    return medida, max(em, mtime(arq)), {
                        "medicao_de_contexto": digest_arq(arq),
                        "propagacao_confirmada": digest(prova, chave=chave),
                    }
    return None


def ler(repo_pre, repo, ref, rotina, lado, janela, agora, chave, inicio=None):
    if rotina == MEDICAO:
        ident = digest(MEDICAO, janela.isoformat())
        if lado == "origem" and fotografia_task(repo_pre, ref, MEDICAO, janela):
            medidas = medicao_esperada(repo_pre)
            yield item_origem(ident, digest(*medidas, chave=chave), janela)
        elif lado == "destino" and (fato := medicao_entregue(repo, janela, agora, chave, inicio)):
            medidas, em, provas = fato
            yield item_destino(ident, digest(*medidas, chave=chave), em, provas)
        return
    cards = n0_devidos(repo_pre, ref, janela) if rotina == N0 else producao_devida(repo_pre, ref)
    for fm in cards:
        ident = digest(rotina, fm["id"], chave=chave)
        ver = digest(rotina, fm["id"], ref, fm.get("saida"), chave=chave)
        if lado == "origem":
            yield item_origem(ident, ver, janela)
        elif resultado := desfecho(repo, fm, rotina, janela, agora, chave, inicio):
            em, provas = resultado
            yield item_destino(ident, ver, em, provas)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("rotina", choices=(N0, PRODUCAO, MEDICAO))
    p.add_argument("lado", choices=("origem", "destino"))
    p.add_argument("--repo-anterior", required=True, type=Path)
    p.add_argument("--repo-atual", type=Path)
    p.add_argument("--revisao", required=True)
    p.add_argument("--janela", required=True, type=instante)
    p.add_argument("--saida", required=True, type=Path)
    p.add_argument("--catalogo", type=Path, default=Path(__file__).with_name("rotinas.tsv"))
    args = p.parse_args()
    if args.lado == "destino" and not args.repo_atual:
        p.error("indique a cópia com o desfecho efetivo")
    try:
        linha = next(r for r in catalogo(args.catalogo) if r["id"] == args.rotina)
        agora = datetime.now(timezone.utc)
        print(exportar(linha, args.lado, args.janela, agora, args.saida, lambda i, j, a: ler(
            args.repo_anterior, args.repo_atual, args.revisao, args.rotina, args.lado, j, a,
            chave_local("vigia-chave-opaca"), i,
        )))
    except (OSError, StopIteration, OverflowError, ImportError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        p.exit(1, "leitor de entregas sem cobertura completa\n")


if __name__ == "__main__":
    main()
