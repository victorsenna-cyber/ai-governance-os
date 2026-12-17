"""
tela_sistema.py · MOTOR da ILUSTRAÇÃO DE TELA do MODELO 13 do CATALOGO-PDF (29/11/2026). Quem chama é o gerar_bpmn.py.

A regra: o PDF leva uma ilustração com tela de sistema, as atividades feitas no automático, sem precisar do dono.
O antes, com o dono no meio do processo, tomando tempo do time e dele mesmo; o depois, com a ferramenta rodando direto.

Uma tela é uma janela de aplicativo desenhada em SVG inline (barra com os três pontos, abas, endereço, painéis em grade,
barra de estado), nas cores da paleta do desenho (bpmn_raias.P): no preto, preto e branco. O CONTEÚDO vem do JSON; o
motor só desenha. Painéis (campo "tipo"): lista · log · quadro · conversa · notificacoes · fila · vazio · cartoes.
Formato de cada um no README.md desta pasta.

A mesma régua do Diagrama.conferir: todo texto medido com a própria fonte e nenhuma linha passa do espaço dela, todo
caractere existe na fonte, a tela cabe na altura da página, nada de texto de enchimento. Erro = não gera; a mensagem
diz a tela e o painel. Defeito de desenho de tela se corrige AQUI.
"""
import html
import re

from bpmn_raias import P, Medidor, selo as selo_ponto

E = html.escape
ENCHIMENTO = re.compile(r"\b(lorem|ipsum|dolor sit|placeholder|todo:|xxx)\b", re.I)

LARGURA = {"meia": 540, "inteira": 1100}   # meia: duas lado a lado na página deitada; inteira: a largura da página
ALTURA_MAX = {"meia": 580, "inteira": 560}  # unidades do viewBox; passou, não cabe na página com cabeça e legenda


