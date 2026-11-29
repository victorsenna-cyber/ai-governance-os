"""Concilia inventário público e publicações do radar com os artefatos da rodada."""
import argparse
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import re
import statistics
import subprocess
import sem_janela  # noqa: F401  (no PC, todo filho sem janela)
from urllib.parse import urlsplit

from leitores_fila_local import em_janela, mtime
from leitores_medicoes_locais import fotografia_task, historico, modulo
from leitores_publicacao import digest_arq, git, lista_z
from leitores_trabalho import chave_local
from leitores_vigia import digest, exportar, item_destino, item_origem, ler_json
from vigia_rotinas import BRT, catalogo, instante, unicos

RADAR = "t-2026-11-20-901"
VARREDURA = "t-2026-11-03-001"
RADAR_DIR = "950-marketing/radar-virais"
HANDLE = re.compile(r"[A-Za-z0-9_.-]{1,100}")
VIDEO = re.compile(r"[A-Za-z0-9_-]{11}")
SHA = re.compile(r"[a-f0-9]{64}")
MARCA = re.compile(r"^<!-- VIGIA-PUBLICO (.*) -->$", re.M)


def comando(*args):
    p = subprocess.run(args, capture_output=True, timeout=30, check=False)
    if p.returncode:
        raise ValueError("inventário público indisponível")
    return p.stdout


def inventario_publico(m):
    repos = json.loads(comando("gh", "repo", "list", "--visibility", "public",
                               "--limit", "200", "--json", "nameWithOwner,url"))
    if not isinstance(repos, list) or len(repos) >= 200:
        raise ValueError("listagem GitHub possivelmente truncada")
    for repo in repos:
        url = urlsplit(repo["url"])
        if (url.scheme, url.netloc, url.path.lstrip("/")) != ("https", "github.com", repo["nameWithOwner"]):
            raise ValueError("repositório público fora do escopo")
        raw = comando("git", "ls-remote", "--refs", "--heads", "--tags", repo["url"] + ".git")
        ver = m.versao_refs(raw)
        if not ver:
            raise ValueError("referências públicas indisponíveis")
        yield m.marca_vigia("repo", repo["nameWithOwner"], ver)
    d = m.Dicionario(permite_operador=True)
    urls = set(d.urls)
    for sitemap in d.sitemaps:
        urls.update(m.paginas_do_sitemap(sitemap, estrito=True))
    for url in sorted(urls):
        if url.rstrip("/") in d.urls_ok:
            continue
        try:
            t, _ = m.baixar(url)
        except OSError as exc:
            if getattr(exc, "code", None) in (403, 404, 410):
                continue  # Os estados excluídos pela varredura atual também saem do inventário.
            raise
        yield m.marca_vigia("url", url, hashlib.sha256(t.encode("utf-8")).hexdigest())


def varredura(repo, lado, janela, agora, inicio=None):
    if lado == "origem":
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rows = list(inventario_publico(modulo(repo, "varrer-publico")))
        for row in rows:
            yield item_origem(row["id"], row["versao"], janela)
        return
    arq = repo / TAREFAS_LOG / "VARREDURA-PUBLICO.md"
    if not arq.is_file() or not em_janela(mtime(arq), janela, agora, inicio):
        return
    texto = arq.read_text("utf-8-sig")
    marcas = MARCA.findall(texto)
    if len(marcas) != 1:
        raise ValueError("relatório sem versão por saída pública")
    for row in json.loads(marcas[0], object_pairs_hook=unicos):
        if not SHA.fullmatch(row["id"]) or not SHA.fullmatch(row["versao"]):
            raise ValueError("versão inválida no relatório público")
        yield item_destino(row["id"], row["versao"], mtime(arq), {"revisao_do_destino": row["versao"]})


TAREFAS_LOG = "40-operacao-rotinas/tarefas/log"


def arvore_radar(repo, ref):
    nomes = lista_z(git(repo, "--literal-pathspecs", "ls-tree", "-r", "-z", "--name-only",
                        ref, "--", RADAR_DIR + "/transcricoes"))
    anota = historico(repo, ref, RADAR_DIR + "/transcricoes/_bruto/_falhas.json")
    falhas = json.loads(anota, object_pairs_hook=unicos) if anota else {}
    return set(nomes), falhas


def alvo_legenda(canal, vid):
    return f"{RADAR_DIR}/transcricoes/_bruto/{canal}_{vid}.txt"


def obter_fila(canais, nomes, falhas):
    validar_canais(canais)
    itens = []
    for c in canais:
        canal = c["handle"].lstrip("@")
        for i in c["itens"]:
            vid = i["id"]
            if (i.get("outlier") and alvo_legenda(canal, vid) not in nomes
                    and not any(n.endswith(vid + ".md") for n in nomes)
                    and len(falhas.get(vid, [])) < 2):
                itens.append((i.get("multiplo") or 0, canal, vid))
    itens.sort(key=lambda x: -x[0])
    return {(canal, vid) for _, canal, vid in itens[:12]}


