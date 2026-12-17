"""
bpmn_raias.py · MOTOR do MODELO 13 do CATALOGO-PDF (BPMN): desenho de BPMN em raias horizontais, em SVG inline
(13/11/2026 no caso 0; promovido a modelo em 14/11/2026). Quem chama é o gerar_bpmn.py desta pasta.

Vocabulário do MODELO 10 do CATALOGO-PDF (90-templates/roteiro-do-dia/gerar_roteiro.py): tarefa em retângulo
arredondado, decisão em losango com "×", início em círculo fino, fim em círculo grosso, aviso em tracejado.
O que muda aqui: raias HORIZONTAIS por papel (o modelo 10 tem duas raias verticais), paleta clara marinho
e o marcador numerado do ponto em que o sistema entra.

Tudo o que é desenhado é conferido antes de sair (Diagrama.conferir):
  · texto medido com a própria fonte (pdf-noturno/fontes/inter-*.woff2): nenhuma linha passa da caixa;
  · nenhuma seta atravessa caixa, losango ou evento que não seja a origem ou o destino dela;
  · nenhuma caixa encosta em outra, nem sai da raia;
  · todo caractere existe na fonte (o que falta cai em fonte do sistema e o PDF reprova por Type3).
Defeito de desenho se corrige AQUI.
"""
import html
from pathlib import Path
from fontTools.ttLib import TTFont

E = html.escape

# Paleta clara marinho: a mesma de html[data-paleta="marinho"] no pdf-noturno/eletrico-claro.css (gelo, cartão
# branco, tinta marinho, azul de informação). Para outra paleta, troca-se P e SINAL juntos com a do texto.
# A escura do caso 0, para quem quiser o mapa no modelo 1:
#   fundo #05070F · raia #070B1A/#090E20 · borda #1B2544 · caixa #0B1026/#33448A · tracejada #070B1A/#8A93AD
#   texto #FFFFFF/#9AA4C2 · cabeça #8A93AD · seta #6C7DC0 · mensagem #4A5890 · azul #2F6BFF/#5B8CFF · rótulo #BFD0FF
# Régua: nenhum matiz entre 150° e 200°; verde só o verde-sinal puro (~142°).
# paletas do desenho; a do texto tem o mesmo nome no eletrico-claro.css (as duas se trocam juntas)
PALETAS = {
    "marinho": dict(fundo="#FFFFFF", raia_a="#F4F7FB", raia_b="#E8EDF5", borda="#C4CEDD", linha="#A9B6CA",
                    cx="#FFFFFF", cx_b="#5C76A0", sem="#EEF2F8", sem_b="#7D8BA3",
                    tx="#0A2A47", txs="#4F5D74", cab="#4F5D74", seta="#46597A", msg="#7A8DB0",
                    azul="#2563EB", azul_c="#1D4ED8", rot="#17406A", chx="#0A2A47", cht="#FFFFFF", chs="#C9D4E5"),
    # grafite sobre branco: puxada para o cinza e o branco, sem azul claro no desenho.
    "grafite": dict(fundo="#FFFFFF", raia_a="#F8F8F8", raia_b="#EFEFEF", borda="#D0D0D0", linha="#B3B3B3",
                    cx="#FFFFFF", cx_b="#5A5A5A", sem="#F3F3F3", sem_b="#8C8C8C",
                    tx="#1C1C1C", txs="#555555", cab="#555555", seta="#4A4A4A", msg="#8C8C8C",
                    azul="#3A3A3A", azul_c="#1F1F1F", rot="#2B2B2B", chx="#1C1C1C", cht="#FFFFFF", chs="#CFCFCF"),
    # preto e branco, nessa ordem: preto domina, branco desenha,
    # cinza só para hierarquia. Liga "sinais": "mono" sozinho (gerar_bpmn.py): cor de estado não tem contraste aqui.
    "preto": dict(fundo="#000000", raia_a="#0A0A0A", raia_b="#141414", borda="#3A3A3A", linha="#5C5C5C",
                  cx="#000000", cx_b="#E6E6E6", sem="#0D0D0D", sem_b="#9A9A9A",
                  tx="#FFFFFF", txs="#B5B5B5", cab="#9A9A9A", seta="#D6D6D6", msg="#8F8F8F",
                  azul="#E6E6E6", azul_c="#FFFFFF", rot="#E0E0E0", chx="#FFFFFF", cht="#000000", chs="#3A3A3A"),
}
# 02/12/2026 (modo leitor): chx · cht · chs = fundo, título e segunda linha da caixa CHEIA (raia de gente). No preto,
# caixa branca com letra preta; a raia da IA fica com a caixa de contorno (cx · cx_b). É o contraste que mostra quem trabalha.
ESCURAS = {"preto"}   # paletas de fundo escuro: sinais sempre na tinta
P = dict(PALETAS["marinho"])


