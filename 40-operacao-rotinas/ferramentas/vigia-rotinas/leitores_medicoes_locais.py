"""Recalcula medições locais e confere o relatório ou o consolidado escrito."""
import argparse
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sem_janela  # noqa: F401  (no PC, todo filho sem janela)
import sys

from leitores_fila_local import TAREFAS, em_janela, frontmatter, mtime
from leitores_publicacao import git, lista_z, validar_revisao
from leitores_trabalho import chave_local
from leitores_vigia import digest, exportar, item_destino, item_origem
from vigia_rotinas import BRT, catalogo, instante, unicos

AUTONOMIA = "t-2026-11-09-001"
VOZ = "t-2026-11-09-003"
DECISOES = "t-2026-11-12-010"
DERIVADOS = "t-2026-11-10-016"
CAPTADAS = "t-2026-11-09-020"
FONTES = {
    AUTONOMIA: ("medir-perguntas", "40-operacao-rotinas/tokens/AUTONOMIA.md"),
    VOZ: ("medir-voz-operador", "Padrão Linguístico - Operador/MEDICAO-VOZ.md"),
    DECISOES: ("medir-decisoes", "40-operacao-rotinas/tarefas/log/MEDICAO-DECISOES.md"),
    DERIVADOS: ("derivados", "40-operacao-rotinas/derivados/DELTA-{dia}.md"),
    CAPTADAS: ("cacar-decisoes", "40-operacao-rotinas/decisoes-captadas/CAPTADAS.md"),
}
CONTAGEM_DELTA = re.compile(r"^- \*\*A portar:\*\* (\d+) arquivo\(s\)", re.M)


def fotografia_task(repo, ref, rotina, janela, *, desde=None):
    validar_revisao(repo, ref)
    caminho = f"{TAREFAS}/fila/{rotina.upper()}.md"
    raws = lista_z(git(repo, "--literal-pathspecs", "ls-tree", "-r", "-z", "--name-only", ref, "--", caminho))
    if caminho not in raws:
        return False
    fm = frontmatter(git(repo, "show", ref + ":" + caminho).decode("utf-8-sig"), Path(caminho))
    if fm["estado"] != "pronta":
        return False
    data = fm.get("agendada_para")
    if desde is not None and not data:
        # A recorrência só ganha próximo agendamento depois da primeira rodada.
        data = fm.get("criada")
    if not data:
        return desde is None
    dt = datetime.fromisoformat(data)
    em = dt if dt.utcoffset() is not None else dt.replace(tzinfo=BRT)
    return (desde is None or desde < em) and em <= janela


def modulo(repo, nome):
    path = repo / "40-operacao-rotinas/ferramentas" / (nome + ".py")
    spec = importlib.util.spec_from_file_location("vigia_" + nome, path)
    if spec is None or spec.loader is None:
        raise ValueError("medidor indisponível")
    m = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    try:
        spec.loader.exec_module(m)
    finally:
        sys.path.pop(0)
    return m


def tabela(texto):
    return tuple(l.strip() for l in texto.splitlines() if l.strip().startswith("|"))


def versao_decisoes(texto, chave):
    resumo = [l.strip() for l in texto.splitlines()
              if l.startswith("- Cartões nascidos no molde novo:") or l.startswith("- Janela: fecha com")]
    if len(resumo) != 2:
        raise ValueError("população da medição ausente")
    return digest(*resumo, *tabela(texto), chave=chave)


def mesma_data(txt, prefixo, janela, resto):
    data = janela.astimezone(BRT).strftime("%d/%m/%Y")
    return re.search(r"^" + re.escape(prefixo + data) + resto + r"$", txt, re.M)


def verificar_delta_tarefas(repo, rel, chave):
    raiz = repo / TAREFAS
    if not raiz.is_dir():
        raise ValueError("fila de porte indisponível")
    for pasta in ("fila", "executando", "revisao", "decisao", "entregue"):
        for arq in sorted((raiz / pasta).glob("T-*.md")):
            if not arq.resolve().is_relative_to(raiz.resolve()):
                raise ValueError("task de porte fora da fila")
            with arq.open("r", encoding="utf-8-sig") as f:
                cab, sep, _ = f.read(8192).partition("\n---\n")
            if sep and "tipo: porte-derivados" in cab.splitlines():
                for l in cab.splitlines():
                    if l.startswith("insumos:") and rel in l[8:].split("; ")[0].strip().split():
                        return digest(arq.stem, rel, chave=chave)
    return None


def versao_delta(texto, chave):
    return digest(*texto.splitlines()[1:], chave=chave)


def esperado(m, janela, rotina, chave):
    if rotina == AUTONOMIA:
        if not Path(m.PROJ).is_dir() or not any(Path(m.PROJ).glob("*.jsonl")) or not Path(m.LOG).is_file():
            raise ValueError("fonte local da autonomia indisponível")
        return digest(*tabela(m.relatorio(m.medir(7), 7)), chave=chave)
    if rotina == VOZ:
        acc, _ = m.medir(12)
        if not acc:
            raise ValueError("amostra da voz indisponível")
        return digest(*tabela(m.tabela(acc)), chave=chave)
    if rotina == DECISOES:
        ref = janela.astimezone(BRT).replace(tzinfo=None)
        return versao_decisoes(m.relatorio(m.medir(agora=ref)), chave)
    reg = m.carregar()
    if any(r.get("ativo", True) and r["tipo"] != "demo" and not m.base_de(r) for r in reg["repos"]):
        raise ValueError("histórico dos derivados incompleto")
    texto, _ = m.relatorio(reg)
    return versao_delta(texto, chave)


