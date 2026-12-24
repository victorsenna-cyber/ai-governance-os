#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gerar_contrato.py — contrato em Markdown -> PDF no padrão de contrato da Continuum.
Modelo 14 do 90-templates/CATALOGO-PDF.md. Regra e uso por extenso: README.md desta pasta.

    python3 -X utf8 gerar_contrato.py contrato.md                      -> contrato.pdf e contrato.html ao lado
    python3 -X utf8 gerar_contrato.py contrato.md saida.pdf --id "Contrato de Assessoria · Cliente"
    ... --variante b|a|c    o desenho do topo e do fim. Sem o argumento vale a b, Fita a 30 graus
                          (escolha do operador); a e c ficam como alternativas
    ... --paginas pasta/      grava todas as páginas em PNG, para olhar antes de enviar
    ... --interno             versão para o NOSSO advogado: mantém nota interna e pontos para o advogado
    ... --exigir-completo     reprova se sobrar campo em aberto ([assim] ou {{assim}}): a versão que vai para assinar
    ... --letra-maior         corpo de 11 pt no lugar de 9,7 (o resto acompanha): para a conta que pede letra maior

O padrão é só a casca. O texto jurídico entra sem mudar uma vírgula, e o gerador CONFERE isso:
extrai o texto do PDF pronto e compara, caractere a caractere, com o do .md. Diferente = reprovado.

O que o gerador faz com o .md (os templates de 80-juridico/contratos/ e o contrato de conta):
  corta    o que não é texto do contrato: o cabeçalho (tudo antes do primeiro "## " ou, se houver,
           tudo até a linha "<!-- CONTRATO: ... -->"), a "(Nota interna: ...)", o bloco "rodapé
           interno" / "Pontos para o advogado", o sinal de balança, a marca [REVISÃO DE ADVOGADO],
           a "Nota da minuta" e a linha final "*Template criado...*". Todo corte é listado na saída.
           Com --interno só o cabeçalho é cortado: o resto fica, marcado, para o nosso advogado.
  "# "     título do instrumento, quando o .md tem um (a linha seguinte, se curta, é o subtítulo)
  "## "    sem "# ", o primeiro é o título; "## Anexo ..." abre página nova; outro "## " é seção
  "### "   cláusula
  [campo: x]  campo de formulário (um anexo que se preenche depois): fica marcado e não conta
  1.1. a)  número pendurado na coluna da esquerda; a numeração é a do texto, nunca refeita
  [campo]  fica marcado enquanto não for preenchido; havendo campo em aberto, o rodapé diz MINUTA
  ____     linha de assinatura desenhada, com o nome que estiver escrito ao lado

