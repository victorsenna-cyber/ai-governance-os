#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ornamentos.py — desenha o topo, o rodapé e a marca-d'água do contrato da Continuum.

O desenho da MARCA não mora aqui. Mora em
    945-branding/01 - identidade visual/logo-continuum/kit-final/svg/
e este módulo só o lê e o encaixa, inteiro, dentro da faixa do topo e do rodapé:
    assinatura-horizontal-uma-cor-preto.svg / -branco.svg   a assinatura (laço + Continuum + AI SYSTEMS)
    simbolo-simplificado-uma-cor-preto.svg                  o laço pequeno (de 24 a 47 px)
    secundario-uma-cor-preto.svg                            o C de linhas escritas: a marca-d'água
Marca mudou no kit: gera-se o contrato de novo e ela vem. Não girar, não recolorir, não redesenhar.

O que É desenhado aqui é só o ornamento (o "desenho diferenciado" do topo e do fim), com o
vocabulário do próprio kit: a barra de ponta redonda das linhas escritas, o cursor em sinal,
o passo entre linhas na razão do próprio C (12,80 / 7,91 = 1,618, lida do secundario-*.svg) e o
corte a 30 graus do laço.

Variantes. As três ficam no repositório; a b é o padrão, por escolha do operador, e a e c se
pedem com --variante.
    b  Fita a 30 graus   faixa de tinta com a assinatura em branco, cortada a 30 graus. PADRÃO.
    a  Linhas escritas   barras que sangram a borda + cursor em sinal. Leve de tinta.
    c  Fio e cursor      assinatura ao centro, fio na medida do texto. Não sangra a borda.

Uso direto, para olhar as peças soltas:
    python -X utf8 ornamentos.py pasta/      grava cabecalho-<v>.svg e rodape-<v>.svg
