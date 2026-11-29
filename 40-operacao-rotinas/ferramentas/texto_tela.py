# -*- coding: utf-8 -*-
"""
texto_tela.py — o texto do repo, limpo para a tela do painel do sistema. Sem modelo: só expressão regular.

O repo escreve para a casa: "(DEC-AB-29)", "(cartão D-AAAA-MM-DD-904)", "(T-AAAA-MM-DD-009)", "⟲ DD/MM 09h22 —",
"STATUS §6", "(R13-02)", caminhos de pasta. Na tela do operador isso é ruído. O id continua no campo dele, no payload,
para o detalhe técnico; o que se limpa é só o texto que se lê.

  limpar(s)          tira os códigos e caminhos e arruma o que sobrou (parênteses vazios, separador solto, espaço dobrado)
  curto(s, n=110)    limpa e, se passar de n, corta no primeiro limite de frase ("; ", " — ", ". ", " · ");
                     se ainda passar, corta na última palavra inteira com reticências
  tem_codigo(s)      True se sobrou código (a régua do --verificar do painel-projetos.py)

Quem usa: painel-projetos.py (contas, marcos, tasks, a receber, entregáveis, comercial), despachante_painel.py
(tasks do despachante) e acoes_do_painel.py (que casa o texto limpo que a tela devolve com a linha crua do PAINEL.md).

  python3 -X utf8 texto_tela.py --testar      os casos de regressão
  python3 -X utf8 texto_tela.py "texto"       mostra limpar() e curto()
"""
import re
import sys

# o que sai do texto (ordem importa: o mais específico primeiro)
_CODIGOS = [
    # cartão de decisão com o código: "(cartão D-…)", "cartão D-…", "cartao D-… B"
    r"\(\s*cart[aã]o\s+[^)]*\)",
    # códigos de decisão, com faixa e adendo: DEC-AB-29, DEC-AB-45/46, DEC-CD-10 a 13, DEC-EF-01 07 12, DEC-036, "DEC-AB-36 adendo"
    r"\bDEC-(?:[A-Z]{1,4}-)?\d+(?:(?:\s*/\s*|\s*,\s*|\s+a\s+|\s+e\s+|\s+)\d+\b)*(?:,?\s+adendo(?:\s+\d{1,2}[:h]\d{2})?)?",
    # task e cartão: T-AAAA-MM-DD-009, D-AAAA-MM-DD-901/902/903, "e -004"
    r"\b[TD]-\d{4}-\d{2}-\d{2}-\d+(?:\s*/\s*\d+)*(?:\s+e\s+-\d+)?\b",
    # itens de captura e de ordem: CX-AAAAMMDD-HHMMSS-01/02, CX-…-01, O-AAAAMMDD-HHMMSS-7f1b
    r"\bCX-[\d…]+(?:-[\w…]+)*(?:\s*/\s*\d+)*(?:\.\.\d+)?(?:\s+e\s+-\d+)?",
    r"\bO-\d{8}-\d{6}-\w+",
    # pendência e registro de call: P-AB-04, R13-02, R11-01, C10-19
    r"\bP-[A-Z]{2}-\d+\b",
    r"\bR\d+-\d+\b",
    r"\bC\d+-\d+\b",
    # id de fila entre crases: `AAAAMMDD-HHMMSS-2acf`
    r"`?\b\d{8}-\d{6}-[0-9a-f]{4}\b`?",
    # seção de arquivo: "STATUS §6 item 5", "§1 do STATUS", "§ 5.1", "§1/§2/§5"
    r"\bSTATUS(?:\.md)?\s*§\s*\d+(?:[.-]\w+)*(?:\s*(?:/|e|,)\s*§?\s*\d+(?:\.\d+)*)*(?:\s+item\s+\d+)?",
    r"§\s*\d+(?:\.\d+)*(?:-bis)?(?:\s*(?:/|,|e)\s*§\s*\d+(?:\.\d+)*)*(?:\s+(?:item|itens)\s+\d+(?:[–-]\d+)?)?(?:\s+do\s+STATUS)?",
    r"§\s*[A-ZÀ-Ú][\wÀ-ú]+",
    # marca de propagação: "⟲ DD/MM 09h22 —", "⟲ DD/MM 17:06", "⟲"
    r"⟲\s*(?:\d{1,2}/\d{1,2}(?:\s+\d{1,2}[h:]\d{2})?)?\s*(?:—\s*)?",
    # caminho de arquivo e de pasta (com ou sem crase)
    r"`[^`]*`",
    # caminho com espaço que começa numa raiz conhecida: vai até o próximo separador
    r"(?<![\w/])(?:clientes|parceiros|entregaveis|contatos|40-operacao-rotinas|30-comercial|60-planos|90-templates|980-web-design|\d{2} - [^/;,)]+)/"
    r"(?:[^;,)/]+/)*(?:[^;,)/]*?\.(?:md|py|json|jsonl|html|pdf|txt)\b|[^;,)/\s]*)",
    # nome de arquivo da casa sem pasta, em maiúsculas (DECISOES.md, STATUS.md): fica o nome, sai a extensão
    (r"(?<![\w/.\-])([A-Z][A-Z0-9]+(?:-[A-Z0-9]+)*)\.(?:md|json|jsonl)\b", r"\1"),
    r"(?<![\w/])(?:[\w.\-À-ú]+/)*[\w.\-À-ú]+\.(?:md|py|json|jsonl|sql|html|ts|mjs|bat|vbs)\b",
    r"(?<![\w/])[\w.\-À-ú]+(?:/[\w.\-À-ú]+)*/(?=[\s),;:]|$)",
]
_RE_CODIGOS = [(re.compile(p[0]), p[1]) if isinstance(p, tuple) else (re.compile(p), " ") for p in _CODIGOS]
# palavra que ficou órfã do código ("cartão", "na fila", "pela", "propagado para")
_ORFAS = re.compile(r"\s+(?:cart[aã]o(?:\s+de\s+decis[aã]o)?|pela|pelo|em|no|na|nos|nas|do|da|dos|das|para|de|com)(?=\s*(?:[;,)]|$))", re.I)
_CODIGO_RESTANTE = re.compile(r"\b[TD]-\d{4}-\d{2}-\d{2}-\d+\b|DEC-[A-Z]+-\d+")
_CONECTIVO_FINAL = re.compile(r"(?:\s+(?:e|ou|de|da|do|das|dos|com|para|a|o|as|os|em|no|na|que|pelo|pela))+$", re.I)
_FRASE = ("; ", " — ", ". ", " · ")
_MIN_FRASE = 20