A marca vem do kit por código (ornamentos.py). A impressão e a conferência de fonte, página em
branco e página rala são as do pdf-noturno/gerar_pdf.py: aqui não se reinventa.
Precisa de: markdown, PyMuPDF, Chrome.
"""
import base64
import html as html_mod
import pathlib
import re
import sys
import unicodedata

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "pdf-noturno"))
sys.path.insert(0, str(AQUI))

import markdown                      # noqa: E402
import gerar_pdf                     # noqa: E402  (pdf-noturno: imprimir + conferir)
import ornamentos                    # noqa: E402

fitz = gerar_pdf.fitz
MM = 72 / 25.4
LETRA_MAIOR = 1.134                  # 9,7 pt x 1,134 = 11 pt
RODAPE_MAX = 92                      # caracteres que cabem na linha do rodapé (6,6 pt, 1,56 mm por caractere)

FONTES = [   # (família, peso, estilo, arquivo). Estáticas: fonte variável sai Type3 no PDF.
    ("Inter", 400, "normal", AQUI.parent / "pdf-noturno" / "fontes" / "inter-400.woff2"),
    ("Inter", 600, "normal", AQUI.parent / "pdf-noturno" / "fontes" / "inter-600.woff2"),
    ("Inter", 700, "normal", AQUI.parent / "pdf-noturno" / "fontes" / "inter-700.woff2"),
    ("Inter", 500, "normal", AQUI / "fontes" / "inter-latin-500-normal.woff2"),
    ("Inter", 400, "italic", AQUI / "fontes" / "inter-latin-400-italic.woff2"),
    ("Inter Tight", 700, "normal", AQUI / "fontes" / "inter-tight-latin-700-normal.woff2"),
    ("Inter Tight", 800, "normal", AQUI / "fontes" / "inter-tight-latin-800-normal.woff2"),
    ("JetBrains Mono", 400, "normal", AQUI / "fontes" / "jetbrains-mono-latin-400-normal.woff2"),
]

BALANCA = re.compile("\\s?\u2696\ufe0f?")
EMOJI = re.compile("[\u2600-\u27bf\U0001f000-\U0001faff\ufe0f]")      # o modelo não tem fonte para isso: sairia Type3
NOTA_INTERNA = re.compile(r"\s?\*\(Nota interna:.*?\)\*", re.S)
MARCADOR = re.compile(r"^<!--\s*CONTRATO\b.*-->\s*$")          # tudo acima desta linha é para a casa
REVISAO = re.compile(r"[ \t]?`?\[REVISÃO DE ADVOGADO[^\]]*\]`?")
NOTA_MINUTA = re.compile(r"(?m)^>\s*\*\*Nota da minuta.*\n?")
LINHA_ASSINATURA = re.compile(r"_{5,}")
MARCA_ASSIN = "@@ASSINATURAS%d@@"
DOCUMENTO = re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}|\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}")   # CPF e CNPJ não se partem na linha
NUMERO = re.compile(r"^((?:\d+(?:-[A-Z])?(?:\.\d+)*(?:-[a-z]+)?\.)|(?:[a-z]\)))\s+")   # 16/12/2026: aceita "2-A.1." (cláusula inserida sem renumerar)
PARTE = re.compile(r"^<strong>[A-ZÀ-Ý][A-ZÀ-Ý /]+:</strong>")


# --------------------------------------------------------------------------- 1. o .md
def cortar(md, interno):
    """Tira o que não é texto do contrato. Devolve (md, lista do que saiu)."""
    saiu = []
    linhas = md.replace("\r\n", "\n").split("\n")
    ini = next((i + 1 for i, l in enumerate(linhas) if MARCADOR.match(l)), None)
    if ini is None:
        ini = next((i for i, l in enumerate(linhas) if l.startswith("## ")), None)
    if ini is None:
        sys.exit('o .md não tem título de instrumento (uma linha começando com "## ").')
    if ini:
        saiu.append(f"cabeçalho interno ({ini} linhas antes do título)")
    md = "\n".join(linhas[ini:]).lstrip("\n")
    if interno:                       # a balança vira "(ADV)" escrito; os outros sinais saem
        return EMOJI.sub("", BALANCA.sub(" (ADV)", md)), saiu
    blocos, fica = re.split(r"(?m)^---\s*$", md), []
    for b in blocos:
        cheias = [l for l in b.split("\n") if l.strip()]
        if not cheias:
            continue
        primeira = cheias[0].strip()
        if primeira.startswith("#") and re.search(r"intern|advogado", primeira, re.I):
            saiu.append("bloco interno: " + primeira.lstrip("# ").strip()[:70])
            continue
        if len(cheias) == 1 and re.fullmatch(r"\*[^*].*\*", primeira):
            saiu.append("linha de registro do template: " + primeira[1:60] + "…")
            continue
        fica.append(b)
    md = "\n---\n".join(fica)
    md, n = NOTA_INTERNA.subn("", md)
    if n:
        saiu.append(f"{n} nota(s) interna(s) dentro de cláusula")
    md, n = BALANCA.subn("", md)
    md, m = REVISAO.subn("", md)
    if n + m:
        saiu.append(f"{n + m} marca(s) de ponto para o advogado")
    md, n = NOTA_MINUTA.subn("", md)
    if n:
        saiu.append(f"{n} nota(s) da minuta")
    return md, saiu


def separar_assinaturas(md):
    """Linhas com ____ viram um marcador; devolve (md, [[nomes do bloco], ...])."""
    saida, blocos, atual = [], [], None
    for linha in md.split("\n"):
        if LINHA_ASSINATURA.search(linha):
            nomes = [re.sub(r"\s*·\s*$", "", n).strip() for n in LINHA_ASSINATURA.split(linha)[1:]]
            if atual is None:
                atual = []
                blocos.append(atual)
                saida += ["", MARCA_ASSIN % (len(blocos) - 1), ""]
            atual += nomes
        else:
            if linha.strip():
                atual = None
            saida.append(linha)
    return "\n".join(saida), blocos


def texto_esperado(md, blocos):
    """O texto do contrato sem a sintaxe do Markdown: é com ele que o PDF tem de bater."""
    for i, nomes in enumerate(blocos):
        md = md.replace(MARCA_ASSIN % i, " ".join(nomes))
    linhas = []
    for l in md.split("\n"):
        if re.fullmatch(r"\s*\|?[\s:|-]*-{3,}[\s:|-]*\|?\s*", l):      # --- e separador de tabela
            continue
        l = re.sub(r"^\s*#+\s+", "", l)
        l = re.sub(r"^\s*>\s?", "", l)
        l = re.sub(r"^\s*[-+]\s+(\[[ xX]\]\s+)?", "", l)
        if l.lstrip().startswith("|"):                                  # só a barra de tabela sai;
            l = l.replace("|", "")                                      # a que está escrita no texto fica
        linhas.append(l)
    return re.sub(r"[*`\\]", "", "\n".join(linhas))


def normalizar(t):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", t))


# --------------------------------------------------------------------------- 2. o HTML
def marcar_campos(h):
    """Envolve [campo] e {{campo}} em <span class="campo">, só dentro de texto, e conta os de fora.
    Não contam: [campo: x] (formulário de anexo) e [REVISÃO DE ADVOGADO...] (só existe com --interno)."""
    partes, nivel, total, classe = re.split(r"(<[^>]+>)", h), 0, 0, "campo"
    for k, parte in enumerate(partes):
        if parte.startswith("<") or not parte:
            continue
        saida, aberto = [], nivel > 0
        if aberto:
            saida.append(f'<span class="{classe}">')
        i = 0
        while i < len(parte):
            c = parte[i]
            dupla = parte[i:i + 2]
            if c == "[" or dupla == "{{":
                if nivel == 0:
                    resto = parte[i:i + 24]
                    classe = ("marca-adv" if resto.startswith("[REVISÃO DE ADVOGADO")
                              else "campo-form" if resto.startswith("[campo:") else "campo")
                    saida.append(f'<span class="{classe}">')
                    total += classe == "campo"
                nivel += 1
                passo = 2 if dupla == "{{" else 1
                saida.append(parte[i:i + passo]); i += passo
                continue
            if (c == "]" or dupla == "}}") and nivel > 0:
                passo = 2 if dupla == "}}" else 1
                saida.append(parte[i:i + passo]); i += passo
                nivel -= 1
                if nivel == 0:
                    saida.append("</span>")
                continue
            saida.append(c); i += 1
        if nivel > 0:
            saida.append("</span>")
        partes[k] = "".join(saida)
    return "".join(partes), total


def classificar_paragrafos(h):
    def um(m):
        miolo = m.group(1).strip()
        if miolo.startswith("@@ASSINATURAS"):
            return miolo
        n = NUMERO.match(miolo)
        if n:
            classe = "item sub" if n.group(1).endswith(")") else "item"
            return f'<p class="{classe}"><span class="n">{n.group(1)}</span> {miolo[n.end():]}</p>'
        if PARTE.match(miolo):
            return f'<p class="parte">{miolo}</p>'
        return f"<p>{miolo}</p>"

    # cada linha do .md é um parágrafo: o nl2br pôs <br />, aqui vira <p> separado
    h = re.sub(r"<p>(.*?)</p>", lambda m: "".join(f"<p>{x}</p>" for x in re.split(r"<br\s*/?>\s*", m.group(1)) if x.strip()),
               h, flags=re.S)
    h = re.sub(r"<p>(.*?)</p>", um, h, flags=re.S)
    h = re.sub(r'(<p class="parte">(?:(?!</p>).)*</p>)(?!\s*<p class="parte">)',
               lambda m: m.group(1).replace('class="parte"', 'class="parte fim"', 1), h, flags=re.S)
    return h


def montar_corpo(md, blocos):
    md = re.sub(r"(?m)^(\s*\d+)\. ", r"\1\\. ", md)        # "1. " não vira lista: a numeração é a do texto
    h = markdown.Markdown(extensions=["tables", "sane_lists", "nl2br"]).convert(md)
    if "<a " in h:
        print('aviso: o Markdown leu um "[texto](...)" como link. Conferir o trecho no PDF.')
    # título: o "# " do .md, se houver; senão o primeiro "## ". "## Anexo" abre página; outro "## " é seção
    falta_titulo = ["<h1>" not in h]

    def titulo(m):
        texto = m.group(1)
        if falta_titulo[0]:
            falta_titulo[0] = False
            return f"<x-titulo>{texto}</x-titulo>"
        if re.match(r"\s*(?:<strong>)?\s*anexo\b", texto, re.I):
            return f"<x-anexo>{texto}</x-anexo>"
        return f"<x-secao>{texto}</x-secao>"

    h = re.sub(r"<h2>(.*?)</h2>", titulo, h, flags=re.S)
    h = re.sub(r"<h3>(.*?)</h3>", r"<h2>\1</h2>", h, flags=re.S)
    h = re.sub(r"<h4>(.*?)</h4>", r"<h3>\1</h3>", h, flags=re.S)
    h = (h.replace("<x-titulo>", "<h1>").replace("</x-titulo>", "</h1>")
          .replace("<x-anexo>", '<h1 class="anexo">').replace("</x-anexo>", "</h1>")
          .replace("<x-secao>", '<h2 class="secao">').replace("</x-secao>", "</h2>"))
    # a linha curta logo abaixo do título é o subtítulo: entra no título, na mesma ordem de leitura
    h = re.sub(r"<h1>((?:(?!</h1>).)*)</h1>\s*<p>([^<]{1,120})</p>",
               r'<h1>\1<span class="sub">\2</span></h1>', h, count=1, flags=re.S)
    h = re.sub(r"<hr\s*/?>\s*(?=<h1)", "", h)             # o fio antes do anexo vira a quebra de página
    h = classificar_paragrafos(h)
    # caixa de marcar: "- [ ] opção"
    h = re.sub(r"<li>(\s*(?:<p>)?)\[( |x|X)\]\s+",
               lambda m: f'<li class="marcar">{m.group(1)}<span class="caixa{"" if m.group(2) == " " else " x"}"></span>', h)
    h, campos = marcar_campos(h)
    for i, nomes in enumerate(blocos):
        inteiro = r'<span class="inteiro">\g<0></span>'
        bloco = "".join('<div class="assina"><div class="linha"></div><div class="quem">'
                        + DOCUMENTO.sub(inteiro, html_mod.escape(n)) + "</div></div>" for n in nomes)
        h = re.sub(r"<p>((?:(?!</p>).)*)</p>(\s*)" + re.escape(MARCA_ASSIN % i),
                   lambda m: f'<p class="data">{m.group(1)}</p>{m.group(2)}{MARCA_ASSIN % i}', h, count=1, flags=re.S)
        h = h.replace(MARCA_ASSIN % i, f'<div class="assinaturas">{bloco}</div>')
    return h, campos


def css_texto(s):
    """Texto -> conteúdo de content:"..." do CSS (aspas, barra e tudo fora do ASCII escapados)."""
    out = []
    for ch in s:
        if ch in ('"', "\\"):
            out.append("\\" + ch)
        elif ord(ch) > 126:
            out.append("\\%04X " % ord(ch))
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def folha(variante, ident, campos, escala=1.0):
    faces = []
    for familia, peso, estilo, arq in FONTES:
        if not arq.exists():
            sys.exit(f"falta a fonte {arq}")
        dado = base64.b64encode(arq.read_bytes()).decode()
        faces.append(f"@font-face{{font-family:'{familia}';font-weight:{peso};font-style:{estilo};"
                     f"src:url(data:font/woff2;base64,{dado}) format('woff2')}}")
    # O rodapé é uma linha só, e na variante b ela mora dentro da faixa: texto que passa do
    # limite começaria antes da faixa, branco sobre branco. Passou, a marca de minuta encurta;
    # ainda passou, o gerador para e pede uma identificação mais curta.
    sep = "   ·   "
    minuta = f"Minuta, {campos} campo{'s' if campos > 1 else ''} em aberto" if campos else ""
    conta = lambda m: len(sep.join(x for x in (m, ident, "Página 00 de 00") if x))
    if minuta and conta(minuta) > RODAPE_MAX:
        minuta = f"Minuta · {campos} em aberto"
    if conta(minuta) > RODAPE_MAX:
        sys.exit(f"a identificação do rodapé está longa demais ({len(ident)} caracteres): "
                 f"encurtar o --id em {conta(minuta) - RODAPE_MAX} ou mais.")
    frase = [css_texto(x + sep) for x in (minuta, ident) if x]
    frase.append('"P\\00E1 gina " counter(page) " de " counter(pages)')
    css = (AQUI / "contrato.css").read_text(encoding="utf-8")
    for marcador, valor in (("__FONTES__", "\n".join(faces)), ("__ESCALA__", str(escala)),
                            ("__CABECALHO__", ornamentos.uri(ornamentos.cabecalho(variante))),
                            ("__RODAPE_TEXTO__", ornamentos.RODAPE_TEXTO[variante]),
                            ("__RODAPE_FRASE__", " ".join(frase)),
                            ("__RODAPE__", ornamentos.uri(ornamentos.rodape(variante))),
                            ("__MARCA_DAGUA__", ornamentos.uri(ornamentos.marca_dagua()))):
        css = css.replace(marcador, valor)
    return css


# --------------------------------------------------------------------------- 3. a conferência
def texto_do_pdf(doc):
    """Só a área do texto: o topo e o rodapé (identificação e página) ficam de fora."""
    partes = []
    for pagina in doc:
        r = pagina.rect
        area = fitz.Rect(0, ornamentos.ALT_TOPO * MM, r.width, r.height - ornamentos.ALT_RODAPE * MM)
        partes.append(pagina.get_text(clip=area))
    return "".join(partes)


def conferir_texto(doc, esperado, cabecalhos=()):
    """Compara o texto do PDF com o do .md. A única coisa que o PDF pode ter a mais é o cabeçalho
    de uma tabela repetido no alto da página seguinte, quando a tabela se parte entre páginas."""
    a, b = normalizar(esperado), normalizar(texto_do_pdf(doc))
    repetidos, i, j = 0, 0, 0
    if a != b:
        cab = [normalizar(c) for c in cabecalhos if normalizar(c)]
        while i < len(a) and j < len(b):
            # o cabeçalho repetido pode começar com a mesma letra do texto que vem depois dele:
            # por isso se olha o cabeçalho antes de comparar a letra
            h = next((h for h in cab if b.startswith(h, j) and not a.startswith(h, i)), None)
            if h is not None:
                j += len(h)
                repetidos += 1
            elif a[i] == b[j]:
                i += 1
                j += 1
            else:
                break
        if i < len(a) or j < len(b):
            return [f"o texto do PDF não bate com o do .md a partir do caractere {i}: "
                    f".md «{a[max(0, i - 40):i + 40]}» × PDF «{b[max(0, j - 40):j + 40]}»"], ""
    extra = f" (mais {repetidos} cabeçalho(s) de tabela repetido(s) na virada de página)" if repetidos else ""
    return [], f"texto conferido: {len(a)} caracteres, idênticos aos do .md{extra}"


def conferir_rodape(doc):
    """"Página X de Y" tem de estar escrito em toda página. Chrome anterior ao 131 não desenha a
    caixa de margem nem conta as páginas: o PDF sairia sem número, e ninguém veria no .md."""
    n, erros = len(doc), []
    for i, pagina in enumerate(doc, 1):
        r = pagina.rect
        fim = normalizar(pagina.get_text(clip=fitz.Rect(0, r.height - ornamentos.ALT_RODAPE * MM, r.width, r.height)))
        if normalizar(f"Página {i} de {n}").lower() not in fim.lower():
            erros.append(f'página {i}: o rodapé não diz "Página {i} de {n}" (o Chrome precisa ser 131 ou mais novo).')
            break
    return erros


def paginas_de_assinatura(doc, blocos):
    livres = set()
    for i, pagina in enumerate(doc, 1):
        t = normalizar(pagina.get_text())
        if any(nomes and all(normalizar(n) in t for n in nomes) for nomes in blocos):
            livres.add(i)
    return livres


# --------------------------------------------------------------------------- principal
def gerar(entrada, saida, variante=ornamentos.PADRAO, ident="", interno=False, exigir_completo=False, paginas=None,
          escala=1.0):
    md, saiu = cortar(entrada.read_text(encoding="utf-8"), interno)
    md, blocos = separar_assinaturas(md)
    esperado = texto_esperado(md, blocos)
    corpo, campos = montar_corpo(md, blocos)
    titulo = re.sub(r"<[^>]+>", "", re.search(r"<h1>(.*?)</h1>", corpo, re.S).group(1).replace('<span class="sub">', " · "))
    modelo = (AQUI / "modelo-contrato.html").read_text(encoding="utf-8")
    for marcador, valor in (("__VARIANTE__", variante), ("__TITULO__", html_mod.escape(html_mod.unescape(titulo))),
                            ("__CSS__", folha(variante, ident, campos, escala)), ("__CORPO__", corpo)):
        modelo = modelo.replace(marcador, valor)
    html = saida.with_suffix(".html")
    saida.parent.mkdir(parents=True, exist_ok=True)
    print(f"variante {variante} ({ornamentos.VARIANTES[variante]}) · {'versão interna' if interno else 'versão para a outra parte'}")
    for s in saiu:
        print("  cortado:", s)
    # Cada anexo abre página nova. Se isso deixar página rala (o fim de um anexo sozinho numa
    # folha), o contrato é refeito com os anexos em sequência: a régua de página rala vale mais.
    for classe in ("", "anexos-em-sequencia"):
        html.write_text(modelo.replace("__CLASSE__", classe), encoding="utf-8", newline="\n")
        gerar_pdf.imprimir(html, saida)
        doc = fitz.open(saida)
        livres = paginas_de_assinatura(doc, blocos)
        doc.close()
        doc, erros = gerar_pdf.conferir(saida, html, livres)
        if classe or not any("rala" in e or "sobra" in e for e in erros) or 'class="anexo"' not in corpo:
            break
        doc.close()
        print("um anexo por página deixou página rala: refeito com os anexos em sequência")
    cabecalhos = [re.sub(r"<[^>]+>", "", t) for t in re.findall(r"<thead>(.*?)</thead>", corpo, re.S)]
    erros_texto, ok_texto = conferir_texto(doc, esperado, cabecalhos)
    erros += erros_texto + conferir_rodape(doc)
    if ok_texto:
        print(ok_texto)
    if campos:
        print(f"MINUTA: {campos} campo(s) em aberto, marcados no PDF e ditos no rodapé.")
        if exigir_completo:
            erros.append(f"{campos} campo(s) em aberto: a versão para assinar não pode ter campo por preencher.")
    if paginas:
        paginas.mkdir(parents=True, exist_ok=True)
        for k, p in enumerate(doc, 1):
            p.get_pixmap(dpi=110).save(paginas / f"{saida.stem}-p{k:02d}.png")
        print(f"{len(doc)} página(s) em PNG em {paginas}: olhar antes de enviar")
    if erros:
        print("REPROVADO, não enviar:")
        for e in erros:
            print("  -", e)
        return 1
    print("aprovado: texto idêntico ao .md, página X de Y em todas, sem Type3, sem página em branco, sem página rala")
    return 0


def main():
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8")
        except Exception:
            pass
    args = sys.argv[1:]
    opc = {"--variante": ornamentos.PADRAO, "--id": "", "--paginas": None}
    for chave in list(opc):
        if chave in args:
            i = args.index(chave)
            opc[chave] = args[i + 1]
            del args[i:i + 2]
    interno = "--interno" in args
    completo = "--exigir-completo" in args
    escala = LETRA_MAIOR if "--letra-maior" in args else 1.0
    args = [a for a in args if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    if opc["--variante"] not in ornamentos.VARIANTES:
        sys.exit("variante: " + ", ".join(f"{k} ({v})" for k, v in ornamentos.VARIANTES.items()))
    entrada = pathlib.Path(args[0])
    saida = pathlib.Path(args[1]) if len(args) > 1 else entrada.with_suffix(".pdf")
    sys.exit(gerar(entrada, saida, opc["--variante"], opc["--id"], interno, completo,
                   pathlib.Path(opc["--paginas"]) if opc["--paginas"] else None, escala))


if __name__ == "__main__":
    main()
