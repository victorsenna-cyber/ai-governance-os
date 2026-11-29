# -*- coding: utf-8 -*-
"""
medir-contexto.py — carga fixa de contexto por sessão, a partir dos arquivos do repo, e o TETO dela.

Tipo: ferramenta (00-core/TAXONOMIA-DE-ARTEFATOS.md) · N0, sem modelo.

Soma o que entra antes do primeiro pedido: o CLAUDE.md, os arquivos do 00-core/ que o CLAUDE.md §3
manda carregar SEMPRE (lista CORE_SEMPRE, abaixo), a memória do Claude Code (só existe no PC) e as
descrições das skills e agentes locais (.claude/skills, .claude/agents). Mede também o que cada
árvore e o STATUS.md custam quando carregados. Conversão: 1 token ≈ 3,5 caracteres (português).

Desde 18/11/2026 (dieta do kernel, T-2026-11-11-003, plano em
60-planos/iteracao-derivados/PLANO-ITERACAO-DERIVADOS-2026-11-11.md §9 e §10) é também a fonte do teto:
  CLAUDE.md      ≤ 30.000 caracteres · ≤ 220 linhas · ≤ 8 🔴
  carga fixa     ≤ 77.000 caracteres (~22 mil tokens)
  cada árvore    ≤ 31.500 caracteres (~9 mil tokens); as que já estavam acima no dia do corte têm
                 teto próprio em TETO_ARVORE_EXCECAO, que só pode descer
  00-core/*.md   todo arquivo classificado: CORE_SEMPRE (e citado no CLAUDE.md §3) ou CORE_POR_ARVORE
                 (e citado na árvore que o carrega)
O verificar-propagacao.py chama conferir_teto() e REPROVA a tarefa se algum teto estourar.

  python3 medir-contexto.py              → imprime e grava 40-operacao-rotinas/tokens/CARGA-FIXA.md
  python3 medir-contexto.py --teto       → só a conferência do teto (exit 1 se estourou)
  python3 medir-contexto.py --sem-gravar → imprime sem gravar
"""
import argparse, datetime, glob, io, os, re, sys

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CPT = 3.5

# ---- o que carrega sempre (CLAUDE.md §3) e o que carrega pela árvore ----
CORE_SEMPRE = [
    "POLITICAS-DE-DECISAO.md", "COMPLIANCE-DE-OUTPUT.md", "CULTURA.md", "PRINCIPIO-CONTINUUM.md",
    "MODOS-DE-RESPOSTA.md", "CRITERIOS-DE-CLASSIFICACAO.md", "GLOSSARIO-KPIS.md",
]
CORE_POR_ARVORE = {  # arquivo do 00-core → árvores que mandam abri-lo
    "TAXONOMIA-DE-ARTEFATOS.md": ["CASA"],
    "PROTOCOLO-MULTI-MODELO.md": ["CASA", "OPERACAO"],
    "BLITZSCALING.md": ["NEGOCIO"],
    "MANIFESTO.md": ["NEGOCIO"],
}

# ---- os tetos ----
TETO_KERNEL_CHARS = 30000
TETO_KERNEL_LINHAS = 220
TETO_KERNEL_VERMELHOS = 8
TETO_CARGA_FIXA = 77000
TETO_ARVORE = 31500
# Árvore acima do teto comum só entra aqui com teto próprio que SÓ PODE DESCER e task de dieta aberta.
# Vazio desde 20/11/2026: OPERAÇÃO e ESCRITA (44.500 e 33.000 de 18/11) cabem no teto comum depois da
# dieta das árvores (T-2026-11-18-001, 40-operacao-rotinas/tokens/DIETA-DAS-ARVORES-2026-11.md); o detalhe
# de cada linha desceu para 00-core/roteador/operacao/ e 00-core/roteador/escrita/, que não contam no teto.
TETO_ARVORE_EXCECAO = {}

# ---- a medida de antes da dieta (18/11/2026, 00h02), para as duas colunas do CARGA-FIXA.md ----
ANTES = {
    "CLAUDE.md": 95433, "00-core fixo": 103081, "memória MEMORY.md (índice)": 16592,
    "descrições de skills e agentes": 5171, "total sempre": 220277,
}


def chars(p):
    try:
        return len(io.open(p, encoding="utf-8", errors="replace").read())
    except OSError:
        return 0