def _arrumar(s):
    for _ in range(4):
        antes = s
        s = re.sub(r"\(\s*(?:[;,·—/+e]\s*)*\)", "", s)               # parêntese vazio ou só com separador
        s = re.sub(r"\(\s*[;,·—/]\s*", "(", s)                          # "( ; x" → "(x"
        s = re.sub(r"\s*[;,·/]\s*\)", ")", s)                           # "x ; )" → "x)"
        s = re.sub(r"(?:\s*[;,]\s*){2,}", "; ", s)                      # "; ;" → ";"
        s = re.sub(r"\s+([,;:)])", r"\1", s)                            # espaço antes de pontuação
        s = re.sub(r"\s+\.(?=\s|$)", ".", s)                              # (".tech" fica: só o ponto final)
        s = re.sub(r"\(\s+", "(", s)
        s = re.sub(r"\s{2,}", " ", s)
        s = re.sub(r"\s+—\s*(?=[,;.)]|$)", "", s)                     # travessão solto no fim
        s = _ORFAS.sub("", s)                                            # preposição que ficou sem o código depois dela
        s = s.strip(" ;,·—-:")
        if s == antes:
            break
    return s


def limpar(s):
    """O texto sem códigos de decisão, de task e de captura, sem seção de arquivo, sem caminho; o resto intacto."""
    if not isinstance(s, str) or not s:
        return s
    t = s.replace("\r", " ").replace("\n", " ").replace("⏎", " ")
    for r, troca in _RE_CODIGOS:
        t = r.sub(troca, t)
    t = _arrumar(t)
    return t


def _parenteses_ok(s):
    return s.count("(") == s.count(")")


