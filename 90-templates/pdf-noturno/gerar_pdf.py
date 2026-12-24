"""
gerar_pdf.py · imprime um documento do pdf-noturno/elétrico e CONFERE o PDF (01/11/2026)

    python3 gerar_pdf.py documento.html                 -> documento.pdf ao lado do HTML
    python3 gerar_pdf.py documento.html saida.pdf
    python3 gerar_pdf.py documento.html --png pasta/    -> também grava a capa em PNG, para olhar
    python3 gerar_pdf.py --conferir arquivo.pdf [--html documento.html]   -> só confere um PDF pronto
    python3 gerar_pdf.py documento.html --paginas pasta/   -> grava todas as páginas em PNG, para olhar
    python3 gerar_pdf.py ... --livres 7,9                  -> páginas fora da régua de página rala

Imprime pelo Chrome sem interface (o WeasyPrint costuma não carregar no Windows) e reprova,
com código de saída 1, o PDF que tiver:
  1. fonte Type3 (fonte variável do Google Fonts: o PDF abre quebrado)
  2. fita da capa que não chega às DUAS bordas da página com texto dentro
     (só a fita visível: o padrão elétrico não tem fita; a .fita fica oculta na folha)
  3. página sem texto nenhum (capa que vazou e empurrou uma página em branco)
  4. página rala (documento que sai com três ou quatro linhas por folha, espaçamento enorme
     e sem a explicação de que quem lê sozinho precisa). Por página interna, a régua mede as
     PALAVRAS (letra espaçada conta como uma palavra; cabeçalho e rodapé que se repetem não
     contam) e a ÁREA coberta por linhas de texto. Reprova a página com menos de 80 palavras
     ou menos de 4% de área (A4; o piso escala pela área da página: celular ~18, slide 16:9
     ~47) e o documento cuja mediana das páginas internas fique abaixo de 150 palavras
     (só com 3 ou mais internas). Fora da régua: a capa (página 1, quando há 2 ou mais),
     a página de imagem (foto ou figura cobrindo 30% ou mais), a página de assinatura e
     as páginas declaradas no HTML com <meta name="pdf-paginas-livres" content="7,9 ·
     motivo"> (ou --livres 7,9). A última página pode ser sobra, mas não vazia: piso de
     20 palavras. Os pisos são calibração inicial: recalibre contra os PDFs da sua operação.
  Toda geração imprime a densidade de cada página; --paginas pasta/ grava TODAS as
  páginas em PNG, para o produtor olhar antes de marcar Pronto.

Por que existe: defeito corrigido só no documento volta
no PDF seguinte, porque o conserto não chegou ao modelo. Conferir a olho depende de
alguém lembrar; este script não depende.
Precisa de PyMuPDF (fitz). Reprovado = não entregar.
"""
import os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname

try:
    import fitz
except ImportError:
    try:
        import pymupdf as fitz   # 12/11/2026: no Ubuntu da VPS o pacote python3-pymupdf só traz o nome novo
    except ImportError:
        sys.exit("falta o PyMuPDF: python3 -m pip install pymupdf (Ubuntu: apt install python3-pymupdf)")

CANDIDATOS_CHROME = [
    os.environ.get("CHROME", ""),
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    shutil.which("google-chrome") or "", shutil.which("chromium") or "", shutil.which("chromium-browser") or "",
    "/usr/local/bin/chrome-headless-shell",   # VPS da casa (12/11/2026): Chrome for Testing, headless shell, em /opt
]


def achar_chrome():
    for c in CANDIDATOS_CHROME:
        if c and Path(c).exists():
            return c
    sys.exit("Chrome não encontrado. Defina a variável CHROME com o caminho do executável.")