def usar_paleta(nome):
    """Troca a paleta do desenho em lugar. Os sinais dos estados (SINAL) não mudam: são a leitura do ponto."""
    if nome not in PALETAS:
        raise SystemExit(f"paleta '{nome}' não existe no desenho (bpmn_raias.PALETAS): {', '.join(PALETAS)}")
    P.clear()
    P.update(PALETAS[nome])
# estados do ponto, com os sinais do sistema: traço/forma · letra (contraste AA sobre branco e gelo)
# 02/12/2026: "ponto" = forma única do modo leitor (disco com o número, sem legenda de estados)
SINAL = {"ponto": ("#1F2937", "#1F2937"), "ar": ("#15803D", "#166534"), "montando": ("#D98A00", "#8A5300"), "planejado": ("#2563EB", "#1D4ED8"),
         "fora": ("#7D8BA3", "#4F5D74"), "combinar": ("#B3211E", "#B3211E")}


class Medidor:
    def __init__(self, caminho):
        f = TTFont(str(caminho))
        self.cmap, self.hmtx, self.upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm

    def larg(self, texto, px):
        return sum(self.hmtx[self.cmap[ord(c)]][0] if ord(c) in self.cmap else self.upm * 0.6 for c in texto) * px / self.upm

    def faltam(self, texto):
        return sorted({c for c in texto if ord(c) not in self.cmap and c != "\n"})