class Tela:
    PAD, GAP = 12, 10

    def __init__(self, tid, cfg, fontes, largura=None, estados=None, leitor=False):
        self.id, self.c = tid, cfg
        # 02/12/2026 (modo leitor): o disco cheio com número é só do ponto; a chamada (fala) vira anel, e a fala sem
        # número pousado na janela sai sem número (número sem referente é o que o leitor não decodifica)
        self.leitor = leitor
        self.estados = estados or {}   # n do ponto -> estado, para o selo de ponto dentro da linha
        self.tam = largura or cfg.get("largura", "meia")
        if self.tam not in LARGURA:
            raise SystemExit(f"tela {tid}: largura {self.tam!r} (meia · inteira)")
        self.W = LARGURA[self.tam]
        self.med = {("Inter", 400): Medidor(fontes / "inter-400.woff2"), ("Inter", 600): Medidor(fontes / "inter-600.woff2"),
                    ("Inter", 700): Medidor(fontes / "inter-700.woff2"), ("Montserrat", 700): Medidor(fontes / "montserrat-700.woff2"),
                    ("Anton", 400): Medidor(fontes / "anton-400.woff2")}
        self.erros, self.onde = [], tid
        self._svg = self._montar()

    # ---------- texto ----------
    def _erro(self, msg):
        self.erros.append(f"tela {self.id} · {self.onde}: {msg}")

    def larg(self, s, px, peso=400, fonte="Inter", esp=0.0):
        return self.med[(fonte, peso)].larg(s, px) + esp * len(s)

    def t(self, s, x, y, px=10, peso=400, cor=None, ancora="start", caber=None, fonte="Inter", esp=0.0):
        """Um <text> medido. caber = largura disponível: passou, é erro."""
        s = str(s)
        m = self.med[(fonte, peso)]
        falta = m.faltam(s)
        if falta:
            self._erro(f"caractere fora da fonte {falta} em {s!r}")
        if ENCHIMENTO.search(s):
            self._erro(f"texto de enchimento em {s!r}: a tela leva o conteúdo real da conta")
        w = self.larg(s, px, peso, fonte, esp)
        if caber is not None and w > caber + 0.5:
            self._erro(f"não cabe ({w:.0f} de {caber:.0f}): {s!r}")
        ls = f"letter-spacing:{esp}px;" if esp else ""
        return (f'<text x="{x:.1f}" y="{y:.1f}" style="font-family:{fonte};font-size:{px}px;font-weight:{peso};{ls}" '
                f'fill="{cor or P["tx"]}" text-anchor="{ancora}">{E(s)}</text>')

    def quebra(self, s, w, px=10, peso=400, fonte="Inter"):
        """Quebra gulosa pela largura medida; \\n força a quebra. Palavra maior que a largura é erro."""
        linhas = []
        for bloco in str(s).split("\n"):
            atual = ""
            for pal in bloco.split(" "):
                if self.larg(pal, px, peso, fonte) > w:
                    self._erro(f"a palavra {pal!r} não cabe na largura ({w:.0f})")
                tent = (atual + " " + pal).strip()
                if not atual or self.larg(tent, px, peso, fonte) <= w:
                    atual = tent
                else:
                    linhas.append(atual)
                    atual = pal
            linhas.append(atual)
        return linhas

    def bloco_txt(self, s, x, y, w, px=10, peso=400, cor=None, lh=None, ancora="start"):
        """Texto quebrado a partir da linha de base y. Devolve (svg, altura ocupada)."""
        lh = lh or px * 1.32
        ls = self.quebra(s, w, px, peso)
        o = [self.t(l, x, y + k * lh, px, peso, cor, ancora, caber=w) for k, l in enumerate(ls)]
        return "".join(o), len(ls) * lh

    # ---------- peças ----------
    def chip(self, selo, xd, cy):
        """Selo de estado, alinhado pela direita em xd. selo: "Texto" (contorno) ou ["Texto", forma];
        forma: cheio · contorno · tracejado · fraco. Devolve (svg, largura)."""
        if not selo:
            return "", 0
        texto, forma = (selo, "contorno") if isinstance(selo, str) else (selo[0], selo[1])
        if forma not in ("cheio", "contorno", "tracejado", "fraco"):
            self._erro(f"selo {texto!r}: forma {forma!r} (cheio · contorno · tracejado · fraco)")
        tx = texto.upper()
        w = self.larg(tx, 6.8, 700, "Montserrat", 0.7) + 12
        x = xd - w
        if forma == "cheio":
            r, ct = f'fill="{P["tx"]}" stroke="{P["tx"]}"', P["fundo"]
        elif forma == "contorno":
            r, ct = f'fill="none" stroke="{P["tx"]}"', P["tx"]
        elif forma == "tracejado":
            r, ct = f'fill="none" stroke="{P["txs"]}" stroke-dasharray="2.6 2"', P["txs"]
        else:
            r, ct = f'fill="none" stroke="{P["linha"]}"', P["cab"]
        o = f'<rect x="{x:.1f}" y="{cy - 7:.1f}" width="{w:.1f}" height="14" rx="7" {r} stroke-width="1"/>'
        o += self.t(tx, x + w / 2, cy + 2.5, 6.8, 700, ct, "middle", fonte="Montserrat", esp=0.7)
        return o, w

    def icone(self, nome, cx, cy, cor=None, s=1.0):
        """Ícones de traço, sem glifo de fonte: pessoa · agente · relogio · check · alerta · doc · chat · raio · espera."""
        c, f = cor or P["tx"], P["fundo"]
        g = f'<g transform="translate({cx:.1f},{cy:.1f}) scale({s})" fill="none" stroke="{c}" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round">'
        d = {
            "pessoa": f'<circle cx="0" cy="-2.6" r="2.9"/><path d="M-5.2,5.6 C-5.2,1.6 -2.6,0.6 0,0.6 C2.6,0.6 5.2,1.6 5.2,5.6"/>',
            "agente": f'<rect x="-5.2" y="-3.2" width="10.4" height="8.2" rx="2"/><path d="M0,-3.2 L0,-5.6"/><circle cx="0" cy="-6.4" r="0.9" fill="{c}"/>'
                      f'<circle cx="-2.1" cy="0.8" r="0.9" fill="{c}" stroke="none"/><circle cx="2.1" cy="0.8" r="0.9" fill="{c}" stroke="none"/>',
            "relogio": '<circle cx="0" cy="0" r="5.6"/><path d="M0,-3.2 L0,0 L2.4,1.6"/>',
            "check": f'<circle cx="0" cy="0" r="5.8" fill="{c}"/><path d="M-2.6,0.2 L-0.7,2.2 L2.8,-2" stroke="{f}" stroke-width="1.5"/>',
            "alerta": '<path d="M0,-5.6 L5.8,4.6 L-5.8,4.6 Z"/><path d="M0,-1.8 L0,1"/><circle cx="0" cy="2.9" r="0.4"/>',
            "doc": '<path d="M-4,-5.6 L1.6,-5.6 L4.2,-3 L4.2,5.6 L-4,5.6 Z"/><path d="M-1.8,-1.2 L2,-1.2 M-1.8,1.4 L2,1.4 M-1.8,3.8 L0.6,3.8"/>',
            "chat": '<path d="M-5.4,-4.4 L5.4,-4.4 L5.4,2.6 L-0.8,2.6 L-3.6,5.2 L-3.6,2.6 L-5.4,2.6 Z"/>',
            "raio": f'<path d="M1.2,-6 L-3.6,0.8 L-0.2,0.8 L-1.2,6 L3.6,-0.8 L0.2,-0.8 Z" fill="{c}"/>',
            "espera": '<circle cx="0" cy="0" r="5.6" stroke-dasharray="2.2 1.8"/><path d="M-2.2,0 L-2.2,0.01 M0,0 L0,0.01 M2.2,0 L2.2,0.01" stroke-width="1.8"/>',
        }
        if nome not in d:
            self._erro(f"ícone {nome!r} ({' · '.join(d)})")
            return ""
        return g + d[nome] + "</g>"

    def ponto(self, n, x, cy):
        """O selo numerado do ponto do mapa (mesma forma do diagrama), centrado em (x, cy). Devolve (svg, largura)."""
        if n in (None, ""):
            return "", 0
        if n not in self.estados:
            self._erro(f"ponto {n} não existe na lista de pontos do mapa")
            return "", 0
        return f'<g transform="translate({x:.1f},{cy:.1f}) scale(0.86)">{selo_ponto(n, 0, 0, self.estados[n])}</g>', 18

    def botoes(self, nomes, x, y):
        """Botões lado a lado a partir de x, topo em y: o primeiro cheio, os outros em contorno. Devolve (svg, largura)."""
        o, xx = [], x
        for k, b in enumerate(nomes):
            w = self.larg(b, 8.4, 600) + 16
            cheio = k == 0
            o.append(f'<rect x="{xx:.1f}" y="{y:.1f}" width="{w:.1f}" height="16" rx="4" fill="{P["tx"] if cheio else "none"}" stroke="{P["tx"] if cheio else P["linha"]}" stroke-width="0.9"/>')
            o.append(self.t(b, xx + w / 2, y + 11.2, 8.4, 600, P["fundo"] if cheio else P["tx"], "middle"))
            xx += w + 6
        return "".join(o), xx - x - 6

    def cabeca(self, pn, w):
        """Cabeça do painel: título em caixa alta, contador à direita, linha. Devolve (svg, y do conteúdo)."""
        o, x = [], self.PAD
        tit = pn.get("titulo", "").upper()
        cont = str(pn["contador"]) if pn.get("contador") not in (None, "") else ""
        if not tit and not cont:
            # 29/11/2026: painel sem título não desenha a faixa vazia da cabeça; o conteúdo sobe
            return "", 22
        wc = self.larg(cont, 9, 700) + 12 if cont else 0
        if tit:
            o.append(self.t(tit, x, 17, 7.2, 700, P["cab"], fonte="Montserrat", esp=1.3, caber=w - 2 * x - wc - 6))
        if cont:
            o.append(f'<rect x="{w - x - wc:.1f}" y="8" width="{wc:.1f}" height="13" rx="6.5" fill="{P["raia_b"]}" stroke="{P["linha"]}" stroke-width="0.8"/>')
            o.append(self.t(cont, w - x - wc / 2, 17.6, 9, 700, P["tx"], "middle"))
        o.append(f'<line x1="{x}" y1="26" x2="{w - x}" y2="26" stroke="{P["borda"]}" stroke-width="0.8"/>')
        return "".join(o), 40

    # ---------- painéis: cada um devolve (altura, svg relativo ao canto do painel) ----------
    def p_lista(self, pn, w):
        o, y0 = self.cabeca(pn, w)
        o, x, itens = [o], self.PAD, pn.get("itens", [])
        # 29/11/2026: "cartoes": true desenha cada item num cartão (fila de aprovação); item com "botoes" e "ponto"
        cart = bool(pn.get("cartoes"))
        ci = 8 if cart else 0          # recuo interno do cartão
        tem_ic = any(i.get("icone") for i in itens)
        xi = x + ci + (20 if tem_ic else 0)
        y = y0 + (ci if cart else 0)
        for k, it in enumerate(itens):
            ytop = y - 10 - ci
            ch_svg, ch_w = self.chip(it.get("selo"), w - x - ci, y - 3.5)
            pt_svg, pt_w = self.ponto(it.get("ponto"), w - x - ci - 9, y - 3.5)
            hora = it.get("hora", "")
            hw = self.larg(hora, 8.6, 400) if hora else 0
            direita = max(ch_w, hw, pt_w) + (8 if (ch_w or hw or pt_w) else 0)
            util = w - x - ci - xi - direita
            s1, h1 = self.bloco_txt(it["texto"], xi, y, util, 10, 600, lh=13)
            s2, h2 = self.bloco_txt(it["sub"], xi, y + h1, util, 8.8, 400, P["txs"], lh=11.5) if it.get("sub") else ("", 0)
            hb = 0
            if it.get("botoes"):
                sb, bw = self.botoes(it["botoes"], xi, y + h1 + h2 - 4)
                if xi + bw > w - x - ci:
                    self._erro(f"os botões de {it['texto']!r} não cabem")
                hb = 20
                s2 += sb
            o += [s1, s2, ch_svg, pt_svg]
            if hora:
                o.append(self.t(hora, w - x - ci, y + (12 if ch_w else 0), 8.6, 400, P["txs"], "end"))
            if it.get("icone"):
                o.append(self.icone(it["icone"], x + ci + 7, y - 3.5))
            hh = max(h1 + h2 + hb, 13 + (12 if hora and ch_w else 0))
            if cart:
                o.insert(1, f'<rect x="{x:.1f}" y="{ytop:.1f}" width="{w - 2 * x:.1f}" height="{hh + 2 * ci + 2:.1f}" rx="6" fill="{P["raia_b"]}" stroke="{P["linha"]}" stroke-width="0.8"/>')
                y += hh + 2 * ci + 8
            else:
                y += hh + 5
                if k < len(itens) - 1:
                    o.append(f'<line x1="{xi}" y1="{y - 6:.1f}" x2="{w - x}" y2="{y - 6:.1f}" stroke="{P["borda"]}" stroke-width="0.6"/>')
                    y += 9
        return y - (ci + 10 if cart else 4), "".join(o)

    def p_conversas(self, pn, w):
        """A lista de conversas do chat: campo de busca e grupos (Fixadas, Recentes)."""
        o, x, y = [], self.PAD, 12
        if pn.get("busca") is not None:
            o.append(f'<rect x="{x}" y="{y}" width="{w - 2 * x}" height="20" rx="10" fill="{P["raia_b"]}" stroke="{P["linha"]}" stroke-width="0.8"/>')
            o.append(f'<circle cx="{x + 12}" cy="{y + 9.4}" r="3.6" fill="none" stroke="{P["txs"]}" stroke-width="1.1"/>'
                     f'<path d="M{x + 14.6},{y + 12} L{x + 17},{y + 14.4}" stroke="{P["txs"]}" stroke-width="1.2"/>')
            o.append(self.t(pn["busca"], x + 23, y + 13.6, 9, 400, P["tx"], caber=w - 2 * x - 30))
            cur = x + 23 + self.larg(pn["busca"], 9) + 1.5
            o.append(f'<line x1="{cur:.1f}" y1="{y + 5}" x2="{cur:.1f}" y2="{y + 15}" stroke="{P["tx"]}" stroke-width="1"/>')
            y += 32
        for g in pn.get("grupos", []):
            o.append(self.t(g["titulo"].upper(), x, y + 4, 6.6, 700, P["cab"], fonte="Montserrat", esp=1.2, caber=w - 2 * x))
            y += 14
            for it in g.get("itens", []):
                o.append(self.icone(g.get("icone", "chat"), x + 6, y + 0.5, P["txs"], 0.78))
                o.append(self.t(it, x + 16, y + 3.6, 9, 400, P["tx"], caber=w - 2 * x - 16))
                y += 15.5
            y += 6
        return y - 4, "".join(o)

    def p_tabela(self, pn, w):
        """Quadro de colunas com cabeça (O quê · Na mão de quem): texto quebrado por coluna."""
        o, y0 = self.cabeca(pn, w) if pn.get("titulo") else ("", 14)
        o, x = [o], self.PAD
        cols = pn.get("colunas", [])
        if not cols:
            self._erro("tabela sem colunas")
            return y0, o[0]
        fr = pn.get("larguras") or [1 / len(cols)] * len(cols)
        util = w - 2 * x - 8 * (len(cols) - 1)
        ws = [util * f for f in fr]
        xs = [x + sum(ws[:k]) + 8 * k for k in range(len(cols))]
        y = y0 - 10
        for k, c in enumerate(cols):
            o.append(self.t(c.upper(), xs[k], y + 4, 6.6, 700, P["cab"], fonte="Montserrat", esp=1.1, caber=ws[k]))
        y += 10
        o.append(f'<line x1="{x}" y1="{y:.1f}" x2="{w - x}" y2="{y:.1f}" stroke="{P["linha"]}" stroke-width="0.8"/>')
        y += 13
        for linha in pn.get("linhas", []):
            hh = 0
            for k, cel in enumerate(linha):
                peso, cor = (600, P["tx"]) if k == 0 else (400, P["txs"])
                s, h = self.bloco_txt(cel, xs[k], y, ws[k], 9, peso, cor, lh=11.4)
                o.append(s)
                hh = max(hh, h)
            y += hh + 3
            o.append(f'<line x1="{x}" y1="{y - 8:.1f}" x2="{w - x}" y2="{y - 8:.1f}" stroke="{P["borda"]}" stroke-width="0.6"/>')
            y += 6
        return y - 12, "".join(o)

    def p_contador(self, pn, w):
        """Contador grande: o número, o que ele conta e uma faixa de texto embaixo."""
        o, x = [], self.PAD
        val = str(pn.get("valor", ""))
        rot = pn.get("rotulo", "")
        o.append(self.t(rot.upper(), x, 20, 7.2, 700, P["cab"], fonte="Montserrat", esp=1.3, caber=w - 2 * x))
        o.append(self.t(val, x, 54, 32, 400, P["tx"], fonte="Anton", caber=w - 2 * x))
        y = 54
        if pn.get("texto"):
            vw = self.larg(val, 32, 400, "Anton")
            s, h = self.bloco_txt(pn["texto"], x + vw + 14, 48, w - 2 * x - vw - 14, 9.4, 400, P["txs"], lh=12)
            o.append(s)
            y = max(y, 48 + h - 6)
        return y + 10, "".join(o)

    def p_log(self, pn, w):
        o, y0 = self.cabeca(pn, w)
        o, x, linhas = [o], self.PAD, pn.get("linhas", [])
        xh, xl = x, x + 44
        xt = xl + 12
        y, pontos = y0, []
        for k, ln in enumerate(linhas):
            # linha: [hora, texto, selo] ou {hora, titulo, texto, selo, ponto} (29/11/2026: o quê + resultado + ponto)
            if isinstance(ln, dict):
                hora, titulo, texto, selo, pt = ln["hora"], ln.get("titulo"), ln.get("texto", ""), ln.get("selo"), ln.get("ponto")
            else:
                hora, titulo, texto, selo, pt = ln[0], None, ln[1], (ln[2] if len(ln) > 2 else None), None
            ch_svg, ch_w = self.chip(selo, w - x, y - 3.5)
            pt_svg, pt_w = self.ponto(pt, w - x - 9, y - 3.5)
            dir_w = max(ch_w, pt_w)
            util = w - x - xt - (dir_w + 8 if dir_w else 0)
            o.append(self.t(hora, xh, y, 9.2, 600, P["tx"], caber=40))
            h0 = 0
            if titulo:
                s0, h0 = self.bloco_txt(titulo, xt, y, util, 9.6, 600, P["tx"], lh=12.2)
                o.append(s0)
            s1, h1 = self.bloco_txt(texto, xt, y + h0, util, 9 if titulo else 9.6, 400, P["txs"] if titulo else P["tx"],
                                    lh=11.4 if titulo else 12.4) if texto else ("", 0)
            o += [s1, ch_svg, pt_svg]
            pontos.append(y - 3.4)
            y += max(h0 + h1, 12.4) + 7
        if pontos:
            o.insert(1, f'<line x1="{xl}" y1="{pontos[0]:.1f}" x2="{xl}" y2="{pontos[-1]:.1f}" stroke="{P["linha"]}" stroke-width="1"/>')
            for py in pontos:
                o.append(f'<circle cx="{xl}" cy="{py:.1f}" r="2.6" fill="{P["tx"]}" stroke="{P["cx"]}" stroke-width="1.2"/>')
        return y - 6, "".join(o)

    def p_quadro(self, pn, w):
        o, y0 = self.cabeca(pn, w)
        o, x, cols = [o], self.PAD, pn.get("colunas", [])
        if not cols:
            self._erro("quadro sem colunas")
            return y0, o[0]
        g = 8
        cw = (w - 2 * x - (len(cols) - 1) * g) / len(cols)
        fundo = 0
        for i, col in enumerate(cols):
            cx0 = x + i * (cw + g)
            o.append(self.t(col["titulo"].upper(), cx0 + 2, y0 - 2, 6.6, 700, P["cab"], fonte="Montserrat", esp=1,
                            caber=cw - 22))
            o.append(self.t(str(len(col.get("cartoes", []))), cx0 + cw - 2, y0 - 2, 8, 700, P["txs"], "end"))
            y = y0 + 6
            for cart in col.get("cartoes", []):
                pad = 7
                tem_ic = bool(cart.get("dono"))
                s1, h1 = self.bloco_txt(cart["texto"], cx0 + pad, y + pad + 9, cw - 2 * pad, 9.2, 600, lh=11.6)
                hh = pad + h1 + 2
                extra = []
                if tem_ic or cart.get("selo"):
                    ly = y + hh + 7
                    # dono à esquerda e selo à direita na mesma linha; não cabendo os dois, o selo desce uma linha
                    ch_w = self.chip(cart.get("selo"), 0, 0)[1] if cart.get("selo") else 0
                    dw = 13 + self.larg(cart["dono"], 8.4) if tem_ic else 0
                    junto = not (tem_ic and ch_w) or dw + 4 + ch_w <= cw - 2 * pad
                    if tem_ic:
                        extra.append(self.icone(cart.get("dono_icone", "pessoa"), cx0 + pad + 5, ly - 0.5, P["txs"], 0.82))
                        extra.append(self.t(cart["dono"], cx0 + pad + 13, ly + 3, 8.4, 400, P["txs"],
                                            caber=cw - 2 * pad - 13 - (ch_w + 4 if junto and ch_w else 0)))
                    if cart.get("selo"):
                        lc = ly if junto else ly + 18
                        extra.append(self.chip(cart["selo"], cx0 + cw - pad, lc)[0])
                    hh += 18 if junto else 36
                hh += pad - 2
                traco = ' stroke-dasharray="3.5 2.5"' if cart.get("tracejado") else ""
                o.append(f'<rect x="{cx0:.1f}" y="{y:.1f}" width="{cw:.1f}" height="{hh:.1f}" rx="5" fill="{P["raia_b"]}" stroke="{P["linha"]}" stroke-width="0.8"{traco}/>')
                o += [s1] + extra
                y += hh + 6
            fundo = max(fundo, y)
        return fundo - 2, "".join(o)

    def p_conversa(self, pn, w):
        o, x = [], self.PAD
        # cabeça própria: o contato e o estado, como no aplicativo de conversa
        o.append(f'<circle cx="{x + 10}" cy="15" r="9.5" fill="{P["raia_b"]}" stroke="{P["linha"]}" stroke-width="0.8"/>')
        o.append(self.icone(pn.get("icone", "pessoa"), x + 10, 15.5, P["txs"], 0.95))
        o.append(self.t(pn.get("titulo", ""), x + 26, 13, 10, 600, caber=w - 2 * x - 26))
        if pn.get("sub"):
            o.append(self.t(pn["sub"], x + 26, 24.5, 8.4, 400, P["txs"], caber=w - 2 * x - 26))
        o.append(f'<line x1="{x}" y1="31" x2="{w - x}" y2="31" stroke="{P["borda"]}" stroke-width="0.8"/>')
        y, bw = 40, (w - 2 * x) * 0.78
        for m in pn.get("mensagens", []):
            nos = m.get("de", "eles") == "nos"
            pad = 7
            hora = m.get("hora", "")
            hw = self.larg(hora, 7.6) if hora else 0
            ls = self.quebra(m["texto"], bw - 2 * pad, 9.4, 400)
            tw = max([self.larg(l, 9.4) for l in ls] + [hw])
            bw_real = tw + 2 * pad
            hh = pad + len(ls) * 12.2 + (10 if hora else 0) + 3
            bx = w - x - bw_real if nos else x
            fill = P["raia_b"] if nos else P["cx"]
            o.append(f'<rect x="{bx:.1f}" y="{y:.1f}" width="{bw_real:.1f}" height="{hh:.1f}" rx="7" fill="{fill}" stroke="{P["linha"]}" stroke-width="0.8"/>')
            for k, l in enumerate(ls):
                o.append(self.t(l, bx + pad, y + pad + 8 + k * 12.2, 9.4, 400, P["tx"], caber=bw - 2 * pad))
            if hora:
                o.append(self.t(hora, bx + bw_real - pad, y + hh - 5, 7.6, 400, P["txs"], "end"))
            y += hh + 6
        return y - 2, "".join(o)

    def p_notificacoes(self, pn, w):
        o, y0 = self.cabeca(pn, w)
        o, x, y = [o], self.PAD, y0 - 12
        for it in pn.get("itens", []):
            pad, xi = 8, x + 26
            hora = it.get("hora", "")
            hw = self.larg(hora, 8, 400) + 8 if hora else 0
            util = w - x - xi - pad
            s1, h1 = self.bloco_txt(it["titulo"], xi, y + pad + 9, util - hw, 9.6, 600, lh=12)
            s2, h2 = self.bloco_txt(it["texto"], xi, y + pad + 9 + h1, util, 8.8, 400, P["txs"], lh=11.2) if it.get("texto") else ("", 0)
            hh = 2 * pad + h1 + h2
            o.append(f'<rect x="{x}" y="{y:.1f}" width="{w - 2 * x}" height="{hh:.1f}" rx="6" fill="{P["raia_b"]}" stroke="{P["linha"]}" stroke-width="0.8"/>')
            o.append(self.icone(it.get("icone", "check"), x + 13, y + pad + 5.5))
            o += [s1, s2]
            if hora:
                o.append(self.t(hora, w - x - pad, y + pad + 9, 8, 400, P["txs"], "end"))
            y += hh + 6
        return y - 2, "".join(o)

    def p_fila(self, pn, w):
        """O dono no meio: a fila de coisas esperando por ele, todas apontando para a mesma pessoa."""
        o, y0 = self.cabeca(pn, w)
        o, x, itens = [o], self.PAD, pn.get("itens", [])
        cw = (w - 2 * x) * 0.56
        hc, g = 22, 6
        alto = len(itens) * (hc + g) - g
        px_, r = x + cw + (w - 2 * x - cw) / 2 + 6, 24
        cy = y0 - 6 + max(alto, 2 * r + 40) / 2
        for k, it in enumerate(itens):
            yy = y0 - 6 + k * (hc + g)
            texto = it if isinstance(it, str) else it["texto"]
            o.append(f'<rect x="{x}" y="{yy:.1f}" width="{cw:.1f}" height="{hc}" rx="5" fill="{P["raia_b"]}" stroke="{P["linha"]}" stroke-width="0.8" stroke-dasharray="3.5 2.5"/>')
            o.append(self.icone("espera", x + 11, yy + hc / 2, P["txs"], 0.8))
            o.append(self.t(texto, x + 21, yy + hc / 2 + 3.3, 9, 600, caber=cw - 27))
            o.append(f'<path d="M{x + cw + 1:.1f},{yy + hc / 2:.1f} L{px_ - r - 5:.1f},{cy:.1f}" stroke="{P["linha"]}" stroke-width="0.9" fill="none" stroke-dasharray="3 2.5"/>')
        o.append(f'<circle cx="{px_:.1f}" cy="{cy:.1f}" r="{r}" fill="{P["raia_b"]}" stroke="{P["tx"]}" stroke-width="1.6"/>')
        o.append(self.icone("pessoa", px_, cy + 1, P["tx"], 2.6))
        n = str(pn.get("contador", len(itens)))
        nw = self.larg(n, 9.5, 700) + 10
        o.append(f'<rect x="{px_ + r * 0.62:.1f}" y="{cy - r - 4:.1f}" width="{nw:.1f}" height="15" rx="7.5" fill="{P["tx"]}"/>')
        o.append(self.t(n, px_ + r * 0.62 + nw / 2, cy - r + 6.6, 9.5, 700, P["fundo"], "middle"))
        lw = w - x - (x + cw + 14)
        o.append(self.t(pn.get("pessoa", ""), px_, cy + r + 15, 10.5, 700, P["tx"], "middle", caber=lw))
        if pn.get("texto"):
            s, _ = self.bloco_txt(pn["texto"], px_, cy + r + 28, lw, 8.6, 400, P["txs"], lh=11, ancora="middle")
            o.append(s)
        return max(y0 - 6 + alto, cy + r + 32 + (11 * len(self.quebra(pn.get("texto", ""), lw, 8.6)) if pn.get("texto") else 0)) + 4, "".join(o)

    def p_vazio(self, pn, w):
        """Começar do zero: a tela em branco, o campo vazio e o cursor."""
        o, x = [], self.PAD
        y = 34
        o.append(self.t(pn.get("titulo", ""), w / 2, y, 14, 600, P["tx"], "middle", caber=w - 2 * x))
        y += 16
        if pn.get("texto"):
            s, h = self.bloco_txt(pn["texto"], w / 2, y, w - 4 * x, 9.4, 400, P["txs"], lh=12, ancora="middle")
            o.append(s)
            y += h
        y += 6
        bx, bw, bh = x + 14, w - 2 * x - 28, 30
        o.append(f'<rect x="{bx}" y="{y:.1f}" width="{bw}" height="{bh}" rx="15" fill="{P["raia_b"]}" stroke="{P["linha"]}" stroke-width="0.9"/>')
        o.append(f'<line x1="{bx + 16}" y1="{y + 8:.1f}" x2="{bx + 16}" y2="{y + bh - 8:.1f}" stroke="{P["tx"]}" stroke-width="1.3"/>')
        if pn.get("campo"):
            o.append(self.t(pn["campo"], bx + 22, y + bh / 2 + 3.4, 9.4, 400, P["cab"], caber=bw - 60))
        o.append(f'<circle cx="{bx + bw - 15}" cy="{y + bh / 2:.1f}" r="9" fill="{P["tx"]}"/>')
        o.append(f'<path d="M{bx + bw - 15},{y + bh / 2 + 4:.1f} L{bx + bw - 15},{y + bh / 2 - 4:.1f} M{bx + bw - 18.5},{y + bh / 2 - 0.6:.1f} L{bx + bw - 15},{y + bh / 2 - 4:.1f} L{bx + bw - 11.5},{y + bh / 2 - 0.6:.1f}" stroke="{P["fundo"]}" stroke-width="1.4" fill="none" stroke-linecap="round"/>')
        y += bh + 14
        if pn.get("nota"):
            ch, cw_ = self.chip([pn["nota"], "tracejado"], 0, 0)
            o.append(f'<g transform="translate({w / 2 + cw_ / 2:.1f},{y:.1f})">{ch}</g>')
            y += 14
        return y, "".join(o)

    def p_cartoes(self, pn, w):
        o, y0 = self.cabeca(pn, w) if pn.get("titulo") else ("", 14)
        o, x, itens = [o], self.PAD, pn.get("itens", [])
        if not itens:
            return y0, o[0]
        g = 8
        cw = (w - 2 * x - (len(itens) - 1) * g) / len(itens)
        alto = 0
        partes = []
        for i, it in enumerate(itens):
            cx0 = x + i * (cw + g)
            ytop = y0 - 12
            s, h = self.bloco_txt(it.get("legenda", ""), cx0 + 8, ytop + 42, cw - 16, 8.4, 400, P["txs"], lh=10.6)
            partes.append((cx0, ytop, it, s, h))
            alto = max(alto, 42 + h + 4)
        for cx0, ytop, it, s, h in partes:
            o.append(f'<rect x="{cx0:.1f}" y="{ytop:.1f}" width="{cw:.1f}" height="{alto:.1f}" rx="6" fill="{P["raia_b"]}" stroke="{P["linha"]}" stroke-width="0.8"/>')
            o.append(self.t(str(it["valor"]), cx0 + 8, ytop + 28, 22, 400, P["tx"], fonte="Anton", caber=cw - 16))
            o.append(s)
        return y0 - 12 + alto, "".join(o)

    PAINEIS = ("lista", "log", "quadro", "conversa", "notificacoes", "fila", "vazio", "cartoes", "conversas", "tabela", "contador")

    def marca_chamada(self, n, x, y):
        """O número da chamada pousado na janela (o texto dela sai fora, embaixo)."""
        n = str(n)
        if self.leitor:
            return (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7.6" fill="{P["fundo"]}" stroke="{P["tx"]}" stroke-width="1.3"/>'
                    + self.t(n, x, y + 3.3, 9, 700, P["tx"], "middle"))
        return (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="8" fill="{P["tx"]}" stroke="{P["fundo"]}" stroke-width="1.4"/>'
                + self.t(n, x, y + 3.3, 9, 700, P["fundo"], "middle"))

    # ---------- a janela ----------
    def _montar(self):
        c, W = self.c, self.W
        o, y, marcas = [], 0, []
        # barra de título: três pontos e o nome da janela
        o.append(f'<rect x="0.5" y="0.5" width="{W - 1}" height="27" rx="8" fill="{P["raia_b"]}"/>')
        o.append(f'<rect x="0.5" y="14" width="{W - 1}" height="14" fill="{P["raia_b"]}"/>')
        for k in range(3):
            o.append(f'<circle cx="{15 + k * 12}" cy="14" r="3.6" fill="{P["linha"]}"/>')
        if c.get("titulo"):
            self.onde = "barra"
            o.append(self.t(c["titulo"], W / 2, 17.5, 9.4, 600, P["txs"], "middle", caber=W - 140))
        y = 28
        # abas (as soltas mostram o trabalho espalhado; a ativa fica na cor do painel)
        if c.get("abas"):
            self.onde = "abas"
            o.append(f'<rect x="0.5" y="{y}" width="{W - 1}" height="27" fill="{P["raia_b"]}"/>')
            ax = 10
            for a in c["abas"]:
                a = {"texto": a} if isinstance(a, str) else a
                tw = self.larg(a["texto"], 8.8, 600)
                aw = tw + 36
                ativa = a.get("ativa")
                if ax + aw > W - 10:
                    self._erro(f"as abas não cabem na largura da janela (passou em {a['texto']!r})")
                    break
                fill = P["raia_a"] if ativa else P["raia_b"]
                o.append(f'<path d="M{ax},{y + 27} L{ax},{y + 9} Q{ax},{y + 4} {ax + 5},{y + 4} L{ax + aw - 5},{y + 4} Q{ax + aw},{y + 4} {ax + aw},{y + 9} L{ax + aw},{y + 27}" '
                         f'fill="{fill}" stroke="{P["linha"] if ativa else P["borda"]}" stroke-width="0.8"/>')
                o.append(f'<circle cx="{ax + 10}" cy="{y + 15.5}" r="3" fill="{P["tx"] if ativa else P["cab"]}"/>')
                o.append(self.t(a["texto"], ax + 18, y + 18.6, 8.8, 600, P["tx"] if ativa else P["txs"]))
                o.append(f'<path d="M{ax + aw - 11},{y + 12.5} L{ax + aw - 6},{y + 17.5} M{ax + aw - 6},{y + 12.5} L{ax + aw - 11},{y + 17.5}" stroke="{P["cab"]}" stroke-width="1" fill="none"/>')
                ax += aw + 3
            if c.get("chamada_abas"):
                marcas.append((c["chamada_abas"], ax + 10, y + 15.5))
            y += 27
        # endereço
        if c.get("endereco"):
            self.onde = "endereço"
            o.append(f'<rect x="0.5" y="{y}" width="{W - 1}" height="24" fill="{P["raia_a"]}"/>')
            o.append(f'<rect x="12" y="{y + 4}" width="{W - 24}" height="16" rx="8" fill="{P["raia_b"]}" stroke="{P["borda"]}" stroke-width="0.8"/>')
            o.append(self.t(c["endereco"], 24, y + 15.3, 8.4, 400, P["txs"], caber=W - 48))
            y += 24
            o.append(f'<line x1="0.5" y1="{y}" x2="{W - 0.5}" y2="{y}" stroke="{P["borda"]}" stroke-width="0.8"/>')
        # cabeçalho: uma linha de texto acima dos painéis (29/11/2026: "Feito de madrugada, sem você.")
        if c.get("cabecalho"):
            self.onde = "cabeçalho"
            s, h = self.bloco_txt(c["cabecalho"], self.PAD, y + 22, W - 2 * self.PAD, 10.5, 600, P["tx"], lh=13.5)
            o.append(s)
            y += h + 14
        # corpo: painéis em grade
        ncol = c.get("colunas", 2)
        cw = (W - 2 * self.PAD - (ncol - 1) * self.GAP) / ncol
        y += self.PAD
        linha, col, linhas = [], 0, []
        for k, pn in enumerate(c.get("paineis", [])):
            span = min(pn.get("span", 1), ncol)
            if col + span > ncol:
                linhas.append(linha); linha, col = [], 0
            linha.append((pn, col, span)); col += span
        if linha:
            linhas.append(linha)
        corpo = []
        for ln in linhas:
            medidos = []
            for pn, col, span in ln:
                tipo = pn.get("tipo", "lista")
                self.onde = f"painel {pn.get('titulo') or tipo}"
                if tipo not in self.PAINEIS:
                    self._erro(f"tipo {tipo!r} ({' · '.join(self.PAINEIS)})")
                    continue
                w = span * cw + (span - 1) * self.GAP
                h, s = getattr(self, f"p_{tipo}")(pn, w)
                medidos.append((col, w, h + self.PAD - 4, s, pn))
            hl = max([m[2] for m in medidos] + [0])
            for col, w, h, s, pn in medidos:
                x = self.PAD + col * (cw + self.GAP)
                traco = ' stroke-dasharray="4 3"' if pn.get("tracejado") else ""
                corpo.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{hl:.1f}" rx="6" fill="{P["cx"]}" stroke="{P["borda"]}" stroke-width="0.9"{traco}/>')
                corpo.append(f'<g transform="translate({x:.1f},{y:.1f})">{s}</g>')
                if pn.get("chamada"):
                    marcas.append((pn["chamada"], x + w - 4, y + 4))
            y += hl + self.GAP
        y += self.PAD - self.GAP
        # barra de estado
        if c.get("rodape"):
            self.onde = "barra de estado"
            corpo.append(f'<line x1="0.5" y1="{y}" x2="{W - 0.5}" y2="{y}" stroke="{P["borda"]}" stroke-width="0.8"/>')
            ic = c.get("rodape_icone")
            xr = 14
            if ic:
                corpo.append(self.icone(ic, 20, y + 11.5, P["txs"], 0.85)); xr = 32
            corpo.append(self.t(c["rodape"], xr, y + 14.6, 8.4, 400, P["txs"], caber=W - xr - 14))
            y += 23
        Hj = y   # altura da janela; as chamadas saem fora dela, embaixo
        fora = []
        if c.get("chamadas"):
            # 29/11/2026: chamadas numeradas FORA da janela; o número pousa no painel (campo "chamada") ou nas abas
            # ("chamada_abas"). Cada chamada é uma fala: texto e fonte ("você, 29/10") em cinza.
            self.onde = "chamadas"
            usados = {str(m[0]) for m in marcas}
            y += 16
            for k, ch in enumerate(c["chamadas"], 1):
                ch = {"texto": ch} if isinstance(ch, str) else ch
                n = str(ch.get("n", k))
                if c.get("chamadas_marcadas", True) and n not in usados:
                    self._erro(f"chamada {n} sem número pousado na janela (campo 'chamada' no painel ou 'chamada_abas')")
                sem_num = self.leitor and not c.get("chamadas_marcadas", True)
                if not sem_num:
                    fora.append(self.marca_chamada(n, 8, y - 3.4))
                txt = ch["texto"] + (f" ({ch['fonte']})" if ch.get("fonte") else "")
                xt = 0 if sem_num else 22
                s, h = self.bloco_txt(txt, xt, y, W - xt - 2, 9.4, 400, P["tx"], lh=12.2)
                fora.append(s)
                y += max(h, 14) + 6
            y -= 4
        self.H = y
        self.onde = "janela"
        lim = c.get("altura_max", ALTURA_MAX[self.tam])
        if self.H > lim:
            self._erro(f"a tela tem {self.H:.0f} de altura e cabe {lim} na página: tirar item ou painel")
        fundo = [f'<rect x="0.5" y="0.5" width="{W - 1}" height="{Hj - 1:.1f}" rx="8" fill="{P["raia_a"]}"/>']
        borda = f'<rect x="0.5" y="0.5" width="{W - 1}" height="{Hj - 1:.1f}" rx="8" fill="none" stroke="{P["cx_b"]}" stroke-width="1.1"/>'
        pousos = "".join(self.marca_chamada(n, mx, my) for n, mx, my in marcas)
        return "".join(fundo + o + corpo) + borda + pousos + "".join(fora)

    def conferir(self):
        return list(self.erros)

    def svg(self):
        return (f'<svg class="tela" viewBox="0 0 {self.W} {self.H:.0f}" xmlns="http://www.w3.org/2000/svg">'
                + self._svg + "</svg>")