def imprimir(html: Path, pdf: Path):
    # imprime num caminho temporário sem acento nem espaço e move depois:
    # o Chrome falha com caminho acentuado vindo do Git Bash (27/10)
    with tempfile.TemporaryDirectory() as tmp:
        saida_tmp = Path(tmp) / "saida.pdf"
        cmd = [achar_chrome(), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
               *(["--no-sandbox"] if sys.platform.startswith("linux") else []),   # VPS: usuário de serviço sem namespace
               "--virtual-time-budget=10000", f"--print-to-pdf={saida_tmp}", html.resolve().as_uri()]
        r = subprocess.run(cmd, capture_output=True, timeout=180)
        if not saida_tmp.exists():
            sys.exit("o Chrome não gerou o PDF:\n" + r.stderr.decode("utf-8", "ignore")[-1500:])
        shutil.move(str(saida_tmp), str(pdf))


def conferir_fontes(doc):
    erros = []
    for i, pagina in enumerate(doc, 1):
        t3 = [f for f in pagina.get_fonts() if f[2] == "Type3"]
        if t3:
            erros.append(f"página {i}: {len(t3)} fonte(s) Type3. Carregar as fontes de fontes/ "
                         "pelo eletrico.css, nunca pelo link do Google Fonts.")
            break
    return erros


def conferir_paginas_vazias(doc):
    return [f"página {i}: sem texto nenhum (página em branco?)"
            for i, pagina in enumerate(doc, 1) if not pagina.get_text().strip()]


# --- 4. página rala ----------------------------------------------------------------------
A4_PT2 = 595.28 * 841.89     # área do A4 em pontos²: os pisos abaixo são de A4 e escalam pela página
PISO_PALAVRAS = 80           # por página interna
PISO_AREA = 0.04             # fração da página coberta pelas linhas de texto
PISO_MEDIANA = 150           # mediana das páginas internas, com 3 ou mais
PISO_ULTIMA = 20             # a última página pode ser sobra, mas não vazia
FRACAO_IMAGEM = 0.30         # foto ou figura que cobre isto da página faz dela página de imagem
LETRA_ESPACADA = re.compile(r"(?<!\S)(?:\S ){2,}\S(?!\S)")     # "C O N T I N U U M" é uma palavra
ASSINATURA = re.compile(r"\b(contratante|contratad[oa]|testemunhas?|assinatura)\b", re.I)


def _linhas(pagina):
    linhas = []
    for bloco in pagina.get_text("dict")["blocks"]:
        if bloco.get("type") != 0:
            continue
        for linha in bloco["lines"]:
            texto = "".join(s["text"] for s in linha["spans"]).strip()
            if texto:
                linhas.append((texto, fitz.Rect(linha["bbox"])))
    return linhas


def _chave(texto):
    return re.sub(r"\d+", "#", re.sub(r"\s+", " ", texto)).strip().lower()


def medir_densidade(doc):
    """Por página: (palavras, fração da área coberta por texto, fração coberta por imagem, texto).
    Cabeçalho e rodapé que se repetem em metade das páginas ou mais (com 3 ou mais) não contam."""
    por_pagina = [_linhas(p) for p in doc]
    n = len(doc)
    vezes = {}
    for linhas in por_pagina:
        for k in {_chave(t) for t, _ in linhas}:
            vezes[k] = vezes.get(k, 0) + 1
    corrido = {k for k, v in vezes.items() if n >= 3 and v >= max(2, n * 0.5)}
    medidas = []
    for pagina, linhas in zip(doc, por_pagina):
        r = pagina.rect
        area_pag = r.width * r.height
        linhas = [(t, b) for t, b in linhas if _chave(t) not in corrido]
        texto = " ".join(LETRA_ESPACADA.sub(lambda m: m.group(0).replace(" ", ""), t) for t, _ in linhas)
        palavras = sum(1 for tok in texto.split() if re.search(r"\w", tok))
        area = sum(b.width * b.height for _, b in linhas) / area_pag
        imagem = 0.0
        for info in pagina.get_image_info():
            b = fitz.Rect(info["bbox"]) & r
            imagem += max(0.0, b.width) * max(0.0, b.height)
        medidas.append((palavras, area, imagem / area_pag, texto))
    return medidas


