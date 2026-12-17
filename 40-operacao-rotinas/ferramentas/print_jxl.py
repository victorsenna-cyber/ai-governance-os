# -*- coding: utf-8 -*-
"""print_jxl.py — print leve em JPEG XL, para documentar no repositório o que foi lido numa tela.

Tipo: ferramenta (00-core/TAXONOMIA-DE-ARTEFATOS.md). Roteada em 00-core/roteador/ARVORE-OPERACAO.md.
Por quê: print em PNG pesa no git e se acumula; JPEG XL guarda o texto nítido com uma fração do peso.
Biblioteca: `pillow-jxl-plugin` (`python3 -m pip install pillow-jxl-plugin`).

O que faz, nesta ordem: recorta (tira barra lateral, lista de outras conversas, o que não é da pessoa), cobre com tarja o
que é de terceiro e ficou dentro do recorte, reduz para a largura pedida (nunca amplia) e grava em JPEG XL. Se o arquivo
passar do teto, baixa a qualidade de 10 em 10 até caber ou chegar ao piso; se não couber, grava no piso e avisa.

🔴 Print de conversa é dado da conta: mora na pasta dela (`clientes/<Conta>/01 - contexto/<fonte>/imagens/`), nunca em
lugar público. O que é de outra pessoa na tela sai no recorte ou vai para baixo da tarja ANTES de gravar.
O índice (`README.md` ao lado dos prints: data, fonte, o que cada um mostra) é de quem leu a tela; esta ferramenta não o escreve.

Uso (python3 -X utf8 print_jxl.py …):
  <entrada> <saida.jxl> [--largura 1800] [--qualidade 55] [--teto-kb 150] [--recorte x0,y0,x1,y1] [--tarja x0,y0,x1,y1 ...]
        as coordenadas são da imagem de ENTRADA, em pixels (a tarja é aplicada antes do recorte)
  --lote manifesto.json      [{"entrada", "saida", "largura"?, "qualidade"?, "teto_kb"?, "recorte"?, "tarjas"?}]; caminhos
                             relativos ao manifesto
  --conferir <pasta>         lista os .jxl da pasta (dimensão e KB) e aponta os que passam do teto
  --para-png <arq.jxl> <saida.png>   para abrir onde o visualizador não lê JPEG XL
  --visualizador             confere a extensão JPEG XL do Windows e, faltando, instala pela Store (winget); toda
                             gravação já faz isso no fim
  --pasta <dir> [--manter-original] [--simular]
                             (padrão da casa) converte todo .png/.jpg/.jpeg da pasta, recursivo, para .jxl ao
                             lado (largura máx. 1800, nunca amplia, q55, teto 150 KB), troca `nome.png` por `nome.jxl` nos
                             .md/.html da mesma conta (`clientes/<X>/`, `parceiros/<X>/`) ou da própria pasta, e remove o
                             original (o git desfaz). Referência fora desse escopo só é avisada. Nome que já tem .jxl
                             ao lado não é sobrescrito: aparece como conflito.
  --gate [raiz]              V-JXL-1, o que o verificar-propagacao.py chama: print de tela NOVO (entrou a partir de
                             DESDE) fora de .jxl, em pasta de captura, reprova com o comando que corrige.
                             Entra: clientes|parceiros/*/01 - contexto/**, networking/**/capturas/**,
                             950-marketing/conteudo-perfil/publicado/** e qualquer caminho com print, captura ou screenshot
                             (palavra inteira). Fica fora (precisa de png/jpg): 980-web-design, 90-templates, 945-branding,
                             entregaveis, 04 - web design, 05 - design e criativos, criativo/anúncio/meta/pdf, mídia
                             recebida pelo WhatsApp (Evolution|OpenWA/imagens, "WhatsApp Image"), .git, node_modules.
                             O legado (antes de DESDE) só aparece como contagem.
  --teste                    autoteste (casos positivos e negativos), sem tocar o repositório
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
from urllib.parse import quote

# Captura em 2x: renderizar a página com mais pixels e printar a partir dali.
# Medido: 1x 520x900 PNG 37 KB · 2x 1040x1800 JXL q55 35 KB, texto nítido. Por isso a largura padrão
# guarda o 2x (1800 = 900 px de tela em 2x) em vez de reduzir para 900 e jogar fora o ganho.
# Como capturar em 2x: página que a casa renderiza (local ou headless) → Chrome com --force-device-scale-factor=2;
# Chrome logado (Claude in Chrome) → zoom do navegador em 200% e mais de um print por tela.
LARGURA, QUALIDADE, TETO_KB, PISO = 1800, 55, 150, 25


def _pil():
    from PIL import Image, ImageDraw
    import pillow_jxl   # noqa: F401  (registra o formato JXL no Pillow)
    return Image, ImageDraw


STORE_ID, PACOTE = "9MZPRTH5C0TB", "Microsoft.JPEG-XLImageExtension"


def visualizador(instalar=True):
    """Garante que o Windows abre .jxl: sem a extensão, quem recebe o print não consegue abri-lo. Confere a extensão
    da Microsoft; faltando, instala pela Store (winget, silencioso).
    Fora do Windows, ou sem winget, não trava nada: devolve o aviso e o caminho do --para-png."""
    import subprocess
    if os.name != "nt":
        return "fora do Windows: nada a conferir"
    ps = ["powershell", "-NoProfile", "-Command", f"(Get-AppxPackage -Name '{PACOTE}').Version"]
    try:
        ver = subprocess.run(ps, capture_output=True, text=True, timeout=60).stdout.strip()
    except Exception as e:
        return f"não consegui conferir o visualizador ({e}); use --para-png"
    if ver:
        return f"visualizador JPEG XL ok ({ver})"
    if not instalar:
        return "visualizador JPEG XL ausente"
    cmd = ["winget", "install", "--id", STORE_ID, "--source", "msstore", "--silent",
           "--accept-package-agreements", "--accept-source-agreements"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        return "visualizador JPEG XL instalado" if r.returncode == 0 else f"winget falhou ({r.returncode}); use --para-png"
    except Exception as e:
        return f"winget indisponível ({e}); use --para-png"


def _caixa(v, nome):
    if v is None:
        return None
    c = [int(x) for x in (v.split(",") if isinstance(v, str) else v)]
    if len(c) != 4 or c[2] <= c[0] or c[3] <= c[1]:
        raise ValueError(f"{nome} inválido: {v} (x0,y0,x1,y1 com x1 > x0 e y1 > y0)")
    return tuple(c)


def converter(entrada, saida, largura=LARGURA, qualidade=QUALIDADE, teto_kb=TETO_KB, recorte=None, tarjas=()):
    """Grava `saida` (.jxl) a partir de `entrada`. Devolve dict(saida, largura, altura, kb, qualidade, coube)."""
    Image, ImageDraw = _pil()
    if not str(saida).lower().endswith(".jxl"):
        raise ValueError("a saída é .jxl")
    if not os.path.isfile(entrada):
        raise FileNotFoundError(entrada)
    from PIL import ImageOps
    im = ImageOps.exif_transpose(Image.open(entrada)).convert("RGB")   # foto de celular vem com a rotação no EXIF
    d = ImageDraw.Draw(im)
    for t in tarjas or ():
        d.rectangle(_caixa(t, "tarja"), fill=(0, 0, 0))
    rc = _caixa(recorte, "recorte")
    if rc:
        rc = (max(0, rc[0]), max(0, rc[1]), min(im.width, rc[2]), min(im.height, rc[3]))
        im = im.crop(rc)
    if largura and im.width > int(largura):
        im = im.resize((int(largura), max(1, round(im.height * int(largura) / im.width))), Image.LANCZOS)
    os.makedirs(os.path.dirname(os.path.abspath(saida)) or ".", exist_ok=True)
    q = int(qualidade)
    while True:
        buf = io.BytesIO()
        im.save(buf, "JXL", quality=q)
        kb = len(buf.getvalue()) / 1024.0
        if kb <= teto_kb or q - 10 < PISO:
            break
        q -= 10
    with open(saida, "wb") as f:
        f.write(buf.getvalue())
    return dict(saida=saida, largura=im.width, altura=im.height, kb=round(kb, 1), qualidade=q, coube=kb <= teto_kb)


# ---------------------------------------------------------------- padrão da casa: .jxl por padrão
# Regra: print de captura de tela sai em .jxl por padrão. Conversão em massa (--pasta) e
# gate (--gate, V-JXL-1) ficam aqui; a regra mora na linha "print leve em JPEG XL" de ARVORE-OPERACAO.md.
EXT_IMG = (".png", ".jpg", ".jpeg")
DESDE = "2026-11-19"          # o que entrou a partir daqui reprova; o anterior é legado (só contagem)
PARTES_FORA = {"980-web-design", "90-templates", "945-branding", "entregaveis", "04 - web design", "05 - design e criativos",
               "criativos", "criativo", "anuncios", "meta", "pdf", "pdfs", "assets-pdf", "assets-divulgacao",
               ".git", "node_modules"}
PALAVRA_PRINT = re.compile(r"(?<![a-z])(prints?|capturas?|screenshots?)(?![a-z])")


def _norm(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn").lower()


def em_escopo(rel):
    """True se a imagem `rel` (caminho relativo à raiz do repo, com /) é print de tela que o gate cobre."""
    partes = [_norm(x) for x in rel.replace("\\", "/").split("/")]
    if not partes or not partes[-1].endswith(EXT_IMG):
        return False
    if any(x in PARTES_FORA for x in partes[:-1]):
        return False
    if partes[-1].startswith("whatsapp image") or any(a in ("evolution", "openwa") and b == "imagens" for a, b in zip(partes, partes[1:])):
        return False
    caminho = "/".join(partes)
    if re.match(r"(clientes|parceiros)/[^/]+/01 - contexto/", caminho) or caminho.startswith("950-marketing/conteudo-perfil/publicado/"):
        return True
    if re.match(r"networking/(.+/)?capturas/", caminho):
        return True
    return bool(PALAVRA_PRINT.search(caminho))


def _git(raiz, *args):
    r = subprocess.run(["git", "-C", raiz, *args], capture_output=True, timeout=300)
    return r.stdout.decode("utf-8", "replace")


def conferir_gate(raiz):
    """V-JXL-1. Devolve (ok, linhas). Novo = não rastreado, ou adicionado ao git a partir de DESDE; o resto é legado."""
    rastreados = [x for x in _git(raiz, "ls-files", "-z").split("\0") if x]
    soltos = [x for x in _git(raiz, "ls-files", "-z", "--others", "--exclude-standard").split("\0") if x]
    # Fuso fixo de Brasília (a nuvem roda em UTC) e o legado de qualquer ramo vence: arquivo que já existia antes de DESDE
    # em algum ramo (ex.: commit da VPS que readiciona o que o PC já tinha) não é novo.
    # Clone raso (a nuvem clona com profundidade curta): o commit-fronteira aparece "adicionando" o repo inteiro.
    # Aprofunda até antes de DESDE; se não der, o que só a fronteira "adiciona" conta como legado.
    fronteira = set()
    if _git(raiz, "rev-parse", "--is-shallow-repository").strip() == "true":
        _git(raiz, "fetch", "--quiet", "--shallow-since=2026-11-15", "origin")
        arq = os.path.join(raiz, _git(raiz, "rev-parse", "--git-dir").strip(), "shallow")
        try:
            rasos = [x.strip() for x in open(arq, encoding="utf-8") if x.strip()]
        except OSError:
            rasos = []
        for c in rasos:
            fronteira |= {x for x in _git(raiz, "ls-tree", "-r", "--name-only", "-z", c).split("\0") if x}
    # -M: pasta renomeada (clientes/<Conta> -> clientes/<Conta> - prospect) aparece como R, não como A:
    # o print que só mudou de caminho não é print novo.
    novos_git = {x for x in _git(raiz, "log", f"--since={DESDE}T00:00:00-03:00", "-M", "--diff-filter=A", "--name-only", "-z", "--format=").split("\0") if x}
    novos_git -= {x for x in _git(raiz, "log", f"--until={DESDE}T00:00:00-03:00", "-M", "--diff-filter=A", "--name-only", "-z", "--format=").split("\0") if x}
    novos_git -= fronteira
    # 04/12/2026 (T-2026-12-04-003): o `ls-files` lê o índice; o print já convertido por `--pasta` (original removido do
    # disco, remoção ainda não commitada) seguia reprovando até a próxima sincronia. Só conta o que existe no disco.
    cand = [x for x in rastreados + soltos if x.lower().endswith(EXT_IMG) and em_escopo(x)
            and os.path.exists(os.path.join(raiz, x))]
    soltos_s, rast_s = set(soltos), set(rastreados)
    novos = sorted(x for x in cand if x in soltos_s or (x in novos_git and x in rast_s))
    legado = len(cand) - len(novos)
    linhas = []
    if novos:
        por_pasta = {}
        for x in novos:
            por_pasta.setdefault(os.path.dirname(x) or ".", []).append(os.path.basename(x))
        linhas.append(f"🔴 V-JXL-1: {len(novos)} print(s) de tela novo(s) em formato que não é .jxl (padrão da casa desde {DESDE}); corrige em cada pasta:")
        for d, arqs in sorted(por_pasta.items()):
            amostra = ", ".join(arqs[:3]) + (f" (+{len(arqs) - 3})" if len(arqs) > 3 else "")
            linhas.append(f'   - `python3 -X utf8 40-operacao-rotinas/ferramentas/print_jxl.py --pasta "{d}"` ({len(arqs)}: {amostra})')
    else:
        linhas.append(f"✅ V-JXL-1: nenhum print de tela novo (desde {DESDE}) fora de .jxl")
    linhas.append(f"legado fora de .jxl, informativo (não reprova): {legado} print(s) em pastas de captura")
    return not novos, linhas


def _raiz_de_escopo(pasta):
    partes = os.path.abspath(pasta).replace("\\", "/").split("/")
    for i in range(len(partes) - 2, -1, -1):
        if partes[i] in ("clientes", "parceiros"):
            return "/".join(partes[:i + 2])
    return os.path.abspath(pasta)


def _trocar_refs(texto, de, para):
    """Troca `de` por `para` como nome de arquivo inteiro, cru ou com %20, sem tocar homônimo (data.png x a-data.png)."""
    n = 0
    for a, b in {(de, para), (quote(de), quote(para))}:
        pad = re.compile(r"(?<![\w.\-])" + re.escape(a) + r"(?![\w])")
        texto, k = pad.subn(lambda _m, b=b: b, texto)
        n += k
    return texto, n


def converter_pasta(pasta, manter=False, simular=False, largura=LARGURA, qualidade=QUALIDADE, teto_kb=TETO_KB):
    """Converte as imagens da pasta (recursivo) para .jxl ao lado, atualiza referências e remove o original."""
    if not os.path.isdir(pasta):
        raise FileNotFoundError(pasta)
    escopo = _raiz_de_escopo(pasta)
    feitos, conflitos = [], []
    for raiz, dirs, arqs in os.walk(pasta):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules")]
        for a in sorted(arqs):
            if not a.lower().endswith(EXT_IMG):
                continue
            ent = os.path.join(raiz, a)
            sai = os.path.splitext(ent)[0] + ".jxl"
            if os.path.exists(sai):
                conflitos.append(ent)
                continue
            if simular:
                feitos.append(dict(entrada=ent, saida=sai, kb_antes=round(os.path.getsize(ent) / 1024.0, 1), simulado=True))
                continue
            r = converter(ent, sai, largura, qualidade, teto_kb)
            r.update(entrada=ent, kb_antes=round(os.path.getsize(ent) / 1024.0, 1))
            feitos.append(r)
    refs, fora = 0, []
    if feitos and not simular:
        pares = sorted({(os.path.basename(f["entrada"]), os.path.basename(f["saida"])) for f in feitos})
        for raiz, dirs, arqs in os.walk(escopo):
            dirs[:] = [d for d in dirs if d not in (".git", "node_modules")]
            for a in arqs:
                if not a.lower().endswith((".md", ".html", ".htm")):
                    continue
                p = os.path.join(raiz, a)
                try:
                    with open(p, encoding="utf-8", newline="") as fh:
                        t0 = fh.read()
                except (OSError, UnicodeDecodeError):
                    continue
                t = t0
                for de, para in pares:
                    if de in t or quote(de) in t:
                        t, k = _trocar_refs(t, de, para)
                        refs += k
                if t != t0:
                    with open(p, "w", encoding="utf-8", newline="") as fh:
                        fh.write(t)
        # referência fora do escopo: só aviso (não se troca nome em arquivo que não é da conta)
        repo = os.path.abspath(pasta)
        while not os.path.isdir(os.path.join(repo, ".git")) and os.path.dirname(repo) != repo:
            repo = os.path.dirname(repo)
        if os.path.isdir(os.path.join(repo, ".git")) and len(pares) <= 40:
            esc_rel = os.path.relpath(escopo, repo).replace(os.sep, "/")
            for de, _para in pares:
                for l in _git(repo, "grep", "-l", "-F", "-e", de, "--", "*.md", "*.html").splitlines():
                    if not l.startswith(esc_rel + "/") and l not in fora:
                        fora.append(l)
        if not manter:
            for f in feitos:
                os.remove(f["entrada"])
    return dict(feitos=feitos, conflitos=conflitos, refs=refs, fora=fora, escopo=escopo)


def lote(manifesto):
    base = os.path.dirname(os.path.abspath(manifesto))
    with open(manifesto, encoding="utf-8") as f:
        itens = json.load(f)
    out = []
    for it in itens:
        rel = lambda p: p if os.path.isabs(p) else os.path.join(base, p)   # noqa: E731
        out.append(converter(rel(it["entrada"]), rel(it["saida"]), it.get("largura", LARGURA), it.get("qualidade", QUALIDADE),
                             it.get("teto_kb", TETO_KB), it.get("recorte"), it.get("tarjas") or ()))
    return out


def conferir(pasta, teto_kb=TETO_KB):
    Image, _ = _pil()
    out = []
    for raiz, _d, arqs in os.walk(pasta):
        for a in sorted(arqs):
            if a.lower().endswith(".jxl"):
                p = os.path.join(raiz, a)
                with Image.open(p) as im:
                    w, h = im.size
                kb = os.path.getsize(p) / 1024.0
                out.append(dict(arquivo=os.path.relpath(p, pasta).replace(os.sep, "/"), largura=w, altura=h, kb=round(kb, 1), coube=kb <= teto_kb))
    return out


def para_png(entrada, saida):
    Image, _ = _pil()
    Image.open(entrada).convert("RGB").save(saida, "PNG")
    return saida


def _teste():
    Image, _ = _pil()
    falhas, n = [], 0

    def caso(nome, cond, porque=""):
        nonlocal n
        n += 1
        print(("ok    " if cond else "FALHA ") + nome + ("" if cond else f": {porque}"))
        if not cond:
            falhas.append(nome)
    d = tempfile.mkdtemp(prefix="print-jxl-")
    try:
        src = os.path.join(d, "tela.png")
        im = Image.new("RGB", (1600, 900), (40, 60, 200))
        for x in range(0, 1600, 7):                      # textura, para a compressão ter o que fazer
            for y in range(0, 900, 11):
                im.putpixel((x, y), ((x * 3) % 255, (y * 5) % 255, (x + y) % 255))
        im.save(src)
        r = converter(src, os.path.join(d, "a.jxl"), largura=900)
        caso("reduz para a largura pedida, mantendo a proporção", (r["largura"], r["altura"]) == (900, 506), r)
        caso("o arquivo abre como JPEG XL e tem a dimensão dita", Image.open(r["saida"]).size == (900, 506))
        caso("fica mais leve que o PNG de origem", os.path.getsize(r["saida"]) < os.path.getsize(src), (os.path.getsize(r["saida"]), os.path.getsize(src)))
        r2 = converter(src, os.path.join(d, "b.jxl"), largura=5000)
        caso("negativo: nunca amplia", r2["largura"] == 1600, r2)
        r3 = converter(src, os.path.join(d, "c.jxl"), largura=None, recorte="400,0,1600,900", tarjas=["400,0,800,450"], qualidade=90)
        px = Image.open(r3["saida"]).convert("RGB")
        caso("recorta antes de gravar", px.size == (1200, 900), px.size)
        caso("a tarja cobre o que é de terceiro (preto dentro, cor fora)", max(px.getpixel((200, 200))) < 30 and max(px.getpixel((800, 700))) > 100,
             (px.getpixel((200, 200)), px.getpixel((800, 700))))
        r4 = converter(src, os.path.join(d, "d.jxl"), largura=1600, qualidade=95, teto_kb=1)
        caso("negativo: teto impossível grava no piso de qualidade e avisa que não coube", r4["coube"] is False and r4["qualidade"] <= PISO + 9, r4)
        for nome, f in (("saída sem .jxl", lambda: converter(src, os.path.join(d, "x.png"))),
                        ("entrada que não existe", lambda: converter(os.path.join(d, "nao-existe.png"), os.path.join(d, "x.jxl"))),
                        ("recorte invertido", lambda: converter(src, os.path.join(d, "x.jxl"), recorte="900,0,100,50"))):
            try:
                f()
                caso(f"negativo: {nome} recusa", False, "não levantou erro")
            except (ValueError, FileNotFoundError):
                caso(f"negativo: {nome} recusa", True)
        man = os.path.join(d, "m.json")
        json.dump([{"entrada": "tela.png", "saida": "sub/e.jxl", "largura": 600}], open(man, "w", encoding="utf-8"))
        rl = lote(man)
        caso("o lote resolve caminhos pelo manifesto e cria a pasta", os.path.exists(os.path.join(d, "sub", "e.jxl")) and rl[0]["largura"] == 600, rl)
        cf = conferir(d, teto_kb=150)
        caso("a conferência lista os .jxl com dimensão e peso", len(cf) == 5 and all(x["largura"] and x["kb"] > 0 for x in cf), cf)
        caso("a volta para PNG abre", Image.open(para_png(os.path.join(d, "a.jxl"), os.path.join(d, "volta.png"))).size == (900, 506))
        # --- escopo do gate (V-JXL-1) ---
        for rel, esperado in (("clientes/Ana/01 - contexto/WhatsApp/tela/a.png", True),
                              ("parceiros/Rui/01 - contexto/x/b.jpg", True),
                              ("networking/Zé/capturas/c.jpeg", True),
                              ("950-marketing/conteudo-perfil/publicado/post1/d.png", True),
                              ("950-marketing/Spotify/Captura de tela 2026-11-18 224731.png", True),
                              ("60-planos/x/prints/F1/e.png", True),
                              ("x/screenshot-home.PNG", True),
                              ("clientes/Ana/01 - contexto/Evolution/imagens/f.jpg", False),
                              ("clientes/Ana/01 - contexto/OpenWA/imagens/g.jpg", False),
                              ("clientes/Ana/01 - contexto/x/WhatsApp Image 2026-11-18 at 1.jpg", False),
                              ("980-web-design/site/print-hero.png", False),
                              ("90-templates/pdf/print-modelo.png", False),
                              ("945-branding/captura-logo.png", False),
                              ("clientes/Ana/entregaveis/2026-11-19 - site/img/captura.png", False),
                              ("clientes/Ana/05 - design e criativos/print.png", False),
                              ("clientes/Ana/01 - contexto/anuncios/h.png", False),
                              ("clientes/Ana/01 - contexto/x/i.jxl", False),
                              ("clientes/Ana/01 - contexto/x/j.pdf", False),
                              ("00-core/blueprint/k.png", False),
                              ("950-marketing/imagens/foto.jpeg", False),
                              ("node_modules/x/print.png", False)):
            caso(f"escopo {'entra' if esperado else 'fica fora'}: {rel}", em_escopo(rel) is esperado)
        # --- conversão em massa (--pasta) ---
        conta = os.path.join(d, "clientes", "Ana")
        pf = os.path.join(conta, "01 - contexto", "WhatsApp", "tela")
        os.makedirs(pf)
        Image.open(src).save(os.path.join(pf, "Captura de tela 1.png"))
        Image.open(src).convert("RGB").save(os.path.join(pf, "foto.JPG"))
        Image.new("RGB", (400, 300), (9, 9, 9)).save(os.path.join(pf, "pequena.png"))
        Image.open(src).save(os.path.join(pf, "dup.png"))
        Image.new("RGB", (50, 50)).save(os.path.join(pf, "dup.jxl"), "JXL")
        open(os.path.join(pf, "notas.txt"), "w").write("x")
        md = os.path.join(conta, "01 - contexto", "README.md")
        open(md, "w", encoding="utf-8", newline="").write(
            "![a](WhatsApp/tela/Captura de tela 1.png) ![b](WhatsApp/tela/Captura%20de%20tela%201.png) `foto.JPG` pequena.png\r\n"
            "homônimo: sem-pequena.png e dup.png ficam\r\n")
        simul = converter_pasta(pf, simular=True)
        caso("--simular não grava nada", not os.path.exists(os.path.join(pf, "foto.jxl")) and len(simul["feitos"]) == 3, simul["feitos"])
        rp = converter_pasta(pf)
        caso("--pasta converte png e jpg (maiúsculo) e recusa o que já tem .jxl ao lado",
             len(rp["feitos"]) == 3 and len(rp["conflitos"]) == 1 and os.path.exists(os.path.join(pf, "foto.jxl")), (rp["feitos"], rp["conflitos"]))
        caso("--pasta remove o original convertido e preserva o conflito", not os.path.exists(os.path.join(pf, "foto.JPG")) and os.path.exists(os.path.join(pf, "dup.png")))
        pq = Image.open(os.path.join(pf, "pequena.jxl")).size
        caso("negativo: --pasta não amplia imagem pequena", pq == (400, 300), pq)
        gr = Image.open(os.path.join(pf, "Captura de tela 1.jxl")).size
        caso("--pasta limita a 1800 de largura (original 1600 fica 1600)", gr == (1600, 900), gr)
        t = open(md, encoding="utf-8", newline="").read()
        caso("atualiza referência crua e com %20, e preserva o CRLF",
             "Captura de tela 1.jxl" in t and "Captura%20de%20tela%201.jxl" in t and "foto.jxl" in t and "\r\n" in t and "\n" not in t.replace("\r\n", ""), t)
        caso("negativo: não troca homônimo nem o que ficou como .png", "sem-pequena.png" in t and "dup.png" in t and "pequena.jxl" in t, t)
        pf2 = os.path.join(d, "manter")
        os.makedirs(pf2)
        Image.open(src).save(os.path.join(pf2, "m.png"))
        converter_pasta(pf2, manter=True)
        caso("--manter-original mantém o png ao lado do .jxl", os.path.exists(os.path.join(pf2, "m.png")) and os.path.exists(os.path.join(pf2, "m.jxl")))
        try:
            converter_pasta(os.path.join(d, "nao-existe"))
            caso("negativo: pasta que não existe recusa", False, "não levantou erro")
        except FileNotFoundError:
            caso("negativo: pasta que não existe recusa", True)
        # --- o gate, num repositório de teste ---
        repo = os.path.join(d, "repo")
        os.makedirs(os.path.join(repo, "clientes", "Zed", "01 - contexto", "x"))
        os.makedirs(os.path.join(repo, "980-web-design"))
        ra = lambda *a: subprocess.run(["git", "-C", repo, *a], capture_output=True, check=True)   # noqa: E731
        ra("init", "-q")
        velho = os.path.join(repo, "clientes", "Zed", "01 - contexto", "x", "velho.png")
        Image.new("RGB", (10, 10)).save(velho)
        env = dict(os.environ, GIT_AUTHOR_DATE="2026-11-10T12:00:00", GIT_COMMITTER_DATE="2026-11-10T12:00:00")
        ra("add", "-A")
        subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "velho"], env=env, capture_output=True, check=True)
        ok0, l0 = conferir_gate(repo)
        caso("gate passa com só legado e conta o legado", ok0 and "1 print(s)" in l0[-1], l0)
        novo_png = os.path.join(repo, "clientes", "Zed", "01 - contexto", "x", "novo.png")
        Image.new("RGB", (10, 10)).save(novo_png)
        Image.new("RGB", (10, 10)).save(os.path.join(repo, "980-web-design", "print-hero.png"))
        ok1, l1 = conferir_gate(repo)
        caso("gate reprova png novo em pasta de captura, com o comando exato", (not ok1) and any('print_jxl.py --pasta "clientes/Zed/01 - contexto/x"' in x for x in l1), l1)
        caso("negativo: o legado e o png de página web não entram na reprovação", "1 print(s) de tela novo" in l1[0], l1)
        converter_pasta(os.path.dirname(novo_png))
        ok2, l2 = conferir_gate(repo)
        caso("depois da conversão o gate volta a passar", ok2, l2)
    finally:
        import shutil
        shutil.rmtree(d, ignore_errors=True)
    print(f"\n{n - len(falhas)} ok · {len(falhas)} falha(s)" + ("" if not falhas else ": " + "; ".join(falhas)))
    return 1 if falhas else 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="print leve em JPEG XL")
    ap.add_argument("entrada", nargs="?")
    ap.add_argument("saida", nargs="?")
    ap.add_argument("--largura", type=int, default=LARGURA)
    ap.add_argument("--qualidade", type=int, default=QUALIDADE)
    ap.add_argument("--teto-kb", dest="teto_kb", type=int, default=TETO_KB)
    ap.add_argument("--recorte")
    ap.add_argument("--tarja", action="append", default=[])
    ap.add_argument("--lote")
    ap.add_argument("--conferir")
    ap.add_argument("--para-png", dest="para_png", nargs=2)
    ap.add_argument("--pasta", help="converte todo png/jpg da pasta (recursivo) para .jxl, troca as referências e remove o original")
    ap.add_argument("--manter-original", dest="manter", action="store_true")
    ap.add_argument("--simular", action="store_true", help="com --pasta: só lista o que converteria")
    ap.add_argument("--gate", nargs="?", const=".", help="V-JXL-1: print novo fora de .jxl em pasta de captura (raiz do repo)")
    ap.add_argument("--teste", action="store_true")
    ap.add_argument("--visualizador", action="store_true", help="só confere (e instala) o visualizador do Windows")
    a = ap.parse_args()
    if a.teste:
        return _teste()
    if a.visualizador:
        print(visualizador())
        return 0
    if a.gate is not None:
        ok, linhas = conferir_gate(os.path.abspath(a.gate))
        print(chr(10).join(linhas))
        return 0 if ok else 1
    if a.pasta:
        r = converter_pasta(a.pasta, a.manter, a.simular, a.largura, a.qualidade, a.teto_kb)
        for f in r["feitos"]:
            if f.get("simulado"):
                print(f"simula {f['kb_antes']:>7.1f} KB · {f['entrada']}")
            else:
                print(f"{'ok ' if f['coube'] else '🔴 '}{f['kb_antes']:>7.1f} → {f['kb']:>6.1f} KB · {f['largura']}x{f['altura']} · {f['saida']}")
        for c in r["conflitos"]:
            print(f"conflito (já existe .jxl ao lado, não sobrescrito): {c}")
        for o in r["fora"]:
            print(f"aviso: referência ao nome fora do escopo da conta, confira à mão: {o}")
        if r["feitos"] and not r["feitos"][0].get("simulado"):
            antes = sum(f["kb_antes"] for f in r["feitos"]); depois = sum(f["kb"] for f in r["feitos"])
            print(f"# {len(r['feitos'])} convertido(s) · {antes:.0f} → {depois:.0f} KB · {r['refs']} referência(s) atualizada(s) em {r['escopo']}")
            print(visualizador())
        else:
            print(f"# {len(r['feitos'])} a converter · {len(r['conflitos'])} conflito(s)")
        return 0 if not r["conflitos"] and all(f.get("coube", True) for f in r["feitos"]) else 1
    if a.para_png:
        print(para_png(*a.para_png))
        return 0
    if a.conferir:
        res = conferir(a.conferir, a.teto_kb)
        for r in res:
            print(f"{'ok ' if r['coube'] else '🔴 '}{r['kb']:>7.1f} KB · {r['largura']}x{r['altura']} · {r['arquivo']}")
        print(f"# {len(res)} print(s) · {sum(r['kb'] for r in res):.0f} KB no total · teto {a.teto_kb} KB por print")
        return 0 if all(r["coube"] for r in res) else 1
    if a.lote:
        res = lote(a.lote)
    elif a.entrada and a.saida:
        res = [converter(a.entrada, a.saida, a.largura, a.qualidade, a.teto_kb, a.recorte, a.tarja)]
    else:
        ap.print_help()
        return 2
    for r in res:
        print(f"{'ok ' if r['coube'] else '🔴 '}{r['kb']:>7.1f} KB · {r['largura']}x{r['altura']} · q{r['qualidade']} · {r['saida']}")
    print(visualizador())   # quem grava .jxl deixa a máquina pronta para abri-lo
    return 0 if all(r["coube"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