def ler(p):
    try:
        return io.open(p, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


def descricao(p):
    t = ler(p)
    m = re.match(r"^---\r?\n(.*?)\r?\n---", t, re.S)
    if not m:
        return 0
    d = re.search(r"(?m)^description:\s*(.*)$", m.group(1))
    return len(d.group(1)) if d else 0


def tok(c):
    return int(c / CPT)


def fmt(n):
    return f"{n:,}".replace(",", ".")


def medir(raiz=RAIZ):
    """Devolve a medida inteira num dicionário (sem imprimir nem gravar)."""
    kernel = ler(os.path.join(raiz, "CLAUDE.md"))
    sempre = [("CLAUDE.md", len(kernel))]
    core = 0
    for nome in CORE_SEMPRE:
        c = chars(os.path.join(raiz, "00-core", nome)); core += c
        sempre.append(("00-core/" + nome, c))
    mem = 0
    for p in glob.glob(os.path.join(os.path.expanduser("~"), ".claude", "projects", "*", "memory", "MEMORY.md")):
        if "Governan" in p and "template" not in p.lower() and "demo" not in p.lower() and "backup" not in p.lower():
            mem = max(mem, chars(p))
    sempre.append(("memória MEMORY.md (índice; só no PC)", mem))
    sk = [descricao(p) for p in glob.glob(os.path.join(raiz, ".claude", "skills", "*", "SKILL.md"))]
    ag = [descricao(p) for p in glob.glob(os.path.join(raiz, ".claude", "agents", "*.md"))]
    sempre.append((f".claude/skills — descrições de {len(sk)} skills", sum(sk)))
    sempre.append((f".claude/agents — descrições de {len(ag)} agentes", sum(ag)))
    por_arvore = []
    for nome, arvs in sorted(CORE_POR_ARVORE.items()):
        por_arvore.append(("00-core/" + nome, chars(os.path.join(raiz, "00-core", nome)), arvs))
    arvores = [(os.path.basename(p), chars(p)) for p in sorted(glob.glob(os.path.join(raiz, "00-core", "roteador", "ARVORE-*.md")))]
    return {
        "sempre": sempre, "total": sum(c for _, c in sempre), "core_fixo": core, "memoria": mem,
        "descricoes": sum(sk) + sum(ag), "por_arvore": por_arvore, "arvores": arvores,
        "kernel_chars": len(kernel), "kernel_linhas": len(kernel.splitlines()), "kernel_vermelhos": kernel.count("🔴"),
        "status": chars(os.path.join(raiz, "STATUS.md")),
    }


def conferir_teto(raiz=RAIZ):
    """(ok, linhas): o teto do kernel, da carga fixa e das árvores, e a classificação do 00-core/."""
    m = medir(raiz)
    linhas, ok = [], True

    def item(passou, texto):
        nonlocal ok
        ok = ok and passou
        linhas.append(("- ✅ " if passou else "- 🔴 ") + texto)

    item(m["kernel_chars"] <= TETO_KERNEL_CHARS, "`CLAUDE.md`: %s caracteres (teto %s)" % (fmt(m["kernel_chars"]), fmt(TETO_KERNEL_CHARS)))
    item(m["kernel_linhas"] <= TETO_KERNEL_LINHAS, "`CLAUDE.md`: %d linhas (teto %d)" % (m["kernel_linhas"], TETO_KERNEL_LINHAS))
    item(m["kernel_vermelhos"] <= TETO_KERNEL_VERMELHOS, "`CLAUDE.md`: %d 🔴 (teto %d)" % (m["kernel_vermelhos"], TETO_KERNEL_VERMELHOS))
    item(m["total"] <= TETO_CARGA_FIXA, "carga fixa: %s caracteres, ~%s tokens (teto %s)" % (fmt(m["total"]), fmt(tok(m["total"])), fmt(TETO_CARGA_FIXA)))
    for nome, c in m["arvores"]:
        teto = TETO_ARVORE_EXCECAO.get(nome, TETO_ARVORE)
        if c > teto:
            item(False, "`%s`: %s caracteres (teto %s%s)" % (nome, fmt(c), fmt(teto), ", teto próprio que só desce" if nome in TETO_ARVORE_EXCECAO else ""))
    acima = [n for n, c in m["arvores"] if c > TETO_ARVORE and c <= TETO_ARVORE_EXCECAO.get(n, TETO_ARVORE)]
    item(True, "árvores: %d dentro do teto de %s%s" % (
        len(m["arvores"]) - len(acima), fmt(TETO_ARVORE),
        ("; %s seguem acima dele, dentro do teto próprio (dieta em aberto)" % ", ".join("`%s`" % a for a in acima)) if acima else ""))
    # classificação do 00-core/
    kernel = ler(os.path.join(raiz, "CLAUDE.md"))
    i = kernel.find("**Carregar sempre:**"); j = kernel.find("\n", i) if i >= 0 else -1
    linha_carga = kernel[i:j] if i >= 0 else ""
    existentes = sorted(os.path.basename(p) for p in glob.glob(os.path.join(raiz, "00-core", "*.md")))
    sem_classe = [f for f in existentes if f not in CORE_SEMPRE and f not in CORE_POR_ARVORE]
    item(not sem_classe, "`00-core/*.md` classificado em sempre ou por árvore" + ("" if not sem_classe else ": falta classificar " + ", ".join(sem_classe) + " (em `medir-contexto.py`)"))
    fora_kernel = [f for f in CORE_SEMPRE if f not in linha_carga]
    item(not fora_kernel, "os %d arquivos do sempre citados no `CLAUDE.md` §3" % len(CORE_SEMPRE) + ("" if not fora_kernel else ": faltam " + ", ".join(fora_kernel)))
    sem_rota = []
    for nome, arvs in sorted(CORE_POR_ARVORE.items()):
        for a in arvs:
            if nome not in ler(os.path.join(raiz, "00-core", "roteador", "ARVORE-%s.md" % a)):
                sem_rota.append("%s (ARVORE-%s)" % (nome, a))
    item(not sem_rota, "arquivos do 00-core que carregam por árvore citados na árvore" + ("" if not sem_rota else ": faltam " + ", ".join(sem_rota)))
    return ok, linhas


def relatorio(m):
    hoje = datetime.date.today()
    L = [f"# CARGA FIXA DE CONTEXTO — medida em {hoje:%d/%m/%Y}", "",
         "> Gerado por `40-operacao-rotinas/ferramentas/medir-contexto.py`. 1 token ≈ 3,5 caracteres. "
         "**Sempre** = entra em toda sessão (o `CLAUDE.md` §3 lista). **Por árvore** = quando a árvore é carregada. **STATUS** = quando lido.", "",
         "## Antes e depois da dieta do kernel (18/11/2026)", "",
         "| peça | antes (caracteres) | antes (tokens) | hoje (caracteres) | hoje (tokens) | variação |", "|---|---:|---:|---:|---:|---:|"]
    hoje_v = {"CLAUDE.md": m["kernel_chars"], "00-core fixo": m["core_fixo"], "memória MEMORY.md (índice)": m["memoria"],
              "descrições de skills e agentes": m["descricoes"], "total sempre": m["total"]}
    for k in ("CLAUDE.md", "00-core fixo", "memória MEMORY.md (índice)", "descrições de skills e agentes", "total sempre"):
        a, h = ANTES[k], hoje_v[k]
        neg = "**" if k == "total sempre" else ""
        L.append(f"| {neg}{k}{neg} | {fmt(a)} | {fmt(tok(a))} | {fmt(h)} | {neg}{fmt(tok(h))}{neg} | {round((h - a) * 100 / a):+d}% |")
    L += ["", "## Sempre (antes do primeiro pedido)", "", "| peça | caracteres | tokens |", "|---|---:|---:|"]
    for nome, c in m["sempre"]:
        L.append(f"| {nome} | {fmt(c)} | {fmt(tok(c))} |")
    L.append(f"| **total sempre** | {fmt(m['total'])} | **{fmt(tok(m['total']))}** |")
    ok, linhas = conferir_teto(RAIZ)
    L += ["", "## Teto (" + ("✅ dentro" if ok else "🔴 ESTOURADO") + ")", ""] + linhas
    L += ["", "## Por árvore (uma por pedido)", "", "| árvore | caracteres | tokens | sessão com esta árvore |", "|---|---:|---:|---:|"]
    for nome, c in m["arvores"]:
        L.append(f"| {nome} | {fmt(c)} | {fmt(tok(c))} | {fmt(tok(m['total'] + c))} |")
    L += ["", "## Do `00-core/` que carrega pela árvore (saiu do sempre em 18/11/2026)", "", "| arquivo | caracteres | tokens | árvore |", "|---|---:|---:|---|"]
    for nome, c, arvs in m["por_arvore"]:
        L.append(f"| {nome} | {fmt(c)} | {fmt(tok(c))} | {', '.join(arvs)} |")
    st = m["status"]
    L += ["", "## STATUS.md (quando lido inteiro)", "",
          f"- {fmt(st)} caracteres ≈ **{fmt(tok(st))} tokens**. O `CLAUDE.md` §3 manda ler só o topo; inteiro, a sessão típica (sempre + árvore média + STATUS) ficaria em ≈ {fmt(tok(m['total'] + st) + 1000)} tokens antes do pedido.", ""]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--teto", nargs="?", const=1, default=0,
                    help="só confere o teto (exit 1 se estourou); um número depois dele é aceito e ignorado (uso antigo)")
    ap.add_argument("--sem-gravar", action="store_true")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if a.teto:
        ok, linhas = conferir_teto(RAIZ)
        print("\n".join(linhas)); print("\n**Teto:**", "✅ dentro" if ok else "🔴 estourado")
        sys.exit(0 if ok else 1)
    txt = relatorio(medir(RAIZ))
    if not a.sem_gravar:
        os.makedirs(os.path.join(RAIZ, "40-operacao-rotinas", "tokens"), exist_ok=True)
        io.open(os.path.join(RAIZ, "40-operacao-rotinas", "tokens", "CARGA-FIXA.md"), "w", encoding="utf-8", newline="\n").write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main()
