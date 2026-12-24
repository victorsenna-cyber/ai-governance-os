#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
marca.py — escreve a marca da Continuum nas folhas de estilo dos modelos de PDF.

Regra: todo modelo do catálogo de PDF carrega a marca, em algum lugar de cada modelo.
A marca é a assinatura horizontal do kit final (laço a 30 graus +
Continuum + AI SYSTEMS), em uma cor: branca nas folhas escuras, tinta nas claras.

O desenho NÃO mora aqui. Mora em
    945-branding/01 - identidade visual/logo-continuum/kit-final/svg/
e este script só o embute, como imagem em data URI, entre os marcadores
    /* >>> MARCA CONTINUUM ... <<< MARCA CONTINUUM */
de cada folha. Marca mudou no kit: rodar de novo. Nunca editar o bloco à mão.

Uso:
    python3 -X utf8 marca.py            escreve (ou reescreve) os blocos
    python3 -X utf8 marca.py --conferir só diz se os blocos estão iguais ao kit (código 1 se não)

O kit (os SVGs da assinatura) precisa estar na pasta acima; sem ele, o script para com erro.

Onde a marca aparece, por modelo do CATALOGO-PDF.md:
    1 a 5, 10, 12, 13   topo da capa, sozinha (.capa::before): nenhuma linha no documento
    6                   idem, no fluxo da capa do noturno puro
    11                  topo da folha, à direita (.k-marca no modelo-folha-de-call.html)
    7, 8, 9             cada gerador lê o SVG do kit direto (build-pdf.py, gerar_dashboard.py,
                        gerar_prancha.py)
"""
import pathlib
import re
import sys

AQUI = pathlib.Path(__file__).resolve().parent
GOV = AQUI.parents[1]
KIT = GOV / "945-branding" / "01 - identidade visual" / "logo-continuum" / "kit-final" / "svg"

ABRE = "/* >>> MARCA CONTINUUM"
FECHA = "/* <<< MARCA CONTINUUM */"

# proporção do arquivo da assinatura horizontal (viewBox -20 -20 256.238 92.361):
# altura = largura x 0.3605; a área de respiro embutida é 20/256.238 = 7,8% da largura.


def uri(nome):
    """SVG do kit -> url("data:image/svg+xml,...") pronto para o CSS."""
    s = (KIT / nome).read_text(encoding="utf-8")
    s = re.sub(r"<title>.*?</title>", "", s, flags=re.S)
    s = re.sub(r">\s+<", "><", s.strip())
    s = re.sub(r"\s+", " ", s)
    if any(ord(c) > 126 for c in s):
        raise SystemExit("ERRO: caractere fora do ASCII em " + nome)
    s = (s.replace("%", "%25").replace('"', "'").replace("#", "%23")
          .replace("<", "%3C").replace(">", "%3E"))
    return 'url("data:image/svg+xml,' + s + '")'


def blocos():
    branca = uri("assinatura-horizontal-uma-cor-branco.svg")
    tinta = uri("assinatura-horizontal-uma-cor-preto.svg")
    return {
        "noturno.css": f"""{ABRE}. Gerado por marca.py: não editar à mão.
   A assinatura do kit final entra sozinha no topo de toda capa, sem uma linha no documento.
   --marca-l é a largura; com a palavra, nunca abaixo de 24mm (90 px). Não girar, não recolorir,
   não redesenhar: a marca muda no kit (945-branding/.../kit-final/svg/) e este bloco se regera. */
:root {{ --marca-l: 46mm; --marca-img: {branca}; }}
.capa::before {{
  content: ""; display: block; width: var(--marca-l); height: calc(var(--marca-l) * 0.3605);
  margin: -26mm 0 calc(26mm - var(--marca-l) * 0.3605) calc(var(--marca-l) * -0.078);
  background: var(--marca-img) left top / contain no-repeat;
}}
{FECHA}""",
        "noturno-celular.css": f"""{ABRE}: na página de 90mm a assinatura tem 30mm (ainda acima do mínimo de 24mm).
   Gerado por marca.py: não editar à mão. */
:root {{ --marca-l: 30mm; }}
{FECHA}""",
        "eletrico.css": f"""{ABRE}: na capa elétrica a assinatura sai do fluxo e fica no topo, alinhada à
   margem do miolo (8mm), descontada a área de respiro que já vem no arquivo.
   Gerado por marca.py: não editar à mão. */
.capa::before {{
  position: absolute; margin: 0;
  left: calc(8mm - var(--marca-l) * 0.078); top: calc(11mm - var(--marca-l) * 0.078);
}}
{FECHA}""",
        "eletrico-claro.css": f"""{ABRE}: sobre fundo claro, a mesma assinatura em tinta.
   Gerado por marca.py: não editar à mão. */
:root {{ --marca-img: {tinta}; }}
{FECHA}""",
    }


def aplicar(arq, bloco, escrever):
    bruto = arq.read_bytes()
    nl = "\r\n" if b"\r\n" in bruto else "\n"
    texto = bruto.decode("utf-8")
    bloco = bloco.replace("\n", nl)
    i = texto.find(ABRE)
    if i >= 0:
        j = texto.find(FECHA, i)
        if j < 0:
            raise SystemExit(f"ERRO: {arq.name} tem a abertura do bloco sem o fecho")
        novo = texto[:i] + bloco + texto[j + len(FECHA):]
    else:
        novo = texto.rstrip("\r\n") + nl + nl + bloco + nl
    if novo == texto:
        return "igual"
    if escrever:
        arq.write_bytes(novo.encode("utf-8"))
        return "escrito"
    return "DIFERENTE"


def main():
    escrever = "--conferir" not in sys.argv
    ruim = False
    for nome, bloco in blocos().items():
        r = aplicar(AQUI / nome, bloco, escrever)
        ruim = ruim or r == "DIFERENTE"
        print(f"{r:9} {nome}")
    if ruim:
        print("Bloco da marca diferente do kit: rodar marca.py sem --conferir.")
        sys.exit(1)


if __name__ == "__main__":
    main()