def relatorio_lido(repo, rel, caminho, rotina, janela, chave):
    texto = caminho.read_text("utf-8-sig")
    chaves = {AUTONOMIA: ("## Semana até ", r" \(últimos 7 dias\)"),
              VOZ: ("## Medição de ", r" \(últimas 12 semanas\)"),
              DECISOES: ("## Leitura de ", r" \d{2}:\d{2}"),
              DERIVADOS: ("# DELTA DA CASA PARA OS DERIVADOS — ", r" \d{2}:\d{2}")}
    prefixo, resto = chaves[rotina]
    match = mesma_data(texto, prefixo, janela, resto)
    if not match:
        return None
    if rotina == DERIVADOS:
        vs = versao_delta(texto, chave)
        total = sum(map(int, CONTAGEM_DELTA.findall(texto)))
        provas = {"delta_por_versao": vs}
        if not total:
            provas["sem_divergencia"] = digest(vs, "sem divergencia")
        elif task := verificar_delta_tarefas(repo, rel, chave):
            provas["task_de_divergencia"] = task
        return vs, provas
    bloco = texto[match.end():]
    if rotina == AUTONOMIA:
        bloco = bloco.split("\n## ", 1)[0]
    tab = tabela(bloco)
    if len(tab) < 3:
        return None
    versao = versao_decisoes(bloco, chave) if rotina == DECISOES else digest(*tab, chave=chave)
    prova = {AUTONOMIA: "relatorio_do_intervalo", VOZ: "medicao_da_amostra", DECISOES: "medicao_da_populacao"}[rotina]
    return versao, {prova: versao}


def historico(repo, ref, rel):
    rows = lista_z(git(repo, "--literal-pathspecs", "ls-tree", "-r", "-z", "--name-only", ref, "--", rel))
    return git(repo, "show", ref + ":" + rel).decode("utf-8-sig") if rel in rows else ""


def captadas(repo, ref, rel, caminho, lado, janela, agora, chave, m, inicio=None):
    if lado == "origem":
        anteriores = {c for _, _, c in m.CAB.findall(historico(repo, ref, rel))}
        estado = historico(repo, ref, str(Path(rel).with_name(".estado.json")).replace("\\", "/"))
        if estado:
            anteriores |= set(json.loads(estado, object_pairs_hook=unicos)["vistos"])
        candidatos = {c["id"] for c in m.cacar(2) if instante(c["ts"]) <= janela}
        for cid in sorted(candidatos - anteriores):
            ident = digest(CAPTADAS, cid, chave=chave)
            yield item_origem(ident, ident, janela)
    elif caminho.is_file() and em_janela(mtime(caminho), janela, agora, inicio):
        texto = caminho.read_text("utf-8-sig")
        for cid in sorted({c for _, _, c in m.CAB.findall(texto)}):
            ident = digest(CAPTADAS, cid, chave=chave)
            yield item_destino(ident, ident, mtime(caminho), {"decisao_no_consolidado": ident})


def ler(repo, ref, rotina, lado, janela, agora, chave, inicio=None):
    nome, modelo = FONTES[rotina]
    dia = janela.astimezone(BRT).date().isoformat()
    rel = modelo.format(dia=dia)
    caminho = repo / rel
    if lado == "origem":
        if not fotografia_task(repo, ref, rotina, janela):
            return
        if datetime.now(BRT).date().isoformat() != dia:
            raise ValueError("medidor local exige o próprio dia da janela")
    if rotina == CAPTADAS:
        yield from captadas(repo, ref, rel, caminho, lado, janela, agora, chave, modulo(repo, nome), inicio)
        return
    ident = digest(rotina, dia)
    if lado == "origem":
        versao = esperado(modulo(repo, nome), janela, rotina, chave)
        yield item_origem(ident, versao, janela)
    elif caminho.is_file() and em_janela(mtime(caminho), janela, agora, inicio):
        fato = relatorio_lido(repo, rel, caminho, rotina, janela, chave)
        if fato:
            versao, provas = fato
            yield item_destino(ident, versao, mtime(caminho), provas)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("rotina", choices=sorted(FONTES))
    p.add_argument("lado", choices=("origem", "destino"))
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--revisao", required=True)
    p.add_argument("--janela", required=True, type=instante)
    p.add_argument("--saida", required=True, type=Path)
    p.add_argument("--catalogo", type=Path, default=Path(__file__).with_name("rotinas.tsv"))
    args = p.parse_args()
    try:
        linha = next(r for r in catalogo(args.catalogo) if r["id"] == args.rotina)
        agora = datetime.now(timezone.utc)
        print(exportar(linha, args.lado, args.janela, agora, args.saida, lambda i, j, a:
                       ler(args.repo, args.revisao, args.rotina, args.lado, j, a, chave_local("vigia-chave-opaca"), i)))
    except (OSError, StopIteration, OverflowError, ImportError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        p.exit(1, "medição local sem prova completa\n")


if __name__ == "__main__":
    main()