def ler_paginas_livres(html):
    """<meta name="pdf-paginas-livres" content="7,9 · página de assinatura"> no HTML."""
    if not html or not html.exists():
        return set(), ""
    m = re.search(r'<meta[^>]+name="pdf-paginas-livres"[^>]+content="([^"]*)"', html.read_text(encoding="utf-8", errors="ignore"))
    if not m:
        return set(), ""
    nums = {int(x) for x in re.findall(r"\d+", m.group(1).split("·")[0])}
    return nums, m.group(1)


def conferir_densidade(doc, livres=frozenset()):
    """Devolve (erros, linhas do relatório). Ver o item 4 do cabeçalho."""
    n = len(doc)
    medidas = medir_densidade(doc)
    erros, relatorio, internas = [], [], []
    for i, (palavras, area, imagem, texto) in enumerate(medidas, 1):
        r = doc[i - 1].rect
        esc = (r.width * r.height) / A4_PT2
        piso = PISO_PALAVRAS * esc
        if n >= 2 and i == 1:
            papel = "capa"
        elif i in livres:
            papel = "livre (declarada)"
        elif imagem >= FRACAO_IMAGEM:
            papel = "imagem"
        elif palavras < piso and ASSINATURA.search(texto):
            papel = "assinatura"
        elif n >= 2 and i == n:
            papel = "última"
        else:
            papel = "interna"
        ok = True
        if papel == "interna":
            internas.append(palavras / esc)
            if palavras < piso or area < PISO_AREA:
                ok = False
                erros.append(f"página {i}: rala, {palavras} palavras e {area * 100:.1f}% da página com texto "
                             f"(piso {piso:.0f} palavras e {PISO_AREA * 100:.0f}%). Juntar com a vizinha, "
                             "escrever a explicação que falta ou tirar o page-break que a deixou sozinha.")
        elif papel == "última" and palavras < PISO_ULTIMA * esc:
            ok = False
            erros.append(f"página {i} (última): {palavras} palavras, sobra que não se sustenta sozinha. "
                         "Caber na anterior ou completar.")
        relatorio.append(f"p{i} {palavras} pal · {area * 100:.0f}% · {papel}{'' if ok else ' ✗'}")
    if len(internas) >= 3:
        internas.sort()
        meio = len(internas) // 2
        mediana = internas[meio] if len(internas) % 2 else (internas[meio - 1] + internas[meio]) / 2
        if mediana < PISO_MEDIANA:
            erros.append(f"documento ralo: mediana de {mediana:.0f} palavras por página interna "
                         f"(equivalente A4; piso {PISO_MEDIANA}). É documento de palco, não de leitura: "
                         "quem lê sozinho precisa da explicação na página.")
    return erros, relatorio