"""
import math
import pathlib
import re
import sys

AQUI = pathlib.Path(__file__).resolve().parent
GOV = AQUI.parents[1]
KIT = GOV / "945-branding" / "01 - identidade visual" / "logo-continuum" / "kit-final" / "svg"

TINTA, SINAL = "#0F1013", "#FF6B35"          # paleta do kit (README do kit-final)
LARGURA = 210.0                              # A4, em mm: as faixas vão de borda a borda
ALT_TOPO, ALT_RODAPE = 30.0, 20.0            # altura das faixas = margem de cima e de baixo da página
MARGEM = 26.0                                # margem lateral do texto (igual à do contrato.css)

VARIANTES = {"a": "Linhas escritas", "b": "Fita a 30 graus", "c": "Fio e cursor"}
PADRAO = "b"                                 # escolha do operador; a e c seguem como alternativas


def _kit(nome):
    """SVG do kit -> (viewBox, miolo). O miolo entra inteiro, sem tocar em caminho nenhum."""
    s = (KIT / nome).read_text(encoding="utf-8")
    vb = [float(v) for v in re.search(r'viewBox="([^"]+)"', s).group(1).split()]
    miolo = re.sub(r"<title>.*?</title>", "", s, flags=re.S)
    miolo = re.sub(r"^\s*<svg[^>]*>|</svg>\s*$", "", miolo.strip(), flags=re.S)
    return vb, miolo.strip()


def _marca(nome, x, y, largura):
    """Encaixa uma peça do kit, na proporção dela, com a largura dada em mm."""
    vb, miolo = _kit(nome)
    altura = largura * vb[3] / vb[2]
    return (f'<svg x="{x:.3f}" y="{y:.3f}" width="{largura:.3f}" height="{altura:.3f}" '
            f'viewBox="{vb[0]} {vb[1]} {vb[2]} {vb[3]}">{miolo}</svg>'), altura


def _assinatura(x_visual, y, largura, cor="preto"):
    """A assinatura horizontal. x_visual é onde o desenho começa: o respiro que já vem no
    arquivo (20 de 256,238 unidades) é descontado, para alinhar com a margem do texto."""
    nome = f"assinatura-horizontal-uma-cor-{cor}.svg"
    vb, _ = _kit(nome)
    respiro = largura * (-vb[0]) / vb[2]
    return _marca(nome, x_visual - respiro, y, largura)


def _barra(x, y, comprimento, h, cor=TINTA):
    """Uma linha escrita: barra de ponta redonda, como as do secundario-*.svg."""
    return f'<rect x="{x:.3f}" y="{y:.3f}" width="{comprimento:.3f}" height="{h:.3f}" rx="{h / 2:.3f}" fill="{cor}"/>'


def _svg(altura, miolo):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{LARGURA}mm" height="{altura}mm" '
            f'viewBox="0 0 {LARGURA} {altura}">{miolo}</svg>')


def _linhas_do_c():
    """As medidas das linhas do C, lidas do arquivo do kit (unidades dele, quadro de 100):
    os três comprimentos da metade de cima (da mais longa à mais curta), o cursor, o vão
    entre a linha curta e o cursor, e a razão passo/altura das linhas (1,618 no kit atual)."""
    s = (KIT / "secundario-uma-cor-preto.svg").read_text(encoding="utf-8")
    barras = [tuple(float(v) for v in m) for m in
              re.findall(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"', s)]
    alturas = sorted({b[1] for b in barras})
    meio = sorted(b for b in barras if b[1] == alturas[len(alturas) // 2])     # linha curta + cursor
    if len(alturas) != 7 or len(meio) != 2:
        raise SystemExit("o C do kit mudou de construção: rever ornamentos._linhas_do_c()")
    por_altura = {y: max(b[2] for b in barras if b[1] == y) for y in alturas}
    linhas = (por_altura[alturas[1]], por_altura[alturas[2]], meio[0][2])
    cursor = meio[1][2]
    vao = meio[1][0] - (meio[0][0] + meio[0][2])
    razao = (alturas[1] - alturas[0]) / barras[0][3]
    return linhas, cursor, vao, razao


C_LINHAS, C_CURSOR, C_VAO, C_RAZAO = _linhas_do_c()
VAO_CURTO = 0.42                      # no topo e no fim o vão do C entra encurtado, para o cursor não se soltar


def cabecalho(v):
    if v == "a":
        marca, alt = _assinatura(MARGEM, 0, 44)
        marca, _ = _assinatura(MARGEM, (ALT_TOPO - alt) / 2 + 1.5, 44)
        k, h = 0.62, 2.5
        passo, y0 = h * C_RAZAO, 9.6
        m = [marca]
        for i, c in enumerate(C_LINHAS):                      # sangram a borda direita
            m.append(_barra(LARGURA - c * k, y0 + i * passo, c * k + 6, h))
        fim_curta = LARGURA - C_LINHAS[2] * k
        m.append(_barra(fim_curta - C_VAO * k * VAO_CURTO - C_CURSOR * k, y0 + 2 * passo, C_CURSOR * k, h, SINAL))
        return _svg(ALT_TOPO, "".join(m))
    if v == "b":
        alt_fita = 16.0
        dx = alt_fita * math.tan(math.radians(30))            # o corte a 30 graus do laço
        fim = 118.0
        fita = f'<path d="M-2 -2 L{fim + dx:.3f} -2 L{fim + dx:.3f} 0 L{fim:.3f} {alt_fita} L-2 {alt_fita} Z" fill="{TINTA}"/>'
        vao, verso = 1.5, 5.2                                 # o verso da fita, em sinal, na dobra
        a = fim + vao
        dobra = (f'<path d="M{a + dx:.3f} 0 L{a + dx + verso:.3f} 0 L{a + verso:.3f} {alt_fita} '
                 f'L{a:.3f} {alt_fita} Z" fill="{SINAL}"/>')
        marca, alt = _assinatura(MARGEM, 0, 41, "branco")
        marca, _ = _assinatura(MARGEM, (alt_fita - alt) / 2, 41, "branco")
        return _svg(ALT_TOPO, fita + dobra + marca)
    if v == "c":
        larg = 46.0
        vb, _ = _kit("assinatura-horizontal-uma-cor-preto.svg")
        marca, alt = _marca("assinatura-horizontal-uma-cor-preto.svg", (LARGURA - larg) / 2, 3.2, larg)
        y = 24.6
        fio = f'<rect x="{MARGEM}" y="{y}" width="{LARGURA - 2 * MARGEM}" height="0.25" fill="{TINTA}"/>'
        cursor = _barra(MARGEM, y - 0.5, 14, 1.25, SINAL)
        return _svg(ALT_TOPO, marca + fio + cursor)
    raise SystemExit(f"variante desconhecida: {v} (use a, b ou c)")


def rodape(v):
    if v == "a":
        k, h = 0.62, 2.5
        passo, y0 = h * C_RAZAO, 5.2
        m = []
        for i, c in enumerate(reversed(C_LINHAS)):            # espelho do topo: sangram a borda esquerda
            m.append(_barra(-6, y0 + i * passo, c * k + 6, h))
        m.append(_barra(C_LINHAS[2] * k + C_VAO * k * VAO_CURTO, y0, C_CURSOR * k, h, SINAL))
        return _svg(ALT_RODAPE, "".join(m))
    if v == "b":
        alt_fita = 8.0
        topo = ALT_RODAPE - alt_fita
        dx = alt_fita * math.tan(math.radians(30))
        ini = 24.0                                            # comprida: o texto do rodapé mora dentro dela
        fita = (f'<path d="M{ini + dx:.3f} {topo} L{LARGURA + 2} {topo} L{LARGURA + 2} {ALT_RODAPE + 2} '
                f'L{ini:.3f} {ALT_RODAPE + 2} L{ini:.3f} {ALT_RODAPE} Z" fill="{TINTA}"/>')
        vao, verso = 1.5, 5.2
        b = ini - vao
        dobra = (f'<path d="M{b + dx - verso:.3f} {topo} L{b + dx:.3f} {topo} L{b:.3f} {ALT_RODAPE} '
                 f'L{b - verso:.3f} {ALT_RODAPE} Z" fill="{SINAL}"/>')
        return _svg(ALT_RODAPE, fita + dobra)
    if v == "c":
        y = 4.6
        fio = f'<rect x="{MARGEM}" y="{y}" width="{LARGURA - 2 * MARGEM}" height="0.25" fill="{TINTA}"/>'
        cursor = _barra(LARGURA - MARGEM - 14, y - 0.5, 14, 1.25, SINAL)
        laco, _ = _marca("simbolo-simplificado-uma-cor-preto.svg", MARGEM - 1.2, 7.4, 9.5)
        return _svg(ALT_RODAPE, fio + cursor + laco)
    raise SystemExit(f"variante desconhecida: {v} (use a, b ou c)")


# como o texto do rodapé (identificação + página X de Y) se assenta em cada variante
RODAPE_TEXTO = {
    "a": "color:#0F1013; vertical-align:top; padding-top:9.4mm;",
    "b": "color:#FFFFFF; vertical-align:bottom; padding-bottom:2.25mm;",
    "c": "color:#0F1013; vertical-align:top; padding-top:10.2mm;",
}


def marca_dagua():
    """O C de linhas escritas, como está no kit, em uma cor. O tom sobre tom é da folha de estilo."""
    vb, miolo = _kit("secundario-uma-cor-preto.svg")
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb[0]} {vb[1]} {vb[2]} {vb[3]}">{miolo}</svg>'


def uri(svg):
    """SVG -> url("data:image/svg+xml,...") pronto para o CSS (o mesmo preparo do pdf-noturno/marca.py)."""
    s = re.sub(r">\s+<", "><", svg.strip())
    s = re.sub(r"\s+", " ", s)
    if any(ord(c) > 126 for c in s):
        raise SystemExit("ERRO: caractere fora do ASCII no desenho")
    s = (s.replace("%", "%25").replace('"', "'").replace("#", "%23")
          .replace("<", "%3C").replace(">", "%3E"))
    return 'url("data:image/svg+xml,' + s + '")'


if __name__ == "__main__":
    destino = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI / "exemplo" / "ornamentos"
    destino.mkdir(parents=True, exist_ok=True)
    for v in VARIANTES:
        (destino / f"cabecalho-{v}.svg").write_text(cabecalho(v), encoding="utf-8", newline="\n")
        (destino / f"rodape-{v}.svg").write_text(rodape(v), encoding="utf-8", newline="\n")
    (destino / "marca-dagua.svg").write_text(marca_dagua(), encoding="utf-8", newline="\n")
    print("ok", destino)
