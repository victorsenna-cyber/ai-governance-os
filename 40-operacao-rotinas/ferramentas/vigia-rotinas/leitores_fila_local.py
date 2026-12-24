"""Lê a fila congelada no Git e os resultados reais da revisão ou da geração de PDF."""
import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import re
import subprocess
import sem_janela  # noqa: F401  (no PC, todo filho sem janela)
import sys

from leitores_publicacao import caminho_relativo, digest_arq, git, lista_z, validar_revisao
from leitores_trabalho import chave_local
from leitores_vigia import digest, exportar, item_destino, item_origem
from vigia_rotinas import BRT, catalogo, instante

TAREFAS = "40-operacao-rotinas/tarefas"
ROTINAS = ("amostra-revisao", "t-2026-11-09-006")
PASTAS = ("fila", "executando", "revisao", "decisao", "entregue", "falhou")
HISTORICO = {"entregue", "falhou"}
RECORRENCIAS = {"diaria", "semanal", "horaria"}
ID = re.compile(r"T-\d{4}-\d{2}-\d{2}-\d{3,}")
VEREDITO = re.compile(r"^[-*]\s+(T-\d{4}-\d{2}-\d{2}-\d{3,})\s+·\s+N(?:[0-7]|[0-7][.-]\w+)\s+·\s+"
                     r"\*{0,2}(aprovada|devolvida|decisão)\*{0,2}\s+·\s+(.+)$", re.M | re.I)
SECAO_LOG = re.compile(r"^## Log[ \t]*\r?\n(.*?)(?=^#{1,2} |\Z)", re.M | re.S)
DATA_LOG = re.compile(r"^[-*][ \t]+(\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(?::\d{2})?)[ \t]+·", re.M)


@dataclass
class Card:
    caminho: Path
    campos: dict
    em_log: float | None = None

    @property
    def historico(self):
        return self.caminho.parent.name in HISTORICO


def pdf_pendente(campos):
    return campos.get("tipo") == "entregavel" and campos.get("pdf") == "pendente-local"


def frontmatter(texto, caminho, *, somente_pdf=False):
    texto = texto.removeprefix("\ufeff").replace("\r\n", "\n")
    primeira, separador, _ = texto.removeprefix("---\n").partition("\n---\n")
    if not texto.startswith("---\n") or not separador:
        raise ValueError("card sem cabeçalho")
    valores = {}
    for linha in primeira.splitlines():
        nome, delim, valor = linha.partition(":")
        if delim:
            valores.setdefault(nome, set()).add(valor.strip())
    dados = {nome: next(iter(opcoes)) for nome, opcoes in valores.items() if len(opcoes) == 1}
    repetido = len(dados) != len(valores)
    if somente_pdf and (repetido or dados.get("id") != caminho.stem):
        pode_ser_pdf = ("entregavel" in valores.get("tipo", ()) and
                        "pendente-local" in valores.get("pdf", ()))
        if not pode_ser_pdf:
            print(f"{caminho.stem} fora do perfil de PDF: cabeçalho inconsistente em {caminho.parent.name}",
                  file=sys.stderr)
            return {"id": caminho.stem, "recorrencia": dados.get("recorrencia")}
    if repetido:
        raise ValueError("campo repetido no card")
    if dados.get("id") != caminho.stem:
        raise ValueError("card sem ID consistente")
    return dados


def card_lido(texto, caminho, *, somente_pdf=False):
    card = Card(caminho, frontmatter(texto, caminho, somente_pdf=somente_pdf))
    if card.historico and (log := SECAO_LOG.search(texto)):
        datas = []
        for data in DATA_LOG.findall(log[1]):
            try:
                datas.append(datetime.fromisoformat(data).replace(tzinfo=BRT).timestamp())
            except ValueError:
                continue
        card.em_log = max(datas, default=None)
    return card


def card_da_rodada(opcoes, erro, data_card, *, somente_pdf=False):
    if len(opcoes) <= 1:
        return opcoes[0].campos if opcoes else {}
    vivos = [card for card in opcoes if not card.historico]
    if not vivos:
        def data_registro(card):
            return card.em_log if card.em_log is not None else data_card(card.caminho)

        datas = [(data_registro(card), card) for card in opcoes]
        recente = max(data for data, _ in datas)
        empatados = [card for data, card in datas if data == recente]
        if len(empatados) == 1:
            return empatados[0].campos
        return max(empatados, key=lambda card: (data_card(card.caminho), card.caminho.as_posix())).campos
    if len(vivos) == 1 and vivos[0].campos.get("recorrencia") in RECORRENCIAS:
        return vivos[0].campos
    if somente_pdf and not any(pdf_pendente(card.campos) for card in opcoes):
        pastas = ", ".join(card.caminho.parent.name for card in vivos)
        print(f"{vivos[0].caminho.stem} fora do perfil de PDF: conflito de cartões em {pastas}",
              file=sys.stderr)
        return {}
    raise ValueError(erro)


def fotografia(repo, revisao, pastas, *, somente_pdf=False):
    validar_revisao(repo, revisao)
    resultado = {}
    for pasta in pastas:
        prefixo = f"{TAREFAS}/{pasta}"
        rows = lista_z(git(repo, "--literal-pathspecs", "ls-tree", "-r", "--name-only", "-z", revisao, "--", prefixo))
        for nome in rows:
            caminho = caminho_relativo(nome)
            if caminho.parent.as_posix() != prefixo or caminho.suffix != ".md" or not ID.fullmatch(caminho.stem):
                continue
            texto = git(repo, "show", revisao + ":" + nome).decode("utf-8-sig")
            card = card_lido(texto, caminho, somente_pdf=somente_pdf)
            resultado.setdefault(caminho.stem, []).append(card)

    def data_git(caminho):
        data = git(repo, "--literal-pathspecs", "log", "-1", "--format=%ct",
                   revisao, "--", caminho.as_posix())
        return int(data.strip() or b"0")

    return {ident: campos for ident, opcoes in resultado.items()
            if (campos := card_da_rodada(opcoes, "card repetido na fotografia da fila",
                                         data_git, somente_pdf=somente_pdf))}