def conferir_fita(doc, n_fitas):
    """Na capa, nas faixas de 6 mm das duas bordas, procura as fitas (pixels claros) e,
    no meio de cada uma, o texto (pixels escuros). Fita que não chega à borda, ou que
    chega vazia, reprova."""
    if n_fitas == 0:
        return []
    pagina = doc[0]
    dpi = 100
    pix = pagina.get_pixmap(dpi=dpi)
    w, h, n = pix.width, pix.height, pix.n
    amostra = pix.samples
    mm = dpi / 25.4
    tira = max(4, int(6 * mm))
    y0, y1 = int(h * 0.04), int(h * 0.35)  # zona das fitas: acima do miolo da capa

    def px(x, y):
        k = (y * w + x) * n
        return amostra[k], amostra[k + 1], amostra[k + 2]

    erros = []
    for lado, xs in (("esquerda", range(0, tira)), ("direita", range(w - tira, w))):
        linhas_fita = []
        for y in range(y0, y1):
            claros = sum(1 for x in xs if max(px(x, y)) > 150)
            linhas_fita.append(claros >= 0.3 * len(xs))
        # agrupa linhas consecutivas: cada grupo é uma fita cruzando a borda
        grupos, ini = [], None
        for i, sim in enumerate(linhas_fita + [False]):
            if sim and ini is None:
                ini = i
            elif not sim and ini is not None:
                if i - ini >= int(2 * mm):
                    grupos.append((y0 + ini, y0 + i))
                ini = None
        if len(grupos) < n_fitas:
            erros.append(f"capa: só {len(grupos)} de {n_fitas} fita(s) chegam à borda {lado}. "
                         "A fita não pode ter largura em mm: usar o eletrico.css do modelo sem sobrescrever.")
            continue
        for a, b in grupos:
            meio = range(a + (b - a) * 35 // 100, a + (b - a) * 65 // 100 + 1)
            total = escuros = 0
            for y in meio:
                for x in xs:
                    total += 1
                    escuros += max(px(x, y)) < 100
            if total and escuros / total < 0.01:
                erros.append(f"capa: uma fita chega à borda {lado} sem texto. "
                             "A frase acabou antes da borda: pôr a frase no data-texto da fita.")
    return erros


def contar_fitas_visiveis(html: Path) -> int:
    """Conta as fitas do HTML que as folhas carregadas deixam aparecer.
    O eletrico.css padrão oculta a .fita (o eletrico-claro.css também): div
    esquecida no HTML não aparece e não pode reprovar. Lê as folhas na ordem do <link> (e o
    <style> do próprio HTML, por último): a última regra .fita que decide vale. 'display: none'
    oculta; 'position: absolute' (a fita desenhada, numa folha antiga) mostra. Sem regra, conta
    como antes, pelas divs."""
    src = html.read_text(encoding="utf-8", errors="ignore")
    n = len(re.findall(r'class="fita\b', src))
    if not n:
        return 0
    folhas = []
    for href in re.findall(r'<link[^>]+rel="stylesheet"[^>]+href="([^"]+)"', src):
        if href.startswith("file:"):
            p = Path(url2pathname(unquote(urlparse(href).path)))
        elif "://" in href:
            continue
        else:
            p = (html.parent / unquote(href)).resolve()
        if p.exists():
            folhas.append(p.read_text(encoding="utf-8", errors="ignore"))
    folhas += re.findall(r"<style[^>]*>(.*?)</style>", src, flags=re.S)
    visivel = True
    for css in folhas:
        for regra in re.findall(r"(?:^|[}\s])\.fita\s*\{([^}]*)\}", css):
            if re.search(r"display\s*:\s*none", regra):
                visivel = False
            elif re.search(r"position\s*:\s*absolute", regra):
                visivel = True
    return n if visivel else 0


def aviso_paleta(html: Path) -> str:
    """data-paleta pedida no <html> sem nenhuma folha que a defina cai, em silêncio, na paleta padrão
    (uma paleta retirada do kit seguia pedida por uma peça, que saiu nas cores padrão sem ninguém notar).
    Só avisa; quem produz decide ao olhar a página."""
    src = html.read_text(encoding="utf-8", errors="ignore")
    m = re.search(r'<html\b[^>]*\bdata-paleta="([^"]+)"', src)
    if not m:
        return ""
    folhas = re.findall(r"<style[^>]*>(.*?)</style>", src, flags=re.S)
    for href in re.findall(r'<link[^>]+rel="stylesheet"[^>]+href="([^"]+)"', src):
        if href.startswith("file:"):
            p = Path(url2pathname(unquote(urlparse(href).path)))
        elif "://" in href:
            continue
        else:
            p = (html.parent / unquote(href)).resolve()
        if p.exists():
            folhas.append(p.read_text(encoding="utf-8", errors="ignore"))
    if any(f'[data-paleta="{m.group(1)}"]' in css for css in folhas):
        return ""
    nomes = sorted({n for css in folhas for n in re.findall(r'\[data-paleta="([a-z0-9-]+)"\]', css)})
    return (f'aviso: paleta "{m.group(1)}" não existe nas folhas carregadas; a peça saiu na paleta padrão. '
            f'Existem: {", ".join(nomes) or "nenhuma"}.')


def conferir_estilos(html: Path):
    """Folha de estilo citada e ausente: o Chrome imprime sem ela, em silêncio, e sai letra preta em fundo preto."""
    texto = re.sub(r"<!--.*?-->", "", html.read_text(encoding="utf-8", errors="ignore"), flags=re.S)
    faltam = []
    for tag in re.findall(r"<link\b[^>]*>", texto, flags=re.I):
        href = re.search(r"""href\s*=\s*["']([^"']+)["']""", tag, flags=re.I)
        if not href or not re.search(r"""rel\s*=\s*["']?stylesheet""", tag, flags=re.I):
            continue
        alvo = href[1]
        if re.match(r"(?:https?:)?//|data:", alvo, flags=re.I):
            continue
        if alvo.lower().startswith("file:"):
            caminho = Path(url2pathname(unquote(urlparse(alvo).path)))
        else:
            caminho = html.parent / unquote(alvo.split("?")[0].split("#")[0])
        if not caminho.is_file():
            faltam.append(alvo)
    return [f"folha de estilo não encontrada: {a}. Copie o arquivo para a pasta do HTML e gere de novo" for a in faltam]


def conferir(pdf: Path, html: Path | None, livres=frozenset()):
    doc = fitz.open(pdf)
    n_fitas = contar_fitas_visiveis(html) if html and html.exists() else 0
    livres_html, motivo = ler_paginas_livres(html)
    erros_dens, relatorio = conferir_densidade(doc, set(livres) | livres_html)
    erros = conferir_fontes(doc) + conferir_paginas_vazias(doc) + conferir_fita(doc, n_fitas) + erros_dens
    p = doc[0].rect
    print(f"{pdf.name}: {len(doc)} página(s), {p.width / 72 * 25.4:.0f} x {p.height / 72 * 25.4:.0f} mm, "
          f"{n_fitas} fita(s) na capa")
    print("densidade: " + " | ".join(relatorio))
    if motivo:
        print(f"páginas livres declaradas no HTML: {motivo}")
    if html and html.exists():
        erros += conferir_estilos(html)
    paleta = aviso_paleta(html) if html and html.exists() else ""
    if paleta:
        print(paleta)
    return doc, erros


def main():
    for fluxo in (sys.stdout, sys.stderr):
        try: fluxo.reconfigure(encoding="utf-8")
        except Exception: pass
    args = sys.argv[1:]
    png = paginas = None
    livres = set()
    if "--png" in args:
        i = args.index("--png"); png = Path(args[i + 1]); del args[i:i + 2]
    if "--paginas" in args:
        i = args.index("--paginas"); paginas = Path(args[i + 1]); del args[i:i + 2]
    if "--livres" in args:
        i = args.index("--livres"); livres = {int(x) for x in re.findall(r"\d+", args[i + 1])}; del args[i:i + 2]
    if args and args[0] == "--conferir":
        pdf = Path(args[1])
        html = Path(args[args.index("--html") + 1]) if "--html" in args else None
    elif args:
        html = Path(args[0])
        pdf = Path(args[1]) if len(args) > 1 else html.with_suffix(".pdf")
        imprimir(html, pdf)
    else:
        sys.exit(__doc__)
    doc, erros = conferir(pdf, html, livres)
    if png:
        png.mkdir(parents=True, exist_ok=True)
        destino = png / (pdf.stem + "-capa.png")
        doc[0].get_pixmap(dpi=60).save(destino)
        print("capa em", destino)
    if paginas:
        paginas.mkdir(parents=True, exist_ok=True)
        for k, pagina in enumerate(doc, 1):
            pagina.get_pixmap(dpi=70).save(paginas / f"{pdf.stem}-p{k:02d}.png")
        print(f"{len(doc)} página(s) em PNG em {paginas}: olhar antes de marcar Pronto")
    if erros:
        print("REPROVADO, não entregar:")
        for e in erros:
            print("  -", e)
        sys.exit(1)
    print("aprovado: sem Type3, sem página em branco, fita (se houver) de borda a borda, sem página rala")


if __name__ == "__main__":
    main()
