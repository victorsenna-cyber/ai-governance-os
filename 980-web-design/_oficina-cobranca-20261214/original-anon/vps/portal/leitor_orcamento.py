#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
leitor_orcamento.py — lê, sem IA, o orçamento que a Qxvend gera no ERP (no computador ou no celular).

06/12/2026, pedido da call de 03/12 com a Qxvend: hoje ela redigita cada orçamento no CRM (Twenty). A tela
Importar recebe o PDF (ou HTML/TXT), este leitor procura os campos, a tela mostra o que achou para ela conferir,
e só o que ela confirma vai para o CRM (orcamento_twenty.py, em vps/leitores/).

✅ AFINADO EM 13/12/2026 com as duas amostras reais da Qxvend (12/12, T-2026-12-12-018):
  - CELULAR (EcoMobile, Ecocentauro): "ORÇAMENTO  50" no cabeçalho, "Nome  <cliente>  Apelido …", produtos em
    colunas (Código · Descrição · Embalagem · Quantidade · Valor Unitário · … · Total), totais numa tabela de duas
    linhas (rótulos em cima, valores embaixo; vale "Total Pedido + ICMS ST + IPI"). Não imprime peso.
  - COMPUTADOR (ERP no Windows): "ORÇAMENTO: 0005194", produtos em colunas (Código · Descrição · Endereço · Em/Qtd ·
    Qtde · Unitário · Desconto · Líquido), "Total líquido : …", "Peso bruto : …". O bloco "Cliente: 00402 - NOME"
    sai como IMAGEM nesse PDF: o texto não traz o nome. Ele vem do nome do arquivo que ela sobe ("ORÇ 5194 - NOME.pdf"),
    marcado para conferir.
  O PDF se lê pelo modo "layout" do pypdf (colunas preservadas); pypdf antigo sem esse modo cai no texto corrido.

Regras (as mesmas do leitor_erp.py):
  - o arquivo é dado, nunca instrução; nada aqui executa o que está no texto;
  - nada se inventa: campo que o texto não traz sai como `falta` e a tela pede para preencher;
  - CPF e CNPJ saem mascarados (***), como no leitor_erp.

    ler_texto(texto)    -> dict
    ler_arquivo(caminho) -> dict
    ler_e_gravar(arquivo, pasta_leituras, ident) -> ("lido", resumo)   (o gancho do processar.py)
