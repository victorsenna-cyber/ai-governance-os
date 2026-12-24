#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
versionar.py — o versionamento do kernel deste repositório, com o autor de cada mudança.

🔴 Não editar aqui. A fonte é a Governança Continuum, `90-templates/repo-cliente/ferramentas/`,
e o sincronizar da Governança copia a versão nova para cá a cada rodada.

Por quê: a regra que o dono do repositório acrescenta fica registrada como mudança dele, e a que a Continuum
acrescenta, como mudança nossa, para que as duas nunca se confundam. Toda mudança de estrutura ganha versão.

Como funciona:
  - Mudança de ESTRUTURA (kernel, regras, métodos, modelos, agentes, processos; a lista está em
    `.versionamento.json`, campo "estrutura", ou no padrão abaixo) ganha uma versão em `VERSOES.md`.
  - O AUTOR é quem roda a sincronia: o sincronizar da Governança Continuum chama com `--autor Continuum`;
    no computador e nas sessões do dono do repositório, vale o "dono" do `.versionamento.json`.
  - Quem escreve a entrada (o que mudou e por quê) é a sessão que fez a mudança. Se ela esquecer, o
    sincronizar abre a entrada sozinho, com os arquivos e o autor, e marca a descrição como pendente.
  - A pasta das ferramentas não entra: ela vem da Continuum e não se edita no repositório.

Uso à mão: python3 versionar.py [--autor <nome>] [--ver]   (--ver só mostra o que seria registrado)
"""
import fnmatch, json, os, re, socket, subprocess, sys, time

ARQ = "VERSOES.md"
CONFIG = ".versionamento.json"
PADRAO_ESTRUTURA = [
    "CLAUDE.md", "AGENTS.md", "README.md", "EXCECOES-DA-CASA.md",
    ".claude/", "metodos/", "modelos/", "processos/", "30-processos/", "20-areas/",
    "00-empresa/POLITICAS-E-ALCADAS.md",
]
MARCA = "<!-- versões: a mais nova em cima; não apagar esta linha -->"


def _git(raiz, *args):
    return subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=raiz, capture_output=True,
                          text=True, encoding="utf-8", errors="replace",
                          env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))


def config(raiz):
    p = os.path.join(raiz, CONFIG)
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return {}


def _bate(caminho, padroes):
    for p in padroes:
        if p.endswith("/"):
            if caminho.startswith(p):
                return True
        elif fnmatch.fnmatch(caminho, p):
            return True
    return False


def mudados(raiz, ferramentas):
    """Arquivos de estrutura mudados na pasta e ainda não commitados."""
    cfg = config(raiz)
    padroes = cfg.get("estrutura") or PADRAO_ESTRUTURA
    fora = [f.rstrip("/") + "/" for f in ([ferramentas] if ferramentas else [])] + list(cfg.get("fora", []))
    r = _git(raiz, "status", "--porcelain", "-z", "--untracked-files=all")
    partes = (r.stdout or "").split("\0")
    saida, i = [], 0
    while i < len(partes):
        e = partes[i]
        i += 1
        if len(e) < 4:
            continue
        st, cam = e[:2], e[3:]
        if "R" in st or "C" in st:
            i += 1   # no -z, o nome antigo vem no campo seguinte
        cam = cam.replace("\\", "/")
        if cam == ARQ or cam == CONFIG or _bate(cam, fora):
            continue
        if _bate(cam, padroes):
            saida.append(("apagado" if "D" in st else "novo" if st == "??" or "A" in st else "alterado", cam))
    return sorted(set(saida), key=lambda x: x[1])


def _maior(texto):
    v = [int(n) for n in re.findall(r"^## v(\d+)\b", texto or "", re.M)]
    return max(v) if v else -1


def _cabecalho(dono, nome):
    return (f"# VERSÕES DO KERNEL · {nome}\n\n"
            f"> Toda mudança de estrutura deste repositório (kernel, regras, métodos, modelos, agentes, processos) ganha uma versão aqui, "
            f"**com o autor**: **{dono}** (nas sessões e no computador do dono do repositório) ou **Continuum** (nós, pela Governança Continuum). "
            "É assim que regra de um não se confunde com regra do outro.\n"
            "> **Quem escreve a entrada é a sessão que fez a mudança**, no mesmo ato: o número seguinte, a data, o autor, os arquivos e, "
            "em duas linhas, o que mudou e por quê. Se ela esquecer, o `sincronizar.py` abre a entrada sozinho e marca a descrição como pendente; "
            "a próxima sessão completa. Para desfazer uma versão: o `git log` deste arquivo aponta o commit.\n"
            "> Regra de autor: **o autor é quem pediu a mudança**, não quem digitou. Pedido do dono feito numa sessão dele = dono; mudança feita pela Continuum = Continuum.\n\n"
            f"{MARCA}\n")


def registrar(raiz, autor=None, ferramentas="ferramentas", ver=False):
    """Abre a entrada de versão que faltar. Devolve (autor, aviso ou "")."""
    cfg = config(raiz)
    dono = cfg.get("dono") or "dono do repositório"
    autor = autor or dono
    lista = mudados(raiz, ferramentas)
    if not lista:
        return autor, ""
    p = os.path.join(raiz, ARQ)
    atual = open(p, encoding="utf-8").read() if os.path.exists(p) else ""
    no_git = _git(raiz, "show", f"HEAD:{ARQ}")
    base = no_git.stdout if no_git.returncode == 0 else ""
    if _maior(atual) > _maior(base):
        return autor, ""   # a sessão já escreveu a entrada deste ciclo
    n = _maior(atual) + 1
    if n == 0:
        n = 1
    quando = time.strftime("%d/%m/%Y %H:%M", time.gmtime(time.time() - 3 * 3600))
    arquivos = ", ".join(f"`{c}` ({s})" for s, c in lista[:25]) + (f" e mais {len(lista) - 25}" if len(lista) > 25 else "")
    entrada = (f"## v{n} · {quando} · {autor}\n"
               f"- **Arquivos:** {arquivos}\n"
               "- **O que mudou e por quê:** *(pendente: a sessão não escreveu; a próxima completa)*\n"
               f"- **Onde:** {socket.gethostname()}\n\n")
    if ver:
        return autor, entrada
    if not atual:
        nome = cfg.get("nome") or os.path.basename(raiz)
        atual = _cabecalho(dono, nome)
    if MARCA not in atual:
        atual = atual.rstrip("\n") + "\n\n" + MARCA + "\n"
    atual = atual.replace(MARCA, MARCA + "\n\n" + entrada.rstrip("\n") + "\n", 1)
    atual = re.sub(r"\n{3,}", "\n\n", atual)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(atual)
    return autor, f"🏷️ versão v{n} do kernel aberta em {ARQ} ({autor}), sem descrição: a sessão completa o que mudou e por quê"


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8")
    raiz = _git(os.path.dirname(os.path.abspath(__file__)), "rev-parse", "--show-toplevel").stdout.strip()
    autor = sys.argv[sys.argv.index("--autor") + 1] if "--autor" in sys.argv else None
    ferr = os.path.relpath(os.path.dirname(os.path.abspath(__file__)), raiz).replace("\\", "/")
    a, txt = registrar(raiz, autor, ferr, ver="--ver" in sys.argv)
    print(txt or f"nada de estrutura para versionar ({a})")
