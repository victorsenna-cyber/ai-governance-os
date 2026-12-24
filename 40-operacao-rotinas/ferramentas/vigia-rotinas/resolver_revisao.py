"""Fixa a main observada pelo produtor e recupera a mesma revisão por janela."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sem_janela  # noqa: F401  (no PC, todo filho sem janela)
from tempfile import NamedTemporaryFile, TemporaryDirectory

from coletar_controles import anterior
from vigia_rotinas import BRT, catalogo, instante, janelas, unicos

REVISAO = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
MAIN = "refs/remotes/origin/main"
IDADE_MAXIMA_RECIBO_S = 180
MAX_BYTES_FOTOGRAFIA = 16 * 1024 * 1024
FERRAMENTAS_PRODUCAO = tuple(
    "40-operacao-rotinas/ferramentas/" + nome
    for nome in ("entregaveis.py", "despachar.py", "contas_da_casa.py")
)
PASTAS_CARDS = (
    "40-operacao-rotinas/tarefas/fila",
    "40-operacao-rotinas/tarefas/entregue",
)
PROSPECTS = "30-comercial/assessoria-prospects"
PAINEL_PRODUCAO = re.compile(rf"(?:clientes/[^/]+(?:/[^/]+)?|parceiros/[^/]+|{PROSPECTS}/[^/]+)/PAINEL\.md")
LEITORES = {
    "leitores_fila_local.py": {"amostra-revisao", "t-2026-11-09-006"},
    "leitores_medicoes_locais.py": {
        "t-2026-11-09-001", "t-2026-11-09-003", "t-2026-11-12-010",
        "t-2026-11-10-016", "t-2026-11-09-020",
    },
    "leitores_entregas_locais.py": {"n0-pontuais", "producao-entregaveis", "t-2026-10-27-001"},
    "leitores_varreduras_locais.py": {"t-2026-11-20-901", "t-2026-11-03-001"},
}
PERFIS = set().union(*LEITORES.values())


class SemRevisao(ValueError):
    pass


def git(repo, *args, entrada=None):
    env = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
               GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1")
    try:
        p = subprocess.run(
            ["git", "-C", str(repo), *args], env=env, capture_output=True, text=True,
            encoding="utf-8", errors="strict", timeout=120, check=False, input=entrada,
        )
    except (OSError, UnicodeError, subprocess.TimeoutExpired):
        raise SemRevisao("Git indisponível no host") from None
    if p.returncode:
        raise SemRevisao("revisão ou cópia Git indisponível no host")
    return p.stdout.strip()


def oid(repo, ref):
    valor = git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}")
    if not REVISAO.fullmatch(valor):
        raise SemRevisao("Git devolveu uma revisão inválida")
    return valor


def confirmar(repositorio, revisao):
    if oid(repositorio, revisao) != revisao:
        raise SemRevisao("o host não tem o objeto fixado para a janela")


def validar_janela(linha, janela):
    dia = janela.astimezone(BRT).date()
    if (linha["id"] not in PERFIS or linha["modo"] != "vigiar"
            or linha["adaptador"] != "conciliar" or janela not in janelas(linha, dia)):
        raise SemRevisao("janela fora do catálogo do leitor")


def proxima(linha, agora):
    dia = agora.astimezone(BRT).date()
    return next(j for d in range(8) for j in janelas(linha, dia + timedelta(days=d)) if j >= agora)


def arquivo(pasta, rotina, janela):
    chave = janela.astimezone(timezone.utc).strftime("%Y%m%dT%H%MZ")
    return pasta / rotina / (chave + ".json")


def ler_marco(pasta, linha, janela):
    validar_janela(linha, janela)
    caminho = arquivo(pasta, linha["id"], janela)
    try:
        marco = json.loads(caminho.read_text("utf-8"), object_pairs_hook=unicos)
        revisao = marco["revisao"]
        if (marco["rotina"] == linha["id"] and instante(marco["janela"]) == janela
                and anterior(linha, janela) < instante(marco["observado_em"]) <= janela
                and REVISAO.fullmatch(revisao)):
            return revisao
    except FileNotFoundError:
        raise SemRevisao("marco anterior à rodada ausente") from None
    except (OSError, ValueError, TypeError, KeyError):
        pass
    raise SemRevisao("marco da janela inválido")


def main_recebida(recibo, agora):
    doc = json.loads(recibo.read_bytes(), object_pairs_hook=unicos)
    revisao, em = doc["main"], doc["em"]
    if (not isinstance(revisao, str) or not REVISAO.fullmatch(revisao) or type(em) is not int
            or not 0 <= agora.timestamp() - em <= IDADE_MAXIMA_RECIBO_S):
        raise SemRevisao("recibo sem confirmação recente da main")
    return revisao


def registrar(pasta, repo, linha, janela, agora, recibo_sync=None):
    validar_janela(linha, janela)
    if not anterior(linha, janela) < agora <= janela:
        raise SemRevisao("registro fora do intervalo anterior à rodada")
    revisao = main_recebida(recibo_sync, agora) if recibo_sync else oid(repo, MAIN)
    if oid(repo, "HEAD") != revisao or (recibo_sync is None and oid(repo, MAIN) != revisao):
        raise SemRevisao("checkout do produtor diverge da main sincronizada")
    caminho = arquivo(pasta, linha["id"], janela)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    dados = dict(rotina=linha["id"], janela=janela.astimezone(timezone.utc).isoformat(),
                 observado_em=agora.astimezone(timezone.utc).isoformat(), revisao=revisao)
    # O consumidor só enxerga o arquivo completo. O primeiro registro é imutável.
    with NamedTemporaryFile(dir=caminho.parent, delete=False) as f:
        temporario = Path(f.name)
        try:
            f.write((json.dumps(dados) + "\n").encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
            f.close()
            try:
                os.link(temporario, caminho)
            except FileExistsError:
                if ler_marco(pasta, linha, janela) != revisao:
                    raise SemRevisao("janela já fixada em outra revisão") from None
        finally:
            temporario.unlink(missing_ok=True)
    return revisao


def insumos_producao(repo, revisao):
    """Seleciona código, cards de entrada/dependência e os painéis vistos pelo seletor."""
    arvore = git(repo, "ls-tree", "-r", "-t", "-l", "-z", revisao, "--",
                 *FERRAMENTAS_PRODUCAO, *PASTAS_CARDS, "clientes", "parceiros", PROSPECTS)
    arquivos, contas = [], []
    tamanho = 0
    for registro in arvore.split("\0")[:-1]:
        meta, nome = registro.split("\t", 1)
        modo, tipo, _, bytes_git = meta.split()
        pai, _, arquivo = nome.rpartition("/")
        if pai in ("clientes", "parceiros") and tipo in ("tree", "commit"):
            contas.append(nome)
        card = pai in PASTAS_CARDS and arquivo.upper().startswith("T-") and arquivo.endswith(".md")
        if nome not in FERRAMENTAS_PRODUCAO and not card and not PAINEL_PRODUCAO.fullmatch(nome):
            continue
        if tipo != "blob" or modo not in ("100644", "100755") or "\r" in nome or "\n" in nome:
            raise SemRevisao("insumo de produção fora do formato esperado")
        tamanho += int(bytes_git)
        if tamanho > MAX_BYTES_FOTOGRAFIA:
            raise SemRevisao("insumos da fotografia de produção excedem 16 MiB")
        arquivos.append(nome)
    if not set(FERRAMENTAS_PRODUCAO).issubset(arquivos):
        raise SemRevisao("revisão sem os programas do seletor de produção")
    return arquivos, contas


@contextmanager
def fotografia(repo, revisao):
    """Fornece um checkout esparso e exclusivo da revisão do seletor."""
    confirmar(repo, revisao)
    arquivos, contas = insumos_producao(repo, revisao)
    # Padrões não-cone ancorados em arquivos individuais, inclusive quando o nome tem colchetes.
    padroes = "".join("/" + re.sub(r"([\\*?\[\]])", r"\\\1", nome) + "\n" for nome in arquivos)
    with TemporaryDirectory(prefix="vigia-revisao-") as nome:
        pasta = Path(nome)
        copia = pasta / "repo"
        hooks = pasta / "hooks-vazios"
        hooks.mkdir()
        git(pasta, "clone", "--quiet", "--no-checkout", "--shared", "--", str(repo.resolve()), str(copia))
        git(copia, "sparse-checkout", "set", "--no-cone", "--stdin", entrada=padroes)
        git(copia, "-c", "core.autocrlf=false", "-c", f"core.hooksPath={hooks}",
            "switch", "--quiet", "--detach", revisao)
        if oid(copia, "HEAD") != revisao:
            raise SemRevisao("cópia anterior diverge do marco da rodada")
        # A existência da pasta também faz parte da resolução de conta, mesmo sem painel.
        for conta in contas:
            (copia / conta).mkdir(parents=True, exist_ok=True)
        tamanho = sum(p.stat().st_size for p in copia.rglob("*") if p.is_file())
        if tamanho > MAX_BYTES_FOTOGRAFIA:
            raise SemRevisao("fotografia de produção excede 16 MiB com metadados")
        yield copia


def opcao(argv, nome):
    try:
        return Path(argv[argv.index(nome) + 1])
    except (ValueError, IndexError):
        raise SemRevisao(f"configuração exige {nome}") from None


@contextmanager
def argumentos(linha, lados, janela):
    pasta = Path(lados["revisoes"])
    revisao = ler_marco(pasta, linha, janela)
    if linha["id"] == "producao-entregaveis":
        repo = Path(lados["repo_github"])
        with fotografia(repo, revisao) as copia:
            yield ["--revisao", revisao, "--repo-anterior", str(copia)]
    else:
        nome = "--repo-anterior" if linha["id"] in LEITORES["leitores_entregas_locais.py"] else "--repo"
        for lado in ("origem", "destino"):
            confirmar(opcao(lados[lado], nome), revisao)
        yield ["--revisao", revisao]


def validar_config(rotina, lados):
    if "revisoes" not in lados:
        return
    if not isinstance(lados["revisoes"], str) or not lados["revisoes"]:
        raise SemRevisao("informe a pasta de marcos da revisão")
    if "coletor" in lados:
        raise SemRevisao("resolução de revisão exige as duas pontas do leitor")
    producao = rotina == "producao-entregaveis"
    if producao and not (isinstance(lados.get("repo_github"), str) and lados["repo_github"]):
        raise SemRevisao("informe repo_github para materializar a fila de produção")
    for lado in ("origem", "destino"):
        argv = lados[lado]
        if rotina not in LEITORES.get(Path(argv[0]).name, ()) or argv[1:3] != [rotina, lado]:
            raise SemRevisao("leitor ou lado incompatível com a revisão por janela")
        geradas = ("--revisao", "--repo-anterior") if producao else ("--revisao",)
        if any(a.split("=", 1)[0] in geradas for a in argv[3:]):
            raise SemRevisao("o agendador já fornece o argumento de revisão")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("acao", choices=("registrar", "resolver"))
    p.add_argument("--repo", required=True, type=Path)
    p.add_argument("--marcos", required=True, type=Path)
    p.add_argument("--rotina", required=True, choices=sorted(PERFIS))
    p.add_argument("--janela", type=instante)
    p.add_argument("--recibo-sync", type=Path, help="ultima.json do serviço de sincronia da VPS")
    p.add_argument("--catalogo", type=Path, default=Path(__file__).with_name("rotinas.tsv"))
    a = p.parse_args()
    if a.acao == "resolver" and a.janela is None:
        p.error("resolver exige a janela exata")
    agora = datetime.now(timezone.utc)
    try:
        linha = next(row for row in catalogo(a.catalogo) if row["id"] == a.rotina)
        janela = a.janela or proxima(linha, agora)
        if a.acao == "registrar":
            sha = registrar(a.marcos, a.repo, linha, janela, agora, a.recibo_sync)
        else:
            sha = ler_marco(a.marcos, linha, janela)
            confirmar(a.repo, sha)
    except (OSError, ValueError, KeyError, TypeError, StopIteration) as e:
        p.exit(1, f"revisão da janela indisponível ({e})\n")
    print(json.dumps(dict(rotina=a.rotina, janela=janela.isoformat(), revisao=sha)))


if __name__ == "__main__":
    main()