class Diagrama:
    """raias: [(id, nome, altura)] ou [(id, nome, altura, {"grupo": "HOJE", "cheia": True})] · x0: largura da faixa
    do nome da raia. 02/12/2026 (modo leitor): raias com "grupo" ganham, à esquerda do nome, uma faixa com o nome do
    grupo cobrindo as raias dele, e um divisor grosso entre um grupo e o seguinte; "cheia" pinta as caixas daquela raia."""

    T_PX, S_PX, T_LH, S_LH, PAD = 12, 10, 14, 12, 9
    NOTA_PX, NOTA_LH = 12.5, 16
    XG = 24   # largura da faixa do grupo, quando há grupo

    def __init__(self, prefixo, largura, raias, fontes: Path, x0=30, topo=0):
        com_grupo = any(len(r) > 3 and (r[3] or {}).get("grupo") for r in raias)
        self.xg = self.XG if com_grupo else 0
        self.p, self.W, self.x0 = prefixo, largura, x0 + self.xg
        self.m6, self.m4 = Medidor(fontes / "inter-600.woff2"), Medidor(fontes / "inter-400.woff2")
        self.mc = Medidor(fontes / "montserrat-700.woff2")   # nome da raia (29/11/2026: conferido contra a altura)
        self.raias, y = {}, topo
        for i, r in enumerate(raias):
            rid, nome, alt = r[0], r[1], r[2]
            op = (r[3] if len(r) > 3 else None) or {}
            self.raias[rid] = dict(nome=nome, y=y, h=alt, i=i, grupo=op.get("grupo"), cheia=bool(op.get("cheia")))
            y += alt
        self.H = y
        # grupos: raias seguidas com o mesmo nome de grupo
        self.grupos = []
        for r in self.raias.values():
            if r["grupo"] and self.grupos and self.grupos[-1]["nome"] == r["grupo"] and self.grupos[-1]["y1"] == r["y"]:
                self.grupos[-1]["y1"] = r["y"] + r["h"]; self.grupos[-1]["n"] += 1
            elif r["grupo"]:
                self.grupos.append(dict(nome=r["grupo"], y0=r["y"], y1=r["y"] + r["h"], n=1))
        self.nos, self.setas, self.marcas, self.extras, self.erros, self.textos = {}, [], [], [], [], []
        self.rotulos = []   # (dono, x0, y0, x1, y1) de todo rótulo solto, para a conferência

    # ---------- texto ----------
    @staticmethod
    def _gulosa(bloco, larg, med, px):
        linhas, atual = [], ""
        for palavra in bloco.split(" "):
            tent = (atual + " " + palavra).strip()
            if med.larg(tent, px) <= larg or not atual:
                atual = tent
            else:
                linhas.append(atual); atual = palavra
        return linhas + [atual]

    def _quebrar(self, texto, larg, med, px):
        """Quebra equilibrada: com o mesmo número de linhas da quebra gulosa, a menor largura possível.
        Sem isso a última linha fica com uma palavra só ("Lançar a venda no / ERP")."""
        linhas = []
        for bloco in texto.split("\n"):
            base = self._gulosa(bloco, larg, med, px)
            melhor, w = base, larg
            while len(base) > 1 and w > 20:
                w -= 2
                t = self._gulosa(bloco, w, med, px)
                if len(t) > len(base) or max(med.larg(l, px) for l in t) > larg:
                    break
                melhor = t
            linhas += melhor
        return linhas

    def _anotar(self, texto, med):
        self.textos.append(texto)
        f = med.faltam(texto)
        if f:
            self.erros.append(f"caractere fora da fonte {f} em: {texto!r}")

    # ---------- nós ----------
    def _cy(self, raia, dy):
        r = self.raias[raia]
        return r["y"] + r["h"] / 2 + dy

    def tarefa(self, nid, raia, x, titulo, sub="", w=132, dy=0, sem_registro=False):
        """x = borda esquerda. sem_registro=True: tarefa feita de cabeça, no papel ou na conversa (borda tracejada)."""
        util = w - 2 * self.PAD
        lt = self._quebrar(titulo, util, self.m6, self.T_PX)
        ls = self._quebrar(sub, util, self.m4, self.S_PX) if sub else []
        for l in lt:
            self._anotar(l, self.m6)
            if self.m6.larg(l, self.T_PX) > util + 0.5:
                self.erros.append(f"{nid}: título não cabe na caixa: {l!r}")
        for l in lt + ls:
            if l.startswith("·") or l.endswith("·"):
                self.erros.append(f"{nid}: linha começa ou termina em '·': {l!r} (pôr a quebra à mão no texto)")
        for l in ls:
            self._anotar(l, self.m4)
            if self.m4.larg(l, self.S_PX) > util + 0.5:
                self.erros.append(f"{nid}: subtítulo não cabe na caixa: {l!r}")
        h = 2 * self.PAD + len(lt) * self.T_LH + (len(ls) * self.S_LH + 2 if ls else 0)
        cy = self._cy(raia, dy)
        self.nos[nid] = dict(t="tarefa", raia=raia, x=x, y=cy - h / 2, w=w, h=h, cx=x + w / 2, cy=cy,
                             lt=lt, ls=ls, sem=sem_registro, cheia=self.raias[raia]["cheia"])
        return self.nos[nid]

    def nota(self, nid, raia, xa, xb, texto, dy=0):
        """02/12/2026 (modo leitor): texto solto, centrado na raia entre xa e xb, sem caixa e sem seta. Não é tarefa:
        fica fora da contagem. Não cabe entre xa e xb: erro (quebra-se à mão com \n)."""
        linhas = texto.split("\n")
        for l in linhas:
            self._anotar(l, self.m4)
        w = max(self.m4.larg(l, self.NOTA_PX) for l in linhas)
        if w > xb - xa:
            self.erros.append(f"{nid}: a nota ({w:.0f} px) não cabe entre x {xa:.0f} e {xb:.0f}")
        h = len(linhas) * self.NOTA_LH
        cx, cy = (xa + xb) / 2, self._cy(raia, dy)
        self.nos[nid] = dict(t="nota", raia=raia, x=cx - w / 2, y=cy - h / 2, w=w, h=h, cx=cx, cy=cy, linhas=linhas)
        return self.nos[nid]

    def evento(self, nid, raia, cx, tipo="inicio", rotulo="", dy=0, rot_lado="b"):
        """tipo: inicio · fim · elo (continua em outra página) · tempo."""
        r = 12
        cy = self._cy(raia, dy)
        self.nos[nid] = dict(t="evento", tipo=tipo, raia=raia, x=cx - r, y=cy - r, w=2 * r, h=2 * r, cx=cx, cy=cy,
                             rotulo=rotulo, rot_lado=rot_lado)
        for l in rotulo.split("\n"):
            self._anotar(l, self.m4)
        return self.nos[nid]

    def decisao(self, nid, raia, cx, rotulo="", dy=0, rot_lado="t"):
        r = 19
        cy = self._cy(raia, dy)
        self.nos[nid] = dict(t="decisao", raia=raia, x=cx - r, y=cy - r, w=2 * r, h=2 * r, cx=cx, cy=cy,
                             rotulo=rotulo, rot_lado=rot_lado)
        for l in rotulo.split("\n"):
            self._anotar(l, self.m6)
        return self.nos[nid]

    # ---------- setas ----------
    def _porta(self, n, lado, desl=0):
        if lado == "r": return (n["x"] + n["w"], n["cy"] + desl)
        if lado == "l": return (n["x"], n["cy"] + desl)
        if lado == "t": return (n["cx"] + desl, n["y"])
        return (n["cx"] + desl, n["y"] + n["h"])

    def seta(self, de, para, saida="r", entrada="l", via=None, rot="", rot_xy=None, msg=False, ds=0, de_=0):
        """via: lista de pontos (x, y); None = rota automática em L ou Z. ds/de_: deslocamento da porta de saída/entrada.
        msg=True: tracejada (informação que passa por conversa, não por sistema)."""
        a, b = self.nos[de], self.nos[para]
        p1, p2 = self._porta(a, saida, ds), self._porta(b, entrada, de_)
        if via is None:
            via = []
            horiz_s, horiz_e = saida in "rl", entrada in "rl"
            if horiz_s and horiz_e:
                if abs(p1[1] - p2[1]) > 0.5:
                    mx = (p1[0] + p2[0]) / 2
                    via = [(mx, p1[1]), (mx, p2[1])]
            elif horiz_s and not horiz_e:
                via = [(p2[0], p1[1])]
            elif not horiz_s and horiz_e:
                via = [(p1[0], p2[1])]
            elif abs(p1[0] - p2[0]) > 0.5:
                my = (p1[1] + p2[1]) / 2
                via = [(p1[0], my), (p2[0], my)]
        pts = [p1] + [tuple(v) for v in via] + [p2]
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            if abs(xa - xb) > 0.5 and abs(ya - yb) > 0.5:
                self.erros.append(f"seta {de}->{para}: trecho diagonal {(xa, ya)}-{(xb, yb)}")
        self.setas.append(dict(de=de, para=para, pts=pts, rot=rot, rot_xy=rot_xy, msg=msg))
        if rot:
            self._anotar(rot, self.m4)

    def marcador(self, numero, no, estado, canto="tr"):
        """estado: ar · montando · planejado · fora · combinar."""
        n = self.nos[no]
        x = n["x"] + n["w"] if canto[1] == "r" else n["x"]
        y = n["y"] if canto[0] == "t" else n["y"] + n["h"]
        self.marcas.append(dict(n=numero, x=x, y=y, estado=estado, no=no))

    def faixa(self, titulo, xa, xb):
        """29/11/2026: rótulo de um grupo de colunas, acima das raias (precisa de topo > 0). Não cabe entre xa e xb: erro."""
        t = titulo.upper()
        self._anotar(t, self.m6)
        w = self.m6.larg(t, 8.5) + 1.8 * len(t)
        if w > xb - xa - 8:
            self.erros.append(f"faixa {titulo!r}: não cabe entre x {xa:.0f} e {xb:.0f}")
        if not hasattr(self, "faixas"):
            self.faixas = []
        self.faixas.append((t, xa, xb))

    def texto(self, x, y, linhas, cls="s", ancora="start"):
        for l in linhas:
            self._anotar(l, self.m4)
        self.extras.append(dict(x=x, y=y, linhas=linhas, cls=cls, ancora=ancora))

    # ---------- conferência ----------
    @staticmethod
    def _corta(seg, cx0, cy0, cx1, cy1):
        (xa, ya), (xb, yb) = seg
        x0, x1, y0, y1 = min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb)
        return x0 < cx1 and x1 > cx0 and y0 < cy1 and y1 > cy0

    def conferir(self):
        er = list(self.erros)
        nos = list(self.nos.items())
        for g in self.grupos:
            w = self.mc.larg(g["nome"].upper(), 9) + 2 * len(g["nome"])
            if w > g["y1"] - g["y0"] - 6:
                er.append(f"grupo {g['nome']!r}: o nome ({w:.0f} px) não cabe na altura das raias dele ({g['y1'] - g['y0']:.0f} px)")
        # 29/11/2026: o nome da raia (girado, Montserrat 8,5 com 1,8 de espaço) cabe na altura dela e na faixa do nome.
        # Antes não se conferia: um nome de raia longo saía da raia num mapa de conta.
        for rid, r in self.raias.items():
            linhas = r["nome"].split("\n")
            if len(linhas) * 11 > self.x0 - self.xg + 4:
                er.append(f"raia {rid}: {len(linhas)} linhas no nome não cabem na faixa do nome ({self.x0 - self.xg} px)")
            for l in linhas:
                w = self.mc.larg(l.upper(), 8.5) + 1.8 * len(l)
                if w > r["h"] - 3:
                    er.append(f"raia {rid}: o nome {l!r} ({w:.0f} px) não cabe na altura da raia ({r['h']} px)")
        for nid, n in nos:
            r = self.raias[n["raia"]]
            if n["y"] < r["y"] + 3 or n["y"] + n["h"] > r["y"] + r["h"] - 3:
                er.append(f"{nid}: sai da raia {n['raia']} (y {n['y']:.0f} a {n['y'] + n['h']:.0f}, raia {r['y']} a {r['y'] + r['h']})")
            if n["x"] < self.x0 + 4 or n["x"] + n["w"] > self.W - 4:
                er.append(f"{nid}: sai da largura do diagrama")
        for i, (a, na) in enumerate(nos):
            for b, nb in nos[i + 1:]:
                if (na["x"] < nb["x"] + nb["w"] + 6 and na["x"] + na["w"] + 6 > nb["x"]
                        and na["y"] < nb["y"] + nb["h"] + 6 and na["y"] + na["h"] + 6 > nb["y"]):
                    er.append(f"{a} e {b}: caixas encostadas ou sobrepostas")
        for s in self.setas:
            segs = list(zip(s["pts"], s["pts"][1:]))
            for nid, n in nos:
                if nid in (s["de"], s["para"]):
                    continue
                for seg in segs:
                    if self._corta(seg, n["x"] - 2, n["y"] - 2, n["x"] + n["w"] + 2, n["y"] + n["h"] + 2):
                        er.append(f"seta {s['de']}->{s['para']} atravessa {nid}")
                        break
            # a seta também não pode correr por dentro da própria origem/destino além da porta
            for nid in (s["de"], s["para"]):
                n = self.nos[nid]
                for seg in segs:
                    if self._corta(seg, n["x"] + 3, n["y"] + 3, n["x"] + n["w"] - 3, n["y"] + n["h"] - 3):
                        er.append(f"seta {s['de']}->{s['para']} entra por dentro de {nid}")
                        break
        # rótulos soltos (evento, decisão, seta): não encostam em caixa, em outro rótulo, em seta, na faixa da raia
        rots = []
        for nid, n in nos:
            med, px = (self.m6, 10) if n["t"] == "decisao" else (self.m4, self.S_PX)
            for l, x, y, a in self._geom_rotulo(n):
                rots.append((f"rótulo de {nid} ({l!r})", nid, self._caixa_texto(l, x, y, a, med, px)))
        for s in self.setas:
            g = self._geom_rot_seta(s)
            if g:
                rots.append((f"rótulo da seta {s['de']}->{s['para']} ({g[0]!r})", None, self._caixa_texto(g[0], g[1], g[2], g[3], self.m4, self.S_PX)))
        todos_seg = [seg for s in self.setas for seg in zip(s["pts"], s["pts"][1:])]
        for i, (nome, dono, (x0, y0, x1, y1)) in enumerate(rots):
            if x0 < self.x0 + 3 or x1 > self.W - 3 or y0 < 2 or y1 > self.H - 2:
                er.append(f"{nome}: sai do diagrama ou entra na faixa do nome da raia")
            for nid, n in nos:
                if nid == dono:      # o rótulo nasce fora do próprio nó, por construção (_geom_rotulo)
                    continue
                if x0 < n["x"] + n["w"] + 1 and x1 > n["x"] - 1 and y0 < n["y"] + n["h"] + 1 and y1 > n["y"] - 1:
                    er.append(f"{nome}: encosta em {nid}")
            for nome2, _, (a0, b0, a1, b1) in rots[i + 1:]:
                if x0 < a1 + 2 and x1 > a0 - 2 and y0 < b1 + 1 and y1 > b0 - 1:
                    er.append(f"{nome}: encosta em {nome2}")
            for seg in todos_seg:
                if self._corta(seg, x0 - 1, y0, x1 + 1, y1):
                    er.append(f"{nome}: uma seta passa por cima")
                    break
            for r in self.raias.values():
                if y0 < r["y"] < y1:
                    er.append(f"{nome}: cortado pela linha entre raias")
        # marcador: não cobre o título da caixa nem rótulo
        for m in self.marcas:
            n, R = self.nos[m["no"]], 10.5
            for k, l in enumerate(n.get("lt", [])):
                w = self.m6.larg(l, self.T_PX)
                ty = n["y"] + self.PAD + self.T_LH - 3.6 + k * self.T_LH
                tx0, tx1, ty0 = n["cx"] - w / 2, n["cx"] + w / 2, ty - self.T_PX * 0.78
                if tx1 > m["x"] - R and tx0 < m["x"] + R and ty0 < m["y"] + R:
                    er.append(f"marcador {m['n']}: cobre o título de {m['no']} ({l!r})")
            for nome, _, (x0, y0, x1, y1) in rots:
                if x0 < m["x"] + R and x1 > m["x"] - R and y0 < m["y"] + R and y1 > m["y"] - R:
                    er.append(f"marcador {m['n']}: cobre {nome}")
            for seg in todos_seg:
                if self._corta(seg, m["x"] - R + 2, m["y"] - R + 2, m["x"] + R - 2, m["y"] + R - 2):
                    er.append(f"marcador {m['n']}: em cima de uma seta")
                    break
        # cruzamento entre setas: informado, não reprova
        cruz = 0
        todos = [(k, seg) for k, s in enumerate(self.setas) for seg in zip(s["pts"], s["pts"][1:])]
        for i, (ka, sa) in enumerate(todos):
            for kb, sb in todos[i + 1:]:
                if ka == kb:
                    continue
                ha, hb = abs(sa[0][1] - sa[1][1]) < 0.5, abs(sb[0][1] - sb[1][1]) < 0.5
                if ha == hb:
                    continue
                h_, v_ = (sa, sb) if ha else (sb, sa)
                hx0, hx1 = sorted((h_[0][0], h_[1][0])); vy0, vy1 = sorted((v_[0][1], v_[1][1]))
                if hx0 + 1 < v_[0][0] < hx1 - 1 and vy0 + 1 < h_[0][1] < vy1 - 1:
                    cruz += 1
        return er, cruz

    # ---------- desenho ----------
    def svg(self, classe="fluxo", estilo=""):
        p, o = self.p, []
        o.append(f'<svg class="{classe}" style="{estilo}" viewBox="0 0 {self.W} {self.H:.0f}" xmlns="http://www.w3.org/2000/svg">')
        o.append(f"""<style>
  .{p}-t {{ font-family:Inter; font-size:{self.T_PX}px; font-weight:600; fill:{P['tx']}; text-anchor:middle; }}
  .{p}-s {{ font-family:Inter; font-size:{self.S_PX}px; font-weight:400; fill:{P['txs']}; text-anchor:middle; }}
  .{p}-r {{ font-family:Inter; font-size:{self.S_PX}px; font-weight:400; fill:{P['rot']}; }}
  .{p}-g {{ font-family:Inter; font-size:10px; font-weight:600; fill:{P['rot']}; }}
  .{p}-c {{ font-family:Montserrat; font-size:8.5px; font-weight:700; letter-spacing:1.8px; fill:{P['cab']}; text-anchor:middle; }}
  .{p}-n {{ font-family:Inter; font-size:10.5px; font-weight:700; text-anchor:middle; }}
  .{p}-tc {{ font-family:Inter; font-size:{self.T_PX}px; font-weight:600; fill:{P['cht']}; text-anchor:middle; }}
  .{p}-sc {{ font-family:Inter; font-size:{self.S_PX}px; font-weight:400; fill:{P['chs']}; text-anchor:middle; }}
  .{p}-o {{ font-family:Inter; font-size:{self.NOTA_PX}px; font-weight:400; fill:{P['txs']}; text-anchor:middle; }}
  .{p}-gr {{ font-family:Montserrat; font-size:9px; font-weight:700; letter-spacing:2px; fill:{P['tx']}; text-anchor:middle; }}
</style>
<defs>
  <marker id="{p}-m" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto"><path d="M0,0.8 L10,5 L0,9.2 z" fill="{P['seta']}"/></marker>
  <marker id="{p}-m2" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto"><path d="M0,0.8 L10,5 L0,9.2 z" fill="{P['msg']}"/></marker>
</defs>""")
        xr = self.xg + 0.5 if self.xg else 0.5
        for rid, r in self.raias.items():
            fundo = P["raia_a"] if r["i"] % 2 == 0 else P["raia_b"]
            o.append(f'<rect x="{xr}" y="{r["y"] + 0.5}" width="{self.W - xr - 0.5:g}" height="{r["h"]}" fill="{fundo}" stroke="{P["borda"]}"/>')
            o.append(f'<line x1="{self.x0}" y1="{r["y"]}" x2="{self.x0}" y2="{r["y"] + r["h"]}" stroke="{P["borda"]}"/>')
            cy = r["y"] + r["h"] / 2
            linhas = r["nome"].split("\n")
            for k, l in enumerate(linhas):
                xx = self.xg + (self.x0 - self.xg) / 2 + 3.2 + (k - (len(linhas) - 1) / 2) * 11
                o.append(f'<text class="{p}-c" transform="translate({xx:.1f},{cy:.1f}) rotate(-90)">{E(l.upper())}</text>')
        # 02/12/2026: grupo de raias (modo leitor): faixa com o nome à esquerda e divisor grosso entre grupos
        for k, g in enumerate(self.grupos):
            o.append(f'<rect x="0.5" y="{g["y0"] + 0.5}" width="{self.xg}" height="{g["y1"] - g["y0"]}" fill="{P["raia_b"]}" stroke="{P["borda"]}"/>')
            gy = (g["y0"] + g["y1"]) / 2
            o.append(f'<text class="{p}-gr" transform="translate({self.xg / 2 + 3.3:.1f},{gy:.1f}) rotate(-90)">{E(g["nome"].upper())}</text>')
            if k:
                o.append(f'<line x1="0" y1="{g["y0"]}" x2="{self.W}" y2="{g["y0"]}" stroke="{P["tx"]}" stroke-width="3"/>')
        for t, xa, xb in getattr(self, "faixas", []):
            yb = min(r["y"] for r in self.raias.values()) - 4
            o.append(f'<line x1="{xa + 2:.1f}" y1="{yb:.1f}" x2="{xb - 2:.1f}" y2="{yb:.1f}" stroke="{P["linha"]}" stroke-width="1"/>')
            o.append(f'<text class="{p}-c" x="{(xa + xb) / 2:.1f}" y="{yb - 6:.1f}">{E(t)}</text>')
        # setas por baixo dos nós
        for s in self.setas:
            d = " ".join(f"{x:.1f},{y:.1f}" for x, y in s["pts"])
            cor, mk, traco = (P["msg"], f"{p}-m2", ' stroke-dasharray="4 3"') if s["msg"] else (P["seta"], f"{p}-m", "")
            o.append(f'<polyline points="{d}" fill="none" stroke="{cor}" stroke-width="1.25"{traco} marker-end="url(#{mk})"/>')
            g = self._geom_rot_seta(s)
            if g:
                o.append(f'<text class="{p}-r" x="{g[1]:.1f}" y="{g[2]:.1f}">{E(g[0])}</text>')
        for nid, n in self.nos.items():
            if n["t"] == "tarefa":
                if n["sem"]:
                    o.append(f'<rect x="{n["x"]}" y="{n["y"]:.1f}" width="{n["w"]}" height="{n["h"]:.1f}" rx="7" fill="{P["sem"]}" stroke="{P["sem_b"]}" stroke-width="1.1" stroke-dasharray="4 3"/>')
                elif n.get("cheia"):
                    o.append(f'<rect x="{n["x"]}" y="{n["y"]:.1f}" width="{n["w"]}" height="{n["h"]:.1f}" rx="7" fill="{P["chx"]}" stroke="{P["chx"]}" stroke-width="1.1"/>')
                else:
                    o.append(f'<rect x="{n["x"]}" y="{n["y"]:.1f}" width="{n["w"]}" height="{n["h"]:.1f}" rx="7" fill="{P["cx"]}" stroke="{P["cx_b"]}" stroke-width="1.1"/>')
                ct, cs = (f"{p}-tc", f"{p}-sc") if n.get("cheia") else (f"{p}-t", f"{p}-s")
                y = n["y"] + self.PAD + self.T_LH - 3.6
                for l in n["lt"]:
                    o.append(f'<text class="{ct}" x="{n["cx"]:.1f}" y="{y:.1f}">{E(l)}</text>'); y += self.T_LH
                y += 1.2
                for l in n["ls"]:
                    o.append(f'<text class="{cs}" x="{n["cx"]:.1f}" y="{y:.1f}">{E(l)}</text>'); y += self.S_LH
            elif n["t"] == "nota":
                for k, l in enumerate(n["linhas"]):
                    o.append(f'<text class="{p}-o" x="{n["cx"]:.1f}" y="{n["y"] + 12 + k * self.NOTA_LH:.1f}">{E(l)}</text>')
            elif n["t"] == "decisao":
                cx, cy, r = n["cx"], n["cy"], n["w"] / 2
                o.append(f'<polygon points="{cx},{cy - r} {cx + r},{cy} {cx},{cy + r} {cx - r},{cy}" fill="{P["cx"]}" stroke="{P["rot"]}" stroke-width="1.1"/>')
                o.append(f'<path d="M{cx - 5},{cy - 5} L{cx + 5},{cy + 5} M{cx + 5},{cy - 5} L{cx - 5},{cy + 5}" stroke="{P["rot"]}" stroke-width="1.6" fill="none"/>')
                self._rotulo(o, n, f"{p}-g")
            else:
                cx, cy, r = n["cx"], n["cy"], n["w"] / 2
                if n["tipo"] == "inicio":
                    o.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{P["cx"]}" stroke="{P["rot"]}" stroke-width="1.3"/>')
                elif n["tipo"] == "fim":
                    o.append(f'<circle cx="{cx}" cy="{cy}" r="{r - 1.2}" fill="{P["cx"]}" stroke="{P["tx"]}" stroke-width="3.4"/>')
                elif n["tipo"] == "tempo":
                    o.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{P["cx"]}" stroke="{P["rot"]}" stroke-width="1.1"/>')
                    o.append(f'<circle cx="{cx}" cy="{cy}" r="{r - 3}" fill="none" stroke="{P["rot"]}" stroke-width="0.9"/>')
                    o.append(f'<path d="M{cx},{cy - 5.5} L{cx},{cy} L{cx + 4},{cy + 2.4}" fill="none" stroke="{P["rot"]}" stroke-width="1.1"/>')
                else:  # elo: continua em outra página
                    o.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{P["cx"]}" stroke="{P["rot"]}" stroke-width="1.1"/>')
                    o.append(f'<circle cx="{cx}" cy="{cy}" r="{r - 3}" fill="none" stroke="{P["rot"]}" stroke-width="0.9"/>')
                    o.append(f'<path d="M{cx - 5},{cy} L{cx + 4.5},{cy} M{cx + 1},{cy - 3.6} L{cx + 4.8},{cy} L{cx + 1},{cy + 3.6}" fill="none" stroke="{P["rot"]}" stroke-width="1.3"/>')
                self._rotulo(o, n, f"{p}-r")
        for x in self.extras:
            for k, l in enumerate(x["linhas"]):
                o.append(f'<text class="{p}-{x["cls"]}" x="{x["x"]}" y="{x["y"] + 11.5 * k}" style="text-anchor:{x["ancora"]}">{E(l)}</text>')
        for m in self.marcas:
            o.append(selo(m["n"], m["x"], m["y"], m["estado"], f"{p}-n"))
        o.append("</svg>")
        return "\n".join(o)

    RL = 12   # entrelinha dos rótulos soltos

    def _geom_rotulo(self, n):
        """[(linha, x, y, âncora)] do rótulo de um evento ou de uma decisão."""
        if not n.get("rotulo"):
            return []
        linhas, lado, RL, out = n["rotulo"].split("\n"), n["rot_lado"], self.RL, []
        for k, l in enumerate(linhas):
            sobe = RL * (len(linhas) - 1 - k)
            meio = RL * (k - (len(linhas) - 1) / 2)
            if lado == "t":
                x, y, a = n["cx"], n["y"] - 6 - sobe, "middle"
            elif lado == "b":
                x, y, a = n["cx"], n["y"] + n["h"] + 13 + RL * k, "middle"
            elif lado == "r":
                x, y, a = n["x"] + n["w"] + 6, n["cy"] + 3.5 + meio, "start"
            elif lado == "l":
                x, y, a = n["x"] - 6, n["cy"] + 3.5 + meio, "end"
            elif lado == "tr":
                x, y, a = n["cx"] + 8, n["y"] - 3 - sobe, "start"
            elif lado == "tl":
                x, y, a = n["cx"] - 8, n["y"] - 3 - sobe, "end"
            elif lado == "br":
                x, y, a = n["cx"] + 8, n["y"] + n["h"] + 10 + RL * k, "start"
            else:  # bl
                x, y, a = n["cx"] - 8, n["y"] + n["h"] + 10 + RL * k, "end"
            out.append((l, x, y, a))
        return out

    def _geom_rot_seta(self, s):
        if not s["rot"]:
            return None
        if s["rot_xy"]:
            rx, ry = s["rot_xy"]
        else:
            (xa, ya), (xb, yb) = s["pts"][0], s["pts"][1]
            rx, ry = (xa + 5, ya - 4) if abs(ya - yb) < 0.5 and xb > xa else (xa + 4, ya + (13 if yb > ya else -6))
        return (s["rot"], rx, ry, "start")

    def _caixa_texto(self, l, x, y, a, med, px):
        w = med.larg(l, px)
        x0 = x - w / 2 if a == "middle" else (x - w if a == "end" else x)
        return (x0, y - px * 0.78, x0 + w, y + px * 0.24)

    def _rotulo(self, o, n, cls):
        for l, x, y, a in self._geom_rotulo(n):
            o.append(f'<text class="{cls}" x="{x:.1f}" y="{y:.1f}" style="text-anchor:{a}">{E(l)}</text>')


