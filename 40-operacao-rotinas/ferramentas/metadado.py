#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""metadado.py — o gate de metadado: imagem e PDF saem sem dado pessoal escondido (18/11/2026).

Controle WEB-07 (40-operacao-rotinas/seguranca/CONTROLES.json). Usa só o que a casa já tem: Pillow e PyMuPDF.
Quem chama: varrer-publico.py (reprova o que vai a público com metadado pessoal) e quem prepara peça para sair.
O gerar_pdf.py tem a própria limpeza embutida, porque viaja sozinho para os repositórios de cliente.

  python3 metadado.py --conferir <arquivo|pasta>   lista o que cada imagem ou PDF carrega; sai 1 se houver dado pessoal
  python3 metadado.py --limpar <arquivo|pasta>     tira o metadado, no lugar (JPEG sem recomprimir; PNG e WebP regravados; PDF)
  python3 metadado.py --teste                      autoteste: fabrica imagem com GPS e PDF com autor, limpa, confere

O que reprova (dado pessoal): localização (GPS), autor ou dono, número de série do aparelho, nome do computador,
comentário do usuário, miniatura embutida (guarda a foto antes do corte) e, em PDF, autor e imagem interna com
qualquer um desses. O que só se informa: aparelho, programa e data. A limpeza tira os dois grupos.
Não segue arquivo de terceiro: lê bytes, nunca executa nada do arquivo.
"""
import io
import os
import re
import struct
import sys

IMAGENS = (".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".heic", ".heif", ".avif")
PESSOAL = {  # etiqueta EXIF → como se diz
    0x013B: "autor", 0x8298: "direitos autorais", 0x9C9D: "autor", 0x9C9C: "comentário do usuário", 0x9286: "comentário do usuário",
    0xA430: "dono do aparelho", 0xA431: "número de série do aparelho", 0xA435: "número de série da lente", 0x013C: "nome do computador",
    0x010E: "descrição escrita", 0x9C9B: "título escrito", 0x9C9E: "palavras-chave", 0x9C9F: "assunto escrito",
}
INFORMA = {0x010F: "fabricante do aparelho", 0x0110: "aparelho", 0x0131: "programa", 0x0132: "data", 0x9003: "data", 0x927C: "notas do fabricante"}
XMP_PESSOAL = re.compile(rb"<(?:dc:creator|photoshop:AuthorsPosition|photoshop:Credit|xmp:Author|Iptc4xmpCore:CreatorContactInfo|exif:GPSLatitude|xmpRights:Owner|pdf:Author)\b|(?:exif:GPSLatitude|photoshop:Credit|xmpRights:Owner)=", re.I)
PNG_PESSOAL = ("author", "comment", "copyright", "description", "title", "source", "exif", "xmp")


def _exif_achados(exif):
    """exif: objeto Exif do Pillow. Devolve (pessoais, informativos)."""
    pes, inf = set(), set()
    try:
        gps = exif.get_ifd(0x8825)
    except Exception:  # noqa: BLE001
        gps = {}
    if gps and any(k in gps for k in (1, 2, 3, 4, 6, 29)):
        pes.add("localização (GPS)")
    try:
        sub = exif.get_ifd(0x8769)
    except Exception:  # noqa: BLE001
        sub = {}
    for fonte in (dict(exif), sub):
        for k, v in fonte.items():
            if v in (None, "", b"") or (isinstance(v, (str, bytes)) and not str(v).strip("\x00 ")):
                continue
            if k in PESSOAL:
                pes.add(PESSOAL[k])
            elif k in INFORMA:
                inf.add(INFORMA[k])
    try:
        mini = exif.get_ifd(1)   # IFD1: a miniatura
        if mini and (0x0201 in mini or 0x0111 in mini):
            pes.add("miniatura embutida")
    except Exception:  # noqa: BLE001
        pass
    return pes, inf


def ler_imagem(dados):
    """Devolve (pessoais, informativos, erro) do metadado de uma imagem em bytes."""
    try:
        from PIL import Image
    except ImportError:
        return set(), set(), "sem o Pillow"
    try:
        im = Image.open(io.BytesIO(dados))
        pes, inf = _exif_achados(im.getexif())
        info = im.info or {}
    except Exception as e:  # noqa: BLE001
        return set(), set(), f"imagem ilegível ({str(e)[:60]})"
    for k, v in info.items():
        chave = str(k).lower()
        if chave in ("icc_profile", "dpi", "jfif", "jfif_version", "jfif_unit", "jfif_density", "gamma", "transparency", "progressive",
                     "progression", "adobe", "adobe_transform", "loop", "background", "duration", "interlace", "aspect", "srgb", "chromaticity"):
            continue
        if chave == "exif":
            continue
        if any(p in chave for p in PNG_PESSOAL) and str(v).strip():
            if chave in ("xml:com.adobe.xmp", "xmp"):
                if XMP_PESSOAL.search(v if isinstance(v, bytes) else str(v).encode("utf-8", "ignore")):
                    pes.add("autor ou local no XMP")
                else:
                    inf.add("XMP")
            else:
                pes.add(f"texto embutido ({chave})")
        elif chave in ("software", "creation time", "photoshop", "comment"):
            inf.add("programa")
    if XMP_PESSOAL.search(dados[:400_000]):
        pes.add("autor ou local no XMP")
    if b"Photoshop 3.0\x008BIM" in dados[:200_000] and re.search(rb"\x1c\x02[\x50\x74\x6e]", dados[:200_000]):
        pes.add("autor no IPTC")
    return pes, inf, None


def ler_pdf(dados):
    """Devolve (pessoais, informativos, erro) de um PDF em bytes: campos do documento, XMP e imagens internas."""
    try:
        import fitz
    except ImportError:
        try:
            import pymupdf as fitz
        except ImportError:
            return set(), set(), "sem o PyMuPDF"
    try:
        doc = fitz.open(stream=dados, filetype="pdf")
    except Exception as e:  # noqa: BLE001
        return set(), set(), f"PDF ilegível ({str(e)[:60]})"
    pes, inf = set(), set()
    meta = doc.metadata or {}
    if (meta.get("author") or "").strip():
        pes.add("autor do documento")
    for k, nome in (("creator", "programa"), ("producer", "programa"), ("creationDate", "data"), ("keywords", "palavras-chave"), ("subject", "assunto")):
        if (meta.get(k) or "").strip():
            inf.add(nome)
    try:
        xmp = (doc.get_xml_metadata() or "").encode("utf-8", "ignore")
        if xmp and XMP_PESSOAL.search(xmp):
            pes.add("autor ou local no XMP do documento")
    except Exception:  # noqa: BLE001
        pass
    vistos = set()
    for pg in doc:
        for img in pg.get_images(full=True):
            x = img[0]
            if x in vistos or len(vistos) > 400:
                continue
            vistos.add(x)
            try:
                bruto = doc.xref_stream_raw(x) or b""
            except Exception:  # noqa: BLE001
                continue
            if bruto[:2] == b"\xff\xd8" and (b"Exif\x00\x00" in bruto[:65_000] or b"http://ns.adobe.com/xap" in bruto[:65_000]):
                p, _i, _e = ler_imagem(bruto)
                pes |= {f"{a} em imagem interna" for a in p}
    return pes, inf, None


def ler(dados, nome):
    baixo = nome.lower()
    if baixo.endswith(".pdf"):
        return ler_pdf(dados)
    if baixo.endswith(IMAGENS):
        return ler_imagem(dados)
    return set(), set(), None


# ───────────────────────── limpeza ─────────────────────────

def jpeg_sem_metadado(dados):
    """Tira os segmentos de metadado de um JPEG sem recomprimir: sai APP1 (EXIF, XMP), APP13 (IPTC) e comentário.
    Ficam APP0 (JFIF), APP2 (perfil de cor) e APP14 (Adobe), que mudam como a imagem aparece."""
    if dados[:2] != b"\xff\xd8":
        return dados
    saida, i = bytearray(b"\xff\xd8"), 2
    while i + 4 <= len(dados):
        if dados[i] != 0xFF:
            break
        m = dados[i + 1]
        if m == 0xDA or 0xD0 <= m <= 0xD9:      # começo dos dados da imagem: o resto vai inteiro
            break
        tam = struct.unpack(">H", dados[i + 2:i + 4])[0]
        seg = dados[i:i + 2 + tam]
        tira = m == 0xE1 or m == 0xED or m == 0xFE or (0xE3 <= m <= 0xEC) or m == 0xEF
        if not tira:
            saida += seg
        i += 2 + tam
    return bytes(saida) + dados[i:]


def orientacao(dados):
    try:
        from PIL import Image
        return Image.open(io.BytesIO(dados)).getexif().get(0x0112, 1)
    except Exception:  # noqa: BLE001
        return 1


def limpar_imagem(dados, nome):
    """Devolve os bytes limpos. JPEG de pé (sem rotação por etiqueta) sai sem recomprimir."""
    from PIL import Image, ImageOps
    baixo = nome.lower()
    if baixo.endswith((".jpg", ".jpeg")) and orientacao(dados) in (0, 1):
        return jpeg_sem_metadado(dados)
    im = Image.open(io.BytesIO(dados))
    fmt = im.format
    cor = im.info.get("icc_profile")
    im = ImageOps.exif_transpose(im)             # a rotação que estava na etiqueta passa para os pixels
    limpa = Image.frombytes(im.mode, im.size, im.tobytes())   # só os pixels: nada do que vinha pendurado na imagem
    if im.mode == "P" and im.getpalette():
        limpa.putpalette(im.getpalette())
    buf, extra = io.BytesIO(), {}
    if cor:
        extra["icc_profile"] = cor
    if "transparency" in im.info and fmt == "PNG":
        extra["transparency"] = im.info["transparency"]       # transparência de paleta é aparência, não metadado
    if fmt == "JPEG":
        extra.update(quality=95, subsampling=0)
    limpa.save(buf, format=fmt, **extra)
    return buf.getvalue()


def limpar_pdf(dados):
    try:
        import fitz
    except ImportError:
        import pymupdf as fitz
    doc = fitz.open(stream=dados, filetype="pdf")
    antes = (len(doc), [len(p.get_text()) for p in doc], [p.get_pixmap(dpi=36).samples for p in doc])
    titulo = (doc.metadata or {}).get("title") or ""
    doc.set_metadata({})                                   # zera a ficha inteira do documento
    if titulo:
        doc.set_metadata({"title": titulo, "author": "", "subject": "", "keywords": "", "creator": "", "producer": "",
                          "creationDate": "", "modDate": "", "trapped": ""})
    try:
        doc.del_xml_metadata()
    except Exception:  # noqa: BLE001
        pass
    vistos = set()
    for pg in doc:
        for img in pg.get_images(full=True):
            x = img[0]
            if x in vistos:
                continue
            vistos.add(x)
            try:
                bruto = doc.xref_stream_raw(x) or b""
                if bruto[:2] == b"\xff\xd8":
                    novo = jpeg_sem_metadado(bruto)
                    if novo != bruto:
                        doc.update_stream(x, novo, new=False, compress=False)
                        doc.xref_set_key(x, "Filter", "/DCTDecode")   # o update_stream tira o filtro; sem ele a foto vira ruído
            except Exception:  # noqa: BLE001
                continue
    limpo = doc.tobytes(garbage=3, deflate=True)
    novo = fitz.open(stream=limpo, filetype="pdf")
    if (len(novo), [len(p.get_text()) for p in novo], [p.get_pixmap(dpi=36).samples for p in novo]) != antes:
        raise ValueError("a limpeza mudou o documento (páginas, texto ou imagem); nada foi gravado")
    return limpo


def limpar_arquivo(caminho):
    """Limpa no lugar. Devolve True se mudou."""
    dados = open(caminho, "rb").read()
    nome = os.path.basename(caminho).lower()
    novo = limpar_pdf(dados) if nome.endswith(".pdf") else limpar_imagem(dados, nome) if nome.endswith(IMAGENS) else dados
    if novo == dados:
        return False
    tmp = caminho + ".limpando"
    with open(tmp, "wb") as f:
        f.write(novo)
    os.replace(tmp, caminho)
    return True


def _arquivos(alvo):
    if os.path.isfile(alvo):
        yield alvo
        return
    for dp, dn, fs in os.walk(alvo):
        dn[:] = [x for x in dn if x not in (".git", "node_modules", "__pycache__", ".next")]
        for f in fs:
            if f.lower().endswith(IMAGENS + (".pdf",)):
                yield os.path.join(dp, f)


def teste():
    import tempfile
    from PIL import Image
    try:
        import fitz
    except ImportError:
        import pymupdf as fitz
    with tempfile.TemporaryDirectory() as t:
        # 1. JPEG com GPS, autor, série e miniatura
        im = Image.new("RGB", (64, 48), (200, 30, 30))
        ex = Image.Exif()
        ex[0x013B] = "Fulano de Tal"
        ex[0x0110] = "Aparelho X"
        ex[0x0131] = "Programa Y 1.0"
        ex[0x8825] = {1: "S", 2: (27.0, 35.0, 0.0), 3: "W", 4: (48.0, 33.0, 0.0)}
        ex[0x8769] = {0xA431: "SERIE123"}
        j = os.path.join(t, "foto.jpg")
        im.save(j, exif=ex.tobytes(), quality=90)
        bruto = open(j, "rb").read()
        pes, inf, erro = ler(bruto, "foto.jpg")
        assert erro is None and "localização (GPS)" in pes and "autor" in pes and "número de série do aparelho" in pes, (pes, inf, erro)
        assert "aparelho" in inf and "programa" in inf, inf
        assert limpar_arquivo(j)
        limpo = open(j, "rb").read()
        assert ler(limpo, "foto.jpg") == (set(), set(), None), ler(limpo, "foto.jpg")
        assert b"Fulano" not in limpo and b"SERIE123" not in limpo
        assert Image.open(j).tobytes() == Image.open(io.BytesIO(bruto)).tobytes(), "a limpeza mudou a imagem"
        assert not limpar_arquivo(j)                                    # limpo não muda de novo
        # 2. PNG com texto embutido
        p = os.path.join(t, "arte.png")
        from PIL import PngImagePlugin
        info = PngImagePlugin.PngInfo()
        info.add_text("Author", "Fulano de Tal")
        info.add_text("Software", "Programa Y")
        Image.new("RGBA", (10, 10), (0, 0, 0, 0)).save(p, pnginfo=info)
        pes, inf, _ = ler(open(p, "rb").read(), "arte.png")
        assert any("author" in x for x in pes) and "programa" in inf, (pes, inf)
        assert limpar_arquivo(p) and ler(open(p, "rb").read(), "arte.png")[:2] == (set(), set())
        assert Image.open(p).mode == "RGBA"
        # 3. PDF com autor e com a foto de GPS dentro
        doc = fitz.open()
        pg = doc.new_page()
        pg.insert_text((72, 72), "texto")
        pg.insert_image(fitz.Rect(72, 100, 200, 196), stream=bruto)
        doc.set_metadata({"author": "Fulano de Tal", "title": "Documento", "creator": "Programa Y", "producer": "Z"})
        f = os.path.join(t, "doc.pdf")
        doc.save(f)
        doc.close()
        pes, inf, erro = ler(open(f, "rb").read(), "doc.pdf")
        assert erro is None and "autor do documento" in pes and any("GPS" in x and "imagem interna" in x for x in pes), (pes, inf)
        assert limpar_arquivo(f)
        pes, inf, erro = ler(open(f, "rb").read(), "doc.pdf")
        assert pes == set() and erro is None, pes
        d2 = fitz.open(f)
        assert d2.metadata["title"] == "Documento" and not d2.metadata.get("author") and "texto" in d2[0].get_text() and len(d2[0].get_images()) == 1
        assert "DCTDecode" in d2.xref_object(d2[0].get_images()[0][0]), "a foto interna perdeu o filtro"
        d2.close()
        assert b"Fulano" not in open(f, "rb").read()
        # 4. JPEG que não é JPEG e arquivo de outro tipo não quebram
        assert jpeg_sem_metadado(b"nao e jpeg") == b"nao e jpeg" and ler(b"x", "a.txt") == (set(), set(), None)
        assert ler(b"lixo", "a.jpg")[2]
    print("teste: ok")


def main():
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
    a = sys.argv[1:]
    if a[:1] == ["--teste"]:
        return teste()
    if len(a) != 2 or a[0] not in ("--conferir", "--limpar"):
        sys.exit(__doc__)
    ruim = n = mudou = 0
    for arq in _arquivos(a[1]):
        n += 1
        if a[0] == "--limpar":
            try:
                if limpar_arquivo(arq):
                    mudou += 1
                    print("limpo:", arq)
            except Exception as e:  # noqa: BLE001
                ruim += 1
                print(f"✗ não consegui limpar {arq}: {str(e)[:100]}")
            continue
        pes, inf, erro = ler(open(arq, "rb").read(), os.path.basename(arq))
        if erro:
            ruim += 1
            print(f"? {arq}: {erro}")
        elif pes:
            ruim += 1
            print(f"✗ {arq}: {', '.join(sorted(pes))}" + (f" · e ainda: {', '.join(sorted(inf))}" if inf else ""))
        elif inf:
            print(f"· {arq}: {', '.join(sorted(inf))}")
    if a[0] == "--limpar":
        print(f"{n} arquivo(s), {mudou} limpo(s)" + (f", {ruim} com erro" if ruim else ""))
    else:
        print(f"{n} arquivo(s), {ruim} com dado pessoal ou ilegível" if ruim else f"✅ {n} arquivo(s), nenhum dado pessoal no metadado")
    return 1 if ruim else 0


if __name__ == "__main__":
    sys.exit(main() or 0)