def mtime(arq):
    return datetime.fromtimestamp(arq.stat().st_mtime, timezone.utc)


def em_janela(em, janela, agora, inicio=None):
    return (inicio < em if inicio is not None else janela <= em) and em <= agora


def revisar(repo, revisao, relatorio, lado, janela, agora, chave, inicio=None):
    cards = fotografia(repo, revisao, ("revisao",))
    if lado == "origem":
        pareceres = {}
    elif not relatorio.is_file() or not em_janela(mtime(relatorio), janela, agora, inicio):
        pareceres = {}
    else:
        texto = relatorio.read_text("utf-8-sig")
        pareceres = {}
        for m in VEREDITO.finditer(texto):
            if m[1] in pareceres:
                raise ValueError("parecer duplicado na rodada")
            pareceres[m[1]] = digest(m[2].lower(), m[3].strip(), chave=chave)
    for id_task, fm in cards.items():
        if fm.get("tipo") == "entregavel":
            continue
        ident, versao = digest("amostra", id_task, chave=chave), digest(id_task, revisao, chave=chave)
        if lado == "origem":
            yield item_origem(ident, versao, janela)
        elif id_task in pareceres:
            yield item_destino(ident, versao, mtime(relatorio), {"parecer_gravado": pareceres[id_task]})


def card_atual(repo, id_task):
    encontrados = []
    for pasta in PASTAS:
        arq = repo / TAREFAS / pasta / (id_task + ".md")
        if arq.is_file():
            if not arq.resolve().is_relative_to(repo.resolve()):
                raise ValueError("card fora do repositório autorizado")
            encontrados.append(card_lido(arq.read_text("utf-8-sig"), arq))
    return card_da_rodada(encontrados, "card em dois estados", lambda arq: arq.stat().st_mtime)


def pdf_abre(arq):
    p = subprocess.run(["pdfinfo", str(arq)], capture_output=True, timeout=10, check=False, text=True,
                       errors="replace")
    paginas = re.search(r"^Pages:\s+([0-9]+)", p.stdout, re.M)
    return p.returncode == 0 and paginas is not None and int(paginas[1]) > 0


def pdfs(repo, revisao, lado, janela, agora, chave, verificar=pdf_abre, *, inicio=None):
    for id_task, fm in fotografia(repo, revisao, PASTAS, somente_pdf=True).items():
        if not pdf_pendente(fm):
            continue
        rel = caminho_relativo(fm["saida"]).parent
        fontes = lista_z(git(repo, "--literal-pathspecs", "ls-tree", "-r", "-z", "--name-only",
                            revisao, "--", rel.as_posix()))
        fontes = [nome for nome in fontes if (p := caminho_relativo(nome)).suffix == ".html" and p.parent == rel]
        if not fontes:
            raise ValueError("card de PDF sem fonte HTML na revisão")
        estado = card_atual(repo, id_task) if lado == "destino" else {}
        for nome in fontes:
            ident = digest("pdf-pendente", id_task, nome, chave=chave)
            if lado == "origem":
                sha = hashlib.sha256(git(repo, "show", revisao + ":" + nome)).hexdigest()
                yield item_origem(ident, sha, janela)
                continue
            if estado.get("pdf") != "gerado" or estado.get("saida") != fm["saida"]:
                continue
            html = (repo / caminho_relativo(nome)).resolve()
            arq = html.with_suffix(".pdf").resolve()
            if not (html.is_relative_to(repo.resolve()) and arq.is_relative_to(repo.resolve())):
                raise ValueError("arquivo fora do repositório autorizado")
            if not html.is_file() or not arq.is_file():
                continue
            em = mtime(arq)
            if em_janela(em, janela, agora, inicio) and em >= mtime(html) and verificar(arq):
                sha = digest_arq(arq)
                yield item_destino(ident, digest_arq(html), em, {
                    "pdf_legivel": sha, "vinculo_confirmado": digest(id_task, nome, sha, chave=chave),
                })


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("rotina", choices=ROTINAS)
    p.add_argument("lado", choices=("origem", "destino"))
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--revisao", required=True)
    p.add_argument("--relatorio", type=Path)
    p.add_argument("--janela", required=True, type=instante)
    p.add_argument("--saida", required=True, type=Path)
    p.add_argument("--catalogo", type=Path, default=Path(__file__).with_name("rotinas.tsv"))
    args = p.parse_args()
    if args.rotina == "amostra-revisao" and args.lado == "destino" and not args.relatorio:
        p.error("informe o relatório de revisão da rodada")

    def ler(i, j, a):
        chave = chave_local("vigia-chave-opaca")
        if args.rotina == "amostra-revisao":
            return revisar(args.repo, args.revisao, args.relatorio, args.lado, j, a, chave, inicio=i)
        return pdfs(args.repo, args.revisao, args.lado, j, a, chave, inicio=i)

    try:
        linha = next(r for r in catalogo(args.catalogo) if r["id"] == args.rotina)
        agora = datetime.now(timezone.utc)
        print(exportar(linha, args.lado, args.janela, agora, args.saida, ler))
    except (OSError, StopIteration, OverflowError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        p.exit(1, "leitor da fila local sem cobertura completa\n")


if __name__ == "__main__":
    main()