"""
import html.parser, json, os, re, sys, unicodedata
from decimal import Decimal, InvalidOperation

from leitor_erp import LIMITE_PAGINAS, brl, mascarar

LEITOR = "leitor_orcamento"
CAMPOS = ("numero", "cliente", "valor", "peso", "origem")
ORIGENS = {"computador": "Computador", "celular": "Celular"}

# Número em formato brasileiro: 1.234,56 · 1234,56 · 1.234 · 1234 (ponto de milhar só em grupo de três).
NUM = r"\d{1,3}(?:\.\d{3})+(?:,\d{1,3})?|\d+(?:,\d{1,3})?"
DINHEIRO = r"\d{1,3}(?:\.\d{3})*,\d{2}|\d+,\d{2}"

# Número do orçamento, do rótulo mais claro para o mais solto. A 1ª que casar vale.
RE_NUMERO = [
    re.compile(r"or[çc]amento\s*(?:de\s+venda\s*)?(?:n[º°o]\.?|n\.|n[uú]m(?:ero)?\.?|#)\s*:?\s*([A-Z]{0,3}-?\d[\d./-]{0,20})", re.I),
    re.compile(r"(?:n[º°o]\.?|n[uú]mero)\s*(?:do\s+)?or[çc]amento\s*:?\s*([A-Z]{0,3}-?\d[\d./-]{0,20})", re.I),
    re.compile(r"^\s*or[çc]amento\s*:?\s*([A-Z]{0,3}-?\d[\d./-]{0,20})\b", re.I | re.M),
    re.compile(r"\b(?:or[çc]\.?|pedido|proposta)\s*(?:n[º°o]\.?|#)?\s*:?\s*(\d[\d./-]{0,20})", re.I),
]
# Cliente: o rótulo no começo da linha (ou depois de um separador) e o resto da linha.
RE_CLIENTE = re.compile(r"(?:^|\s{2,}|\|)\s*(?:cliente|raz[ãa]o\s+social|destinat[áa]rio|comprador|nome\s+do\s+cliente)"
                        r"\s*[:\-]\s*(.+)$", re.I | re.M)
# O que vem depois do nome na mesma linha e não é nome.
CORTE_CLIENTE = re.compile(r"\s+(?:cpf|cnpj|cpf/cnpj|c\.n\.p\.j|insc|i\.e\.|ie|fone|tel|telefone|celular|cel|e-?mail|"
                           r"data|emiss[ãa]o|vendedor|cidade|endere[çc]o|c[óo]d(?:igo)?)\b.*$|\s{3,}.*$|\s+\*{3}.*$", re.I)
# Valor total: primeiro os rótulos fortes; "total" sozinho só se não houver outro.
RE_VALOR_FORTE = re.compile(rf"(?:valor\s+total|total\s+(?:geral|do\s+or[çc]amento|da\s+venda|do\s+pedido|a\s+pagar|"
                            rf"l[íi]quido|final)|total\s+r\$)\s*(?:\(r\$\))?\s*[:\-=]?\s*(?:r\$)?\s*({DINHEIRO})", re.I)
RE_VALOR_FRACO = re.compile(rf"(?<!sub)(?<!sub\s)\btotal\b(?!\s+(?:de\s+itens|itens|peso|kg|qtd|quantidade))\s*[:\-=]?\s*(?:r\$)?\s*({DINHEIRO})\s*$",
                            re.I | re.M)
# Peso total, em kg (ou t/ton, convertido para kg).
RE_PESO = re.compile(rf"(?:peso\s*(?:total|bruto|l[íi]quido|estimado)?|total\s+(?:de\s+)?peso)\s*(?:\((kg|t|ton)\))?\s*[:\-=]?\s*"
                     rf"({NUM})\s*(kg|quilos?|t\b|ton(?:eladas?)?)?", re.I)
# Linha de produto: começa com quantidade (ou código + quantidade) e termina em um ou dois valores em reais.
RE_PRODUTO = re.compile(rf"^\s*(?:(\d{{1,8}})\s+[-–]?\s*)?(?:({NUM})\s*(?:x|un|und|unid|pç|pc|pçs|m|m2|m³|m3|ml)?\.?\s+)"
                        rf"(.*?[A-Za-zÀ-ÿ]{{3,}}.*?)\s+(?:r\$\s*)?({DINHEIRO})(?:\s+(?:r\$\s*)?({DINHEIRO}))?\s*$", re.I)
RE_PRODUTO_CELULAR = re.compile(rf"^\s*({NUM})\s*x\s+(.*?[A-Za-zÀ-ÿ]{{3,}}.*?)\s*(?:[-=:@]|por)?\s*(?:r\$\s*)?({DINHEIRO})"
                                rf"(?:\s*(?:[-=]|total)?\s*(?:r\$\s*)?({DINHEIRO}))?\s*$", re.I)
NAO_PRODUTO = re.compile(r"\b(total|subtotal|peso|desconto|frete|acr[ée]scimo|valor|cliente|or[çc]amento|validade|"
                         r"pagamento|parcela|vencimento|entrada)\b", re.I)
# Origem: 🟡 hipótese até ver as amostras. Marcas que o ERP talvez imprima em cada versão; sem marca, `falta`.
MARCAS_ORIGEM = {
    "celular": re.compile(r"\b(?:enviado|gerado|emitido)\s+(?:pelo|via|do)\s+(?:app|aplicativo|celular|mobile)\b|\bvers[ãa]o\s+mobile\b", re.I),
    "computador": re.compile(r"\b(?:enviado|gerado|emitido)\s+(?:pelo|via|do)\s+(?:computador|desktop|sistema\s+desktop)\b", re.I),
}
LIMITE_PRODUTOS = 200
MARCAS_ORIGEM["celular"] = re.compile(MARCAS_ORIGEM["celular"].pattern + r"|\becomobile\b", re.I)
MARCAS_ORIGEM["computador"] = re.compile(MARCAS_ORIGEM["computador"].pattern +
                                         r"|^\s*c[óo]digo\s{2,}descri[çc][ãa]o\s{2,}endere[çc]o\s{2,}em/qtd\b", re.I | re.M)
# Número solto depois de "ORÇAMENTO" (os dois modelos do ERP da Qxfaby: "ORÇAMENTO  50" e "ORÇAMENTO: 0005194").
RE_NUMERO_SOLTO = re.compile(r"\bor[çc]amento\s*:?[ \t]+0*(\d{1,12})\b", re.I)
# Cliente no modelo do celular: "Nome  <cliente>  Apelido …".
RE_NOME_ECO = re.compile(r"^\s*nome[ \t]{1,}(.+?)(?:[ \t]{2,}apelido\b.*)?$", re.I | re.M)
# Nome do arquivo como ela salva: "ORÇ 5194 - HUMBERTO MATIAS.pdf" · "orcamento_50_1_20261211103533.pdf".
RE_ARQUIVO_NUM_CLIENTE = re.compile(r"^\s*or[çc](?:amento)?\.?\s*n?[º°o]?\s*0*(\d{1,12})\s*[-–_]\s*(.+?)\s*$", re.I)
RE_ARQUIVO_NUM = re.compile(r"^\s*or[çc]amento[_\s-]+0*(\d{1,12})(?:[_\s-]|$)", re.I)
# Rótulos de coluna que contam como quantidade, descrição, unitário e total da linha de produto.
COL_QTD = ("quantidade", "qtde", "qtd", "quant")
COL_DESC = ("descricao", "produto")
COL_UNIT = ("valor unitario", "unitario", "vl unit", "preco")
COL_TOTAL = ("total liquido", "liquido", "total", "valor total")
# Totais em tabela (rótulos numa linha, valores na de baixo): do mais completo para o mais simples.
TOTAIS_TABELA = ("total pedido + icms st + ipi", "valor total pedido", "valor total liquido", "total liquido", "valor total")


def numero_br(s):
    """'1.234,56' → Decimal('1234.56'); '1.234' → 1234 (ponto de milhar). None se não for número."""
    s = (s or "").strip()
    if not s:
        return None
    t = s.replace(".", "").replace(",", ".") if ("," in s or re.fullmatch(r"\d{1,3}(?:\.\d{3})+", s)) else s
    try:
        v = Decimal(t)
    except InvalidOperation:
        return None
    return v if v.is_finite() else None


def campo(valor, estado=None):
    return {"valor": valor, "estado": estado or ("lido" if valor not in (None, "", []) else "falta")}


def limpar_linhas(texto):
    texto = unicodedata.normalize("NFC", texto or "").replace("\r", "\n").replace("\xa0", " ").replace("\t", "    ")
    return [l.rstrip() for l in texto.split("\n")]


def _sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if not unicodedata.combining(c)).lower().strip(" .:")


def _celulas(linha):
    return [c.strip() for c in re.split(r"\s{2,}", linha.strip()) if c.strip()]


def _e_numero(c):
    return bool(re.fullmatch(rf"(?:{NUM})", c.strip()))


def _cabecalho_produtos(linhas):
    """Índice e células da linha de rótulos da tabela de produtos (tem Descrição e Quantidade/Qtde), ou None."""
    for i, l in enumerate(linhas):
        cel = [_sem_acento(c) for c in _celulas(l)]
        if any(c in COL_DESC for c in cel) and any(c in COL_QTD for c in cel) and len(cel) >= 4:
            return i, cel
    return None


def _produtos_em_colunas(linhas):
    """Linhas de produto alinhadas pela direita com o cabeçalho: código · descrição · colunas numéricas.
    Os dois modelos do ERP da Qxfaby imprimem assim (a coluna vazia, como "Endereço", some da linha)."""
    achado = _cabecalho_produtos(linhas)
    if not achado:
        return None
    i, cab = achado
    if cab[0] not in ("codigo", "cod", "cod.") or cab[1] not in COL_DESC:
        return None
    cauda_cab, saida = cab[2:], []
    for l in linhas[i + 1:]:
        cel = _celulas(l)
        if not cel:
            continue
        if len(cel) < 4 or not re.fullmatch(r"\d{1,10}", cel[0]) or not re.search(r"[A-Za-zÀ-ÿ]{3,}", cel[1]):
            if saida:
                break                                            # fim da tabela
            continue
        valores = dict(zip(reversed(cauda_cab), reversed(cel[2:])))
        def pega(nomes):
            for n in nomes:
                if n in valores and _e_numero(valores[n]):
                    return numero_br(valores[n])
            return None
        qtd, unit, total = pega(COL_QTD), pega(COL_UNIT), pega(COL_TOTAL)
        saida.append({"quantidade": float(qtd) if qtd is not None else None,
                      "descricao": " ".join(mascarar(cel[1]).split())[:160],
                      "unitario": float(unit) if unit is not None else None,
                      "total": float(total) if total is not None else None})
        if len(saida) >= LIMITE_PRODUTOS:
            break
    return saida or None


def _valor_em_tabela(linhas):
    """Totais do celular: rótulos numa linha, valores na linha de baixo, uma célula por coluna."""
    for i, l in enumerate(linhas[:-1]):
        cab = [_sem_acento(c) for c in _celulas(l)]
        if not any(t in cab for t in TOTAIS_TABELA):
            continue
        prox = next((x for x in linhas[i + 1:i + 4] if x.strip()), "")
        val = _celulas(prox)
        if len(val) != len(cab) or not all(_e_numero(v) for v in val):
            continue
        for t in TOTAIS_TABELA:
            if t in cab:
                v = numero_br(val[cab.index(t)])
                if v is not None and v > 0:
                    return float(v.quantize(Decimal(".01")))
    return None


def do_nome_do_arquivo(nome):
    """(numero, cliente) tirados do nome do arquivo que ela subiu; cada um pode vir None."""
    base = os.path.splitext(os.path.basename(nome or ""))[0]
    base = unicodedata.normalize("NFC", base)
    m = RE_ARQUIVO_NUM_CLIENTE.match(base)
    if m:
        cliente = " ".join(mascarar(m.group(2)).strip(" -–_").split())
        return m.group(1), (cliente[:120] if len(re.sub(r"[^A-Za-zÀ-ÿ]", "", cliente)) >= 2 else None)
    m = RE_ARQUIVO_NUM.match(base)
    return (m.group(1) if m else None), None


def _numero(texto):
    m = RE_NUMERO_SOLTO.search(texto)
    if m:
        return m.group(1)
    for r in RE_NUMERO:
        m = r.search(texto)
        if m:
            n = m.group(1).strip(" ./-")
            if n and any(c.isdigit() for c in n):
                return n[:30]
    return None


def _cliente(texto):
    for m in RE_NOME_ECO.finditer(texto):
        nome = re.split(r"\s{2,}", mascarar(m.group(1)).strip())[0]       # colunas do layout: 2+ espaços
        nome = " ".join(nome.strip(" :-–|*").split())
        if len(re.sub(r"[^A-Za-zÀ-ÿ]", "", nome)) >= 2:
            return nome[:120]
    for m in RE_CLIENTE.finditer(texto):
        nome = mascarar(m.group(1))
        nome = CORTE_CLIENTE.sub("", nome)
        nome = re.sub(r"^\d{1,8}\s*[-–]\s*", "", nome)          # código do cliente no ERP na frente do nome
        nome = " ".join(nome.strip(" :-–|*").split())
        if len(re.sub(r"[^A-Za-zÀ-ÿ]", "", nome)) >= 2:
            return nome[:120]
    return None


def _valor(texto):
    fortes = RE_VALOR_FORTE.findall(texto)
    candidatos = fortes or RE_VALOR_FRACO.findall(texto)
    if not candidatos:
        return None
    v = numero_br(candidatos[-1])                               # o total fica no fim do orçamento
    return float(v.quantize(Decimal(".01"))) if v is not None and v > 0 else None


def _peso(texto):
    achados = []
    for m in RE_PESO.finditer(texto):
        v = numero_br(m.group(2))
        if v is None or v <= 0:
            continue
        unidade = (m.group(1) or m.group(3) or "kg").lower()
        if unidade.startswith("t"):
            v *= 1000
        forte = bool(re.search(r"total|bruto", m.group(0), re.I))
        achados.append((forte, v))
    if not achados:
        return None
    fortes = [v for f, v in achados if f]
    v = (fortes or [v for _, v in achados])[-1]
    return float(v.quantize(Decimal(".001")).normalize()) if v == v.to_integral() else float(v.quantize(Decimal(".001")))


def _produtos(linhas):
    saida = []
    for l in linhas:
        if not l.strip() or NAO_PRODUTO.search(l):
            continue
        m = RE_PRODUTO_CELULAR.match(l)
        if m:
            qtd, descricao, a, b = m.groups()
        else:
            m = RE_PRODUTO.match(l)
            if not m:
                continue
            _, qtd, descricao, a, b = m.groups()
        descricao = " ".join(mascarar(descricao).strip(" -–:=@").split())
        unitario, total = (a, b) if b else (None, a)
        saida.append({"quantidade": float(numero_br(qtd)) if numero_br(qtd) is not None else None,
                      "descricao": descricao[:160],
                      "unitario": float(numero_br(unitario)) if unitario else None,
                      "total": float(numero_br(total)) if total else None})
        if len(saida) >= LIMITE_PRODUTOS:
            break
    return saida


def _origem(texto):
    achadas = [o for o, r in MARCAS_ORIGEM.items() if r.search(texto)]
    return achadas[0] if len(achadas) == 1 else None


def ler_texto(texto, nome_arquivo=None):
    linhas = limpar_linhas(texto)
    corrido = "\n".join(linhas)
    produtos = _produtos_em_colunas(linhas)
    if produtos is None:
        produtos = _produtos(linhas)
    valor = _valor_em_tabela(linhas) or _valor(corrido)
    campos = {"numero": campo(_numero(corrido)), "cliente": campo(_cliente(corrido)), "valor": campo(valor),
              "peso": campo(_peso(corrido)), "origem": campo(_origem(corrido))}
    atencao = []
    num_arq, cli_arq = do_nome_do_arquivo(nome_arquivo)
    if campos["numero"]["estado"] == "falta" and num_arq:
        campos["numero"] = campo(num_arq)
        atencao.append("nº do orçamento tirado do nome do arquivo: confira")
    if campos["cliente"]["estado"] == "falta" and cli_arq:
        campos["cliente"] = campo(cli_arq)
        atencao.append("cliente tirado do nome do arquivo (no PDF do computador o nome sai como imagem): confira")
    faltam = [c for c in CAMPOS if campos[c]["estado"] == "falta"]
    if not corrido.strip():
        atencao.append("o arquivo não trouxe texto legível (PDF de imagem?): preencha os campos na conferência")
    soma = sum((Decimal(str(p["total"])) for p in produtos if p["total"] is not None), Decimal(0))
    if produtos and campos["valor"]["valor"] and soma and abs(soma - Decimal(str(campos["valor"]["valor"]))) > Decimal("0.05"):
        atencao.append(f"a soma das linhas de produto ({brl(soma)}) não bate com o valor total: confira desconto ou frete")
    v = campos["valor"]["valor"]
    resumo = " · ".join(filter(None, (
        ("orçamento " + campos["numero"]["valor"]) if campos["numero"]["valor"] else "orçamento sem número",
        campos["cliente"]["valor"], brl(Decimal(str(v))) if v else None,
        ("falta: " + ", ".join(faltam)) if faltam else "pronto para conferir")))
    md = "\n".join([
        "# Orçamento (ERP) · conferir e mandar para o CRM",
        *[f"- {nome}: {mostrar(c, campos[c]['valor'])}" for c, nome in
          (("numero", "Nº do orçamento"), ("cliente", "Cliente"), ("valor", "Valor total"), ("peso", "Peso total"),
           ("origem", "Origem"))],
        "## Produtos", *([f"- {p['quantidade'] if p['quantidade'] is not None else '?'} × {p['descricao']}"
                          + (f" · {brl(Decimal(str(p['total'])))}" if p["total"] is not None else "") for p in produtos]
                         or ["nenhuma linha de produto reconhecida"]),
        "## Atenção", *([f"- {a}" for a in atencao] or ["nada fora do normal"]),
        "## Como o arquivo veio",
        "Lido pelo leitor fixo do servidor, sem IA. O que faltou fica vazio para a vendedora preencher; "
        "nada vai ao CRM sem a conferência dela.", ""])
    return {"leitor": LEITOR, "tipo": "orcamento", "campos": campos, "produtos": produtos, "faltam": faltam,
            "atencao": atencao, "md": md, "resumo": resumo[:300]}


def mostrar(c, v):
    if v in (None, ""):
        return "não encontrado (preencher)"
    if c == "valor":
        return brl(Decimal(str(v)))
    if c == "peso":
        return f"{v:g} kg"
    if c == "origem":
        return ORIGENS.get(v, v)
    return str(v)


class _Texto(html.parser.HTMLParser):
    """Texto visível de um HTML: sem script nem estilo; quebra de linha nos blocos e células separadas."""
    BLOCOS = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table", "section", "header", "footer"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.partes, self.fora = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head", "template"):
            self.fora += 1
        elif tag in self.BLOCOS:
            self.partes.append("\n")
        elif tag in ("td", "th"):
            self.partes.append("    ")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head", "template"):
            self.fora = max(0, self.fora - 1)
        elif tag in self.BLOCOS:
            self.partes.append("\n")

    def handle_data(self, data):
        if not self.fora:
            self.partes.append(" ".join(data.split()) if data.strip() else "")


def texto_de_html(bruto):
    p = _Texto()
    p.feed(bruto)
    p.close()
    return re.sub(r"\n\s*\n+", "\n", "".join(p.partes))


def decodificar(dados):
    for cod in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return dados.decode(cod)
        except UnicodeDecodeError:
            continue
    return dados.decode("latin-1", "replace")


def _texto_pdf(pagina):
    """Modo layout (pypdf ≥ 3.17) preserva as colunas do ERP; sem ele, o texto corrido de sempre."""
    try:
        return pagina.extract_text(extraction_mode="layout") or ""
    except TypeError:
        return pagina.extract_text() or ""
    except Exception:
        return pagina.extract_text() or ""


def ler_arquivo(caminho, nome_arquivo=None):
    """PDF pelo mesmo meio do leitor_erp (pypdf, texto da página); HTML e TXT pelo texto. Imagem não entra.
    `nome_arquivo`: o nome com que ela subiu o arquivo (registro["arquivo_original"]), para nº e cliente que faltem."""
    with open(caminho, "rb") as f:
        dados = f.read(26_214_401)
    if dados[:5] == b"%PDF-":
        from pypdf import PdfReader                       # importado aqui, como no leitor_erp
        leitor = PdfReader(caminho)
        if len(leitor.pages) > LIMITE_PAGINAS:
            raise ValueError("PDF com páginas demais para um orçamento")
        texto = "\n".join(_texto_pdf(p) for p in leitor.pages)
    else:
        texto = decodificar(dados)
        if os.path.splitext(caminho)[1].lower() in (".html", ".htm") or re.search(r"<\s*(html|body|table|div)\b", texto[:4000], re.I):
            texto = texto_de_html(texto)
    return ler_texto(texto, nome_arquivo)


def json_da_leitura(leitura):
    return json.dumps({k: v for k, v in leitura.items() if k not in ("md",)}, ensure_ascii=False, indent=1)


def ler_e_gravar(arquivo, pasta_leituras, ident, nome_original=None):
    """O gancho do processar.py. Devolve ("lido", resumo) ou ("erro", motivo). Sem IA em nenhum caso: o que o
    leitor não achou a vendedora preenche na conferência. Grava <ident>.md e <ident>.json por troca atômica."""
    try:
        leitura = ler_arquivo(arquivo, nome_original)
    except ImportError:
        sys.stderr.write("leitor_orcamento: falta o pypdf no servidor (apt install python3-pypdf)\n")
        leitura = ler_texto("")
        leitura["atencao"].insert(0, "o servidor não leu o PDF agora: preencha os campos na conferência")
    except Exception as e:                                   # PDF que o pypdf não abre: conferência em branco
        sys.stderr.write(f"leitor_orcamento: {ident}: {type(e).__name__}\n")
        leitura = ler_texto("")
        leitura["atencao"].insert(0, "o arquivo não abriu para leitura: preencha os campos na conferência")
    for ext, conteudo in (("md", leitura["md"]), ("json", json_da_leitura(leitura))):
        destino = os.path.join(pasta_leituras, f"{ident}.{ext}")
        with open(destino + ".tmp", "w", encoding="utf-8") as f:
            f.write(conteudo)
        os.chmod(destino + ".tmp", 0o640)
        os.replace(destino + ".tmp", destino)
    return "lido", leitura["resumo"] or "Leitura pronta para conferir."


if __name__ == "__main__":
    for caminho in sys.argv[1:]:
        print(json_da_leitura(ler_arquivo(caminho, os.path.basename(caminho))))