def curto(s, n=110):
    """limpar() e, se passar de n caracteres, corta no primeiro limite de frase; se ainda passar, na última palavra."""
    t = limpar(s)
    if not isinstance(t, str) or len(t) <= n:
        return t
    cortes = sorted(i for sep in _FRASE for i in [m.start() for m in re.finditer(re.escape(sep), t)] if i >= _MIN_FRASE)
    for i in cortes:
        cand = t[:i].rstrip(" ;,·—:")
        if _parenteses_ok(cand):
            t = cand
            break
    if len(t) <= n:
        return t
    corte = t[:n - 1]
    if " " in corte:
        corte = corte[:corte.rfind(" ")]
    corte = corte.rstrip(" ;,·—:(")
    if not _parenteses_ok(corte) and "(" in corte:
        corte = corte[:corte.rfind("(")].rstrip(" ;,·—:")
    corte = _CONECTIVO_FINAL.sub("", corte).rstrip(" ;,·—:")       # "… e…" não: o corte não termina em conectivo
    return corte + "…"


def tem_codigo(s):
    return bool(isinstance(s, str) and _CODIGO_RESTANTE.search(s))


_CASOS = [
    ("O operador define produto, formato e preço (DEC-AB-03)", "O operador define produto, formato e preço"),
    ("Ratificar os preços-alvo das Etapas 1 e 2 (DEC-CD-10 a 13)", "Ratificar os preços-alvo das Etapas 1 e 2"),
    ("Preco da proposta para ela (cartao D-2026-01-11-904)", "Preco da proposta para ela"),
    ("Dar nome fixo ao mecanismo de diagnóstico (STATUS §6 item 5)", "Dar nome fixo ao mecanismo de diagnóstico"),
    ("Tela de programação de entregas + simulador de frete (DEC-AB-45/46); fronteira de contrato com o operador antes de produzir (R13-02)",
     "Tela de programação de entregas + simulador de frete; fronteira de contrato com o operador antes de produzir"),
    ("Corrigir no grupo o pedido da senha nova do GitHub (hipótese forte; cartão D-2026-01-04-003; DEC-AB-29) antes da call de 05/01",
     "Corrigir no grupo o pedido da senha nova do GitHub (hipótese forte) antes da call de 05/01"),
    ("⟲ 14/01 09h22 — o cliente encaminhou uma lead", "o cliente encaminhou uma lead"),
    ("O operador da o preco da proposta (cartao D-2026-01-11-904) e cola a mensagem que marca o retorno (T-2026-01-11-009)",
     "O operador da o preco da proposta e cola a mensagem que marca o retorno"),
    ("Mandar ao cliente o NDA (o NDA está pronto em entregaveis/2026-01-10 - nda/ e não foi enviado)", None),
    ("Desenhar o privilégio do anunciante (DEC-EF-23, C1) agora que as três fichas existem (DEC-EF-33)",
     "Desenhar o privilégio do anunciante (C1) agora que as três fichas existem"),
    ("Responder as 7 perguntas de fato (ATOS-DO-OPERADOR §1)", "Responder as 7 perguntas de fato (ATOS-DO-OPERADOR)"),
    ("texto sem nada", "texto sem nada"),
]


def _testar():
    falhas = 0
    for entrada, esperado in _CASOS:
        saida = limpar(entrada)
        ok = (esperado is None and not tem_codigo(saida)) or saida == esperado
        if not ok:
            falhas += 1
            print(f"✗ {entrada!r}\n   → {saida!r}\n   esperado {esperado!r}")
    longo = ("Setup completo 20/01 (servidor, chip, WhatsApp, CRM, painéis, planilha); antes disso, o cliente troca o chip, "
             "manda as medidas e abre o convite do sistema, que vence em 48 horas e precisa ser reenviado")
    c = curto(longo)
    if c != "Setup completo 20/01 (servidor, chip, WhatsApp, CRM, painéis, planilha)":
        falhas += 1
        print("✗ curto(frase):", c)
    c = curto("palavra " * 40)
    if not (len(c) <= 110 and c.endswith("…")):
        falhas += 1
        print("✗ curto(palavra):", c)
    if curto("") != "" or limpar(None) is not None:
        falhas += 1
        print("✗ vazio")
    print("✅ texto_tela: casos ok" if not falhas else f"🔴 texto_tela: {falhas} caso(s) falharam")
    return 1 if falhas else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    if len(sys.argv) > 1 and sys.argv[1] == "--testar":
        sys.exit(_testar())
    for a in sys.argv[1:]:
        print("limpar:", limpar(a))
        print("curto: ", curto(a))