ESTADOS = {"ponto": "PONTO", "ar": "NO AR", "montando": "MONTANDO", "planejado": "PLANEJADO", "fora": "FORA DO CONTRATO", "combinar": "A COMBINAR"}


def selo(numero, x, y, estado, cls=None, r=9.5):
    """Marcador numerado do ponto em que o sistema entra. A forma muda com o estado, além da cor:
    ar = disco cheio · montando = anel grosso · planejado = anel tracejado · fora = quadrado cinza ·
    combinar = quadrado cinza tracejado. cls=None: o número leva o estilo no próprio elemento (uso fora do diagrama)."""
    traco, cor = SINAL[estado]
    if estado in ("ar", "ponto"):
        # 29/11/2026: número e contorno no fundo da paleta (era #FFFFFF fixo: no preto com sinais mono, o disco
        # branco levava número branco e sumia). Nas paletas claras o fundo é #FFFFFF: nada muda.
        forma = f'<circle cx="{x}" cy="{y}" r="{r}" fill="{traco}" stroke="{P["fundo"]}" stroke-width="1.2"/>'
        cor = P["fundo"]
    elif estado == "montando":
        forma = f'<circle cx="{x}" cy="{y}" r="{r}" fill="{P["fundo"]}" stroke="{traco}" stroke-width="2.6"/>'
    elif estado == "planejado":
        forma = f'<circle cx="{x}" cy="{y}" r="{r}" fill="{P["fundo"]}" stroke="{traco}" stroke-width="1.3" stroke-dasharray="2.6 2.2"/>'
    elif estado == "fora":
        forma = f'<rect x="{x - r + 0.5}" y="{y - r + 0.5}" width="{2 * r - 1}" height="{2 * r - 1}" rx="2" fill="{P["fundo"]}" stroke="{traco}" stroke-width="1.4"/>'
    else:
        forma = f'<rect x="{x - r + 0.5}" y="{y - r + 0.5}" width="{2 * r - 1}" height="{2 * r - 1}" rx="2" fill="{P["fundo"]}" stroke="{traco}" stroke-width="1.3" stroke-dasharray="2.6 2.2"/>'
    attr = f'class="{cls}"' if cls else 'style="font-family:Inter;font-size:10.5px;font-weight:700;text-anchor:middle"'
    return forma + f'<text {attr} x="{x}" y="{y + 3.7}" fill="{cor}">{numero}</text>'
