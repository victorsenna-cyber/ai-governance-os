"""Trava da condição de pagamento da implementação (PRICING-E-CAPACIDADE §5).

Regra da casa: implementação sempre em valor cheio ou dividida no cartão, em até 12×; nunca Pix dividido.
Por que existe como trava: regra que mora só no texto escorrega na próxima oferta escrita sob pressa. Esta trava
roda sobre a proposta, oferta ou aditivo antes do PDF (ARVORE-ESCRITA, linha de proposta; METODO-ANCORAGEM-DE-PROPOSTA §2, Gate G).

Uso: python3 condicao-pagamento.py <arquivo.md|.html> [...]   → sai 1 se achar Pix dividido ou parcelamento acima de 12×.
     python3 condicao-pagamento.py --autoteste
Exceção só pela palavra do operador sobre aquela conta (dinheiro, item 1): marque a linha com `<!-- pagamento: exceção operador:<data> -->`.
"""
import re
import sys

PIX_DIVIDIDO = re.compile(
    r"\b(?:pix|ted)\b[^\n]{0,120}?(?:\b(?:metade|entrada|sinal|complemento|duas (?:parcelas|metades|vezes))\b|\b50\s?%|\b2\s?[x×](?!\w))|"
    r"(?:\b(?:metade|entrada|sinal|duas (?:parcelas|metades))\b|\b50\s?%)[^\n]{0,120}?\b(?:pix|ted)\b", re.I)
ACIMA_DE_12 = re.compile(r"\b(?:at[ée]\s+|em\s+)?(1[3-9]|[2-9]\d)\s?(?:[x×](?!\w)|vezes\b|parcelas\b)", re.I)
EXCECAO = re.compile(r"pagamento:\s*exce[çc][ãa]o operador:", re.I)


def achados(texto):
    out = []
    for n, linha in enumerate(texto.splitlines(), 1):
        if EXCECAO.search(linha):
            continue
        if PIX_DIVIDIDO.search(linha):
            out.append((n, "Pix dividido", linha.strip()[:160]))
        m = ACIMA_DE_12.search(linha)
        if m:
            out.append((n, f"parcelamento em {m.group(1)}× (teto 12×)", linha.strip()[:160]))
    return out


def autoteste():
    casos = [
        ("No mínimo 50%, {{VALOR}}, por Pix ou TED, até 23h59.", True),
        ("entrada no Pix ou no cartão em até 18×, pelo link", True),
        ("Um sinal de {{VALOR}} por Pix segura a condição inteira", True),
        ("Pix em duas metades de {{VALOR}}", True),
        ("{{VALOR}}, em seis parcelas de {{VALOR}}, no cartão.", False),
        ("6 parcelas de {{VALOR}}, sem juros. Em mais parcelas, até 12, com a taxa da operadora.", False),
        ("{{VALOR}} à vista, por Pix.", False),
        ("Pagamento por Pix para [chave Pix]", False),
        ("entrada de 50% por Pix <!-- pagamento: exceção operador:AAAA-MM-DD -->", False),
    ]
    falhas = 0
    for t, espera in casos:
        r = bool(achados(t))
        if r != espera:
            falhas += 1
            print(f"FALHA: {t!r} → {r}, esperado {espera}")
    print(f"{len(casos) - falhas}/{len(casos)} ok")
    return 1 if falhas else 0


def main(argv):
    if not argv or argv[0] == "--autoteste":
        return autoteste()
    total = 0
    for caminho in argv:
        with open(caminho, encoding="utf-8", errors="replace") as f:
            for n, tipo, linha in achados(f.read()):
                total += 1
                print(f"❌ {caminho}:{n} · {tipo} · {linha}")
    if total:
        print("Implementação: valor cheio ou cartão em até 12×, nunca Pix dividido (PRICING-E-CAPACIDADE §5).")
        return 1
    print("✅ condição de pagamento dentro da régua")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