def validar_canais(canais):
    for c in canais:
        canal = c["handle"].lstrip("@")
        if (not HANDLE.fullmatch(canal) or "erro" in c or type(c["lidos"]) is not int
                or c["lidos"] != len(c["itens"])
                or any(not VIDEO.fullmatch(i["id"]) for i in c["itens"])):
            raise ValueError("canal sem leitura de cobertura conhecida")


def medir_radar(m):
    canais = []
    for c in ler_json(m.WATCH)["youtube"]:
        itens = m.shorts_do_canal(c["handle"])
        vs = [x["views"] for x in itens[:15] if x["views"] is not None]
        med = statistics.median(vs) if vs else None
        for i in itens:
            v = i["views"]
            i["multiplo"] = round(v / med, 1) if med and v else None
            i["outlier"] = bool(i["multiplo"] and i["multiplo"] >= m.MULTIPLO and v >= m.PISO)
        canais.append({"handle": c["handle"], "itens": itens, "lidos": len(itens)})
    return canais


def provas_radar(repo, canais, nomes, falhas, lado, janela, agora, chave, inicio=None):
    devidas = obter_fila(canais, nomes, falhas)
    dia = janela.astimezone(BRT).date().isoformat()
    for c in canais:
        canal = c["handle"].lstrip("@")
        for vid in ("canal", *(i["id"] for i in c["itens"])):
            legenda = (canal, vid) in devidas
            ident = digest("radar", canal, vid, chave=chave)
            ver = digest("radar", canal, vid, dia, legenda, chave=chave)
            if lado == "origem":
                yield item_origem(ident, ver, janela)
                continue
            provas = {"medicao_da_publicacao": digest(canal, vid, dia, chave=chave)}
            if not legenda:
                provas["legenda_se_devida"] = digest(canal, vid, False, chave=chave)
            else:
                arq = repo / alvo_legenda(canal, vid)
                if arq.is_file() and em_janela(mtime(arq), janela, agora, inicio):
                    cab, _, corpo = arq.read_text("utf-8-sig").partition("\n\n")
                    primeira = cab.split("\n", 1)[0]
                    if f" · {vid} · " in primeira and corpo.strip():
                        provas["legenda_se_devida"] = digest_arq(arq)
            yield item_destino(ident, ver, agora, provas)


def radar(repo, ref, lado, janela, agora, chave, inicio=None):
    nomes, falhas = arvore_radar(repo, ref)
    if lado == "origem":
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            canais = medir_radar(modulo(repo, "radar_virais"))
    else:
        dia = janela.astimezone(BRT).date().isoformat()
        arq = repo / RADAR_DIR / "rodadas" / f"{dia}-medicao.json"
        if not arq.is_file() or not em_janela(mtime(arq), janela, agora, inicio):
            return
        doc = ler_json(arq)
        if doc["data"] != dia:
            raise ValueError("radar de outra rodada")
        canais = doc["canais"]
    yield from provas_radar(repo, canais, nomes, falhas, lado, janela, agora, chave, inicio)


def ler_janela(repo, revisao, rotina, lado, inicio, janela, agora):
    if rotina == RADAR:
        if not fotografia_task(repo, revisao, rotina, janela, desde=inicio):
            return ()
        return radar(repo, revisao, lado, janela, agora, chave_local("vigia-chave-opaca"), inicio)
    if lado == "origem" and not fotografia_task(repo, revisao, rotina, janela):
        return ()
    return varredura(repo, lado, janela, agora, inicio=inicio)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("rotina", choices=(RADAR, VARREDURA))
    p.add_argument("lado", choices=("origem", "destino"))
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--revisao", required=True)
    p.add_argument("--janela", required=True, type=instante)
    p.add_argument("--saida", required=True, type=Path)
    p.add_argument("--catalogo", type=Path, default=Path(__file__).with_name("rotinas.tsv"))
    args = p.parse_args()

    def ler(i, j, a):
        return ler_janela(args.repo, args.revisao, args.rotina, args.lado, i, j, a)

    try:
        linha = next(r for r in catalogo(args.catalogo) if r["id"] == args.rotina)
        agora = datetime.now(timezone.utc)
        print(exportar(linha, args.lado, args.janela, agora, args.saida, ler))
    except (OSError, StopIteration, OverflowError, ValueError, KeyError, TypeError, ImportError, subprocess.TimeoutExpired):
        p.exit(1, "leitor de varredura sem cobertura completa\n")


if __name__ == "__main__":
    main()
