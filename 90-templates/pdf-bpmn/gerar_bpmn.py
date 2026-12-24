"""
gerar_bpmn.py · MODELO 13 do CATALOGO-PDF: o MODELO BPMN, mapa da operação em raias

    python3 -X utf8 gerar_bpmn.py <pasta>/mapa.json                 -> HTML + PDF na pasta do JSON
    python3 -X utf8 gerar_bpmn.py <pasta>/mapa.json --so-html       -> só o HTML
    python3 -X utf8 gerar_bpmn.py <pasta>/mapa.json --png <pasta>   -> também grava cada página em PNG, para olhar

Nasceu do mapa BPMN de uma conta, aprovado pelo {{OPERADOR}}: o gerador, os diagramas e os marcadores
de lá viraram, aqui, um motor genérico que lê um JSON.

O que sai: elétrico claro A4 (modelo 3, paleta "marinho" do eletrico-claro.css) no texto; nas páginas deitadas
(.paisagem do eletrico.css), BPMN em raias horizontais (bpmn_raias.py) com os pontos numerados em que o sistema
entra, cada um com a forma e a cor do estado (no ar · montando · planejado · fora do contrato · a combinar).

O JSON é a fonte (formato no README.md desta pasta); o HTML é gerado e não se edita. Antes de imprimir, cada
diagrama passa por Diagrama.conferir(): erro = não gera. A impressão é do 90-templates/pdf-noturno/gerar_pdf.py,
que reprova Type3, fita cortada e página em branco. Defeito de desenho se corrige no bpmn_raias.py; defeito de
página, aqui. Nunca no HTML de um cliente.
"""
import html, io, json, re, shutil, subprocess, sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from bpmn_raias import Diagrama, P, SINAL, selo, ESTADOS, Medidor, usar_paleta, ESCURAS
from tela_sistema import Tela

NOTURNO = AQUI.parent / "pdf-noturno"
FONTES = NOTURNO / "fontes"
E = html.escape
COR_ESTADO = {e: SINAL[e][1] for e in SINAL}
# 29/11/2026: o nome do estado na faixa sob o mapa e na tabela dos pontos segue o legenda_estados do JSON (antes só a
# legenda mudava: um mapa dizia um nome na legenda e outro, "FORA DO CONTRATO", embaixo do desenho)
NOME_ESTADO = dict(ESTADOS)
CLS_ESTADO = {"ponto": "e-ponto", "ar": "e-ar", "montando": "e-montando", "planejado": "e-planejado", "fora": "e-fora", "combinar": "e-combinar"}

# estilo do gerador (como o ESTILO do modelo 10): só o que a tabela dos pontos e as telas precisam.
# 29/11/2026: virou função. Montado na importação, levava a cor dos estados de antes do "sinais": "mono"
# (a coluna de estado das tabelas saía colorida num documento pedido em preto e branco).
def estilo():
    return "\n".join(f"  .estado.{c} {{ color: {COR_ESTADO[e]}; }}" for e, c in CLS_ESTADO.items()) + ESTILO_FIXO


ESTILO_FIXO = """
  .pontos td { font-size: 7.3pt; line-height: 1.36; padding: 2mm 2.4mm 2mm 0; }
  .pontos td:first-child { padding-left: 0; }
  .pontos .onde { display: table; width: 100%; }
  .pontos .onde .s { display: table-cell; width: 8mm; vertical-align: top; }
  .pontos .onde .t { display: table-cell; vertical-align: top; }
  .pontos .det { color: var(--fraco); font-size: 6.6pt; line-height: 1.34; display: block; margin-top: 0.8mm; }
  .pontos tr { break-inside: avoid; }
  .grupos td { font-size: 7.6pt; }
  .passo .txt { font-size: 8.4pt; line-height: 1.42; }
  .passo .txt span { color: var(--fraco); }
  .destaque, .nota, .numeros { break-inside: avoid; }
  /* 25/11/2026: todas as páginas do mesmo tamanho, no da deitada. Capa e texto saem em A4 paisagem
     como os mapas; a capa se mede por --pag-a (eletrico.css). */
  :root { --pag-l: 297mm; --pag-a: 210mm; }
  @page { size: A4 landscape; margin: 11mm 16mm 12mm 16mm; }
  /* o @page geral acima vem depois do @page capa do eletrico.css; repete-se aqui a margem zero da capa */
  @page capa { size: A4 landscape; margin: 0; @bottom-left { content: ""; } @bottom-right { content: ""; } }
  /* 29/11/2026: SVG em bloco. Inline, dois desenhos seguidos (mapa em uma linha + legenda) viravam duas linhas
     do mesmo parágrafo, e órfãs/viúvas os seguravam juntos: a cabeça da página ficava sozinha e reprovava por rala. */
  svg.fluxo { display: block; }
  /* 29/11/2026: na folha deitada o título tinha 1 mm de folga; a cedilha (PUBLICAÇÃO) descia sobre a linha do sub */
  .paisagem h1 { margin-bottom: 2.4mm; }
  /* 29/11/2026: o bloco numeros com quatro colunas espremia a última (as células têm 33% no noturno.css) */
  .numeros { table-layout: fixed; }
  .numeros .col { width: auto; }
  /* 29/11/2026: ilustração de tela de sistema (tela_sistema.py). Antes × depois: duas telas lado a lado. */
  svg.tela { display: block; width: 100%; height: auto; }
  .telas { display: table; width: 100%; table-layout: fixed; margin: 1mm 0 2mm 0; break-inside: avoid; }
  .telas .lado { display: table-cell; width: 50%; vertical-align: top; }
  .telas .lado:first-child { padding-right: 4mm; }
  .telas .lado + .lado { padding-left: 4mm; }
  .lado-rot { font-family: "Montserrat"; font-weight: 700; font-size: 6.6pt; letter-spacing: 2.4pt; text-transform: uppercase;
    color: var(--branco); margin-bottom: 1.8mm; }
  .lado-rot span { color: var(--fraco); letter-spacing: 1.2pt; }
  .lado-leg { font-size: 7.8pt; line-height: 1.42; color: var(--texto); margin-top: 2.2mm; }
  .tela-so { break-inside: avoid; margin: 1mm 0 2mm 0; }
"""


def falha(msg):
    sys.exit(f"mapa.json: {msg}")


# ---------- coordenadas: número ou referência a um nó já declarado ("no.cx+5") ----------
REF = re.compile(r"^([A-Za-z_][\w-]*)\.(x|y|cx|cy|w|h|dir|base)\s*([+-]\s*\d+(?:\.\d+)?)?$")


def coord(d, v):
    if isinstance(v, (int, float)):
        return v
    m = REF.match(str(v).strip())
    if not m:
        falha(f"coordenada inválida {v!r}: use número ou 'no.campo±n' (campo: x y cx cy w h dir base)")
    nid, campo, desl = m.groups()
    if nid not in d.nos:
        falha(f"coordenada {v!r}: o nó {nid!r} não existe neste diagrama")
    n = d.nos[nid]
    base = {"dir": n["x"] + n["w"], "base": n["y"] + n["h"]}.get(campo, n.get(campo))
    return base + (float(desl.replace(" ", "")) if desl else 0)


# 02/12/2026 · MODO LEITOR ("modo": "leitor" no JSON): para quem não lê BPMN (dono, prospect). Hoje e depois no mesmo
# desenho, as mesmas raias duas vezes (grupo HOJE em cima, grupo do depois embaixo); no máximo duas raias por grupo;
# raia de gente com caixa cheia; nenhum losango, relógio, elo, caixa tracejada nem seta tracejada; ponto de forma única
# (estado "ponto"); sem legenda, sem faixa de pontos sob o mapa e sem página de pontos. O modelo recusa o que foge disso.
LEITOR_VETA_NO = {"decisao": "losango", "tempo": "relógio", "elo": "elo de continuação"}


def montar_diagrama(dg, pontos, leitor=False):
    raias = [tuple(r[:4]) for r in dg["raias"]]
    if leitor:
        por_grupo = {}
        for r in dg["raias"]:
            g = (r[3] if len(r) > 3 else None) or {}
            if not g.get("grupo"):
                falha(f"mapa {dg['id']} (modo leitor): a raia {r[0]!r} não tem grupo (HOJE / o depois)")
            por_grupo[g["grupo"]] = por_grupo.get(g["grupo"], 0) + 1
        for g, k in por_grupo.items():
            if k > 2:
                falha(f"mapa {dg['id']} (modo leitor): o grupo {g!r} tem {k} raias; no máximo duas (gente e a IA)")
    # 29/11/2026: "faixas" = rótulo por grupo de colunas no topo do mapa ([[título, x_ini, x_fim]]): a divisão do dono
    # (atração · conversão · manter · financeiro). Abre 22 de altura acima das raias.
    faixas = dg.get("faixas", [])
    d = Diagrama(dg.get("prefixo", dg["id"].lower()), dg.get("largura", 1360), raias, FONTES, x0=dg.get("faixa_raia", 30),
                 topo=22 if faixas else 0)
    caixa = dg.get("caixa", 132)
    for n in dg["nos"]:
        t, nid = n.get("tipo", "tarefa"), n["id"]
        if t == "tarefa":
            d.tarefa(nid, n["raia"], n["x"], n["titulo"], n.get("sub", ""), w=n.get("w", caixa), dy=n.get("dy", 0),
                     sem_registro=n.get("tracejada", False))
        elif t == "decisao":
            d.decisao(nid, n["raia"], n["x"], n.get("rotulo", ""), dy=n.get("dy", 0), rot_lado=n.get("rot_lado", "t"))
        elif leitor and t in LEITOR_VETA_NO:
            falha(f"nó {nid} (modo leitor): {LEITOR_VETA_NO[t]} pede legenda; vira texto da caixa ou sai")
        elif t == "nota":
            d.nota(nid, n["raia"], coord(d, n["x"]), coord(d, n["x2"]), n["texto"], dy=n.get("dy", 0))
        elif t in ("inicio", "fim", "elo", "tempo"):
            d.evento(nid, n["raia"], n["x"], t, n.get("rotulo", ""), dy=n.get("dy", 0), rot_lado=n.get("rot_lado", "b"))
        else:
            falha(f"nó {nid}: tipo {t!r} (tarefa · decisao · inicio · fim · elo · tempo · nota)")
        if leitor and n.get("tracejada"):
            falha(f"nó {nid} (modo leitor): caixa tracejada pede legenda")
    for s in dg.get("setas", []):
        for k in ("de", "para"):
            if s[k] not in d.nos:
                falha(f"seta {s.get('de')}->{s.get('para')}: o nó {s[k]!r} não existe no mapa {dg['id']}")
        if leitor and s.get("msg"):
            falha(f"seta {s['de']}->{s['para']} (modo leitor): seta tracejada pede legenda; toda seta é contínua")
        via = [(coord(d, a), coord(d, b)) for a, b in s["via"]] if s.get("via") else None
        rxy = (coord(d, s["rot_xy"][0]), coord(d, s["rot_xy"][1])) if s.get("rot_xy") else None
        d.seta(s["de"], s["para"], saida=s.get("saida", "r"), entrada=s.get("entrada", "l"), via=via,
               rot=s.get("rot", ""), rot_xy=rxy, msg=s.get("msg", False), ds=s.get("ds", 0), de_=s.get("de_", 0))
    for m in pontos:
        if m["mapa"] != dg["id"]:
            continue
        if m["no"] not in d.nos:
            falha(f"ponto {m['n']}: o nó {m['no']!r} não existe no mapa {dg['id']}")
        d.marcador(m["n"], m["no"], m["estado"], m.get("canto", "tr"))
    for f in faixas:
        d.faixa(f[0], coord(d, f[1]), coord(d, f[2]))
    return d


def contagem(cfg, diagramas):
    """Quantas tarefas o mapa tem, quantas são tracejadas e em quantas o dono é quem faz."""
    fora, raia_dono, pref = set(cfg.get("fora", [])), cfg.get("dono_raia"), cfg.get("dono_prefixo")
    total = sem = dono = 0
    for d in diagramas:
        for n in d.nos.values():
            if n["t"] != "tarefa" or n["raia"] in fora:
                continue
            total += 1
            sem += bool(n["sem"])
            dono += n["raia"] == raia_dono or bool(pref and any(l.startswith(pref) for l in n["ls"]))
    return total, sem, dono


def selo_svg(n, estado, mm=6.4):
    return (f'<svg width="{mm}mm" height="{mm}mm" viewBox="-12 -12 24 24" xmlns="http://www.w3.org/2000/svg">'
            + selo(n, 0, 0, estado) + "</svg>")


# ---------- o mapa inteiro em uma linha ----------
# 29/11/2026: 19 px encostava os anéis grossos ("montando") de quatro selos seguidos
PASSO_SELO = 21


def svg_macro(mac, med6, estado):
    linha = mac["linha"]
    etapas = [e for g in linha for e in g["etapas"]]
    apoio = mac.get("apoio")
    n, g, x0, y0, h, util = len(etapas), 12, 2, 30, 44, 692
    w = (util - (n - 1) * g) / n
    # 29/11/2026: etapa cujo texto, selos ou título de grupo não cabem na largura igual ganha a largura que pede;
    # as outras dividem o resto por igual (enchimento por nível). Tudo cabendo, as larguras seguem iguais.
    mc = Medidor(FONTES / "montserrat-700.woff2")
    pede = [max(med6.larg(e[0], 9.6) + 8, med6.larg(e[1], 9.6) + 8, PASSO_SELO * len(e[2]) + 4) for e in etapas]
    i0 = 0
    for grupo in linha:
        k = len(grupo["etapas"])
        tit = grupo["titulo"].upper()
        falta = mc.larg(tit, 7.4) + 1.8 * len(tit) + 4 - (sum(pede[i0:i0 + k]) + (k - 1) * g)
        if falta > 0:
            for j in range(i0, i0 + k):
                pede[j] += falta / k
        i0 += k
    ws = [w] * n
    if max(pede) > w:
        livre_ = util - (n - 1) * g
        if sum(pede) > livre_:
            falha(f"mapa em uma linha: as {n} etapas pedem {sum(pede):.0f} px e cabem {livre_:.0f}; encurte ou tire uma etapa")
        nivel = w
        for _ in range(60):   # o nível t que faz sum(max(pede, t)) = livre_
            nivel += (livre_ - sum(max(p, nivel) for p in pede)) / max(1, sum(1 for p in pede if p <= nivel))
        ws = [max(p, nivel) for p in pede]
    xs_et = [x0 + sum(ws[:i]) + i * g for i in range(n)]
    alto = 236 if apoio else 124
    # 25/11/2026: nota longa saía cortada nas duas pontas (uma linha só, centrada). Quebra pela largura medida.
    nota_l = []
    if mac.get("nota"):
        m4 = Medidor(FONTES / "inter-400.woff2")
        for pal in mac["nota"].split():
            if nota_l and m4.larg(nota_l[-1] + " " + pal, 8.6) <= 680:
                nota_l[-1] += " " + pal
            else:
                nota_l.append(pal)
        alto += 12 * (len(nota_l) - 1)
    o = [f'<svg class="fluxo" viewBox="0 0 700 {alto}" xmlns="http://www.w3.org/2000/svg">', f"""<style>
  .m-bx {{ fill:{P['cx']}; stroke:{P['cx_b']}; stroke-width:1; }}
  .m-bxd {{ fill:{P['sem']}; stroke:{P['linha']}; stroke-width:1; }}
  .m-t {{ font-family:Inter; font-size:9.6px; font-weight:600; fill:{P['tx']}; text-anchor:middle; }}
  .m-c {{ font-family:Montserrat; font-size:7.4px; font-weight:700; letter-spacing:1.8px; fill:{P['cab']}; }}
  .m-s {{ font-family:Inter; font-size:8.6px; fill:{P['txs']}; text-anchor:middle; }}
  .m-ln {{ stroke:{P['seta']}; stroke-width:1.2; fill:none; }}
</style>
<defs><marker id="m-ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0.8 L10,5 L0,9.2 z" fill="{P['seta']}"/></marker></defs>"""]
    i0 = 0
    for grupo in linha:
        k = len(grupo["etapas"])
        xa, xb = xs_et[i0], xs_et[i0 + k - 1] + ws[i0 + k - 1]
        o.append(f'<text class="m-c" x="{xa:.1f}" y="12">{E(grupo["titulo"].upper())}</text>')
        o.append(f'<line x1="{xa:.1f}" y1="18" x2="{xb:.1f}" y2="18" stroke="{P["linha"]}"/>')
        i0 += k
    for i, et in enumerate(etapas):
        x, w = xs_et[i], ws[i]
        l1, l2, ms = et[0], et[1], et[2]
        for l in (l1, l2):
            if med6.larg(l, 9.6) > w - 6:
                falha(f"mapa em uma linha: {l!r} não cabe na caixa ({w:.0f} px); encurte ou tire uma etapa")
        o.append(f'<rect class="m-bx" x="{x:.1f}" y="{y0}" width="{w:.1f}" height="{h}" rx="6"/>')
        o.append(f'<text class="m-t" x="{x + w / 2:.1f}" y="{y0 + 19}">{E(l1)}</text><text class="m-t" x="{x + w / 2:.1f}" y="{y0 + 31}">{E(l2)}</text>')
        if i < n - 1:
            o.append(f'<path class="m-ln" marker-end="url(#m-ar)" d="M{x + w:.1f},{y0 + h / 2} L{x + w + g - 1:.1f},{y0 + h / 2}"/>')
        for k, p in enumerate(ms):
            sx = x + w / 2 + (k - (len(ms) - 1) / 2) * PASSO_SELO
            o.append(f'<g transform="translate({sx:.1f},{y0 + h + 15}) scale(0.82)">{selo(p, 0, 0, estado[p])}</g>')
    if apoio:
        ya, itens = 136, apoio["itens"]
        o.append(f'<text class="m-c" x="{x0}" y="{ya - 10}">{E(apoio["titulo"].upper())}</text>')
        o.append(f'<line x1="{x0}" y1="{ya - 4}" x2="{x0 + util}" y2="{ya - 4}" stroke="{P["linha"]}"/>')
        wa = (util - (len(itens) - 1) * g) / len(itens)
        for i, (l, ms) in enumerate(itens):
            x = x0 + i * (wa + g)
            if med6.larg(l, 9.6) > wa - 6:
                falha(f"mapa em uma linha: {l!r} não cabe na caixa do apoio")
            o.append(f'<rect class="m-bxd" x="{x:.1f}" y="{ya + 6}" width="{wa:.1f}" height="34" rx="6"/>')
            o.append(f'<text class="m-t" x="{x + wa / 2:.1f}" y="{ya + 27}">{E(l)}</text>')
            for k, p in enumerate(ms):
                sx = x + wa / 2 + (k - (len(ms) - 1) / 2) * PASSO_SELO
                o.append(f'<g transform="translate({sx:.1f},{ya + 55}) scale(0.82)">{selo(p, 0, 0, estado[p])}</g>')
    for k, l in enumerate(nota_l):
        o.append(f'<text class="m-s" x="350" y="{alto - 10 - 12 * (len(nota_l) - 1 - k)}">{E(l)}</text>')
    o.append("</svg>")
    return "\n".join(o)


def svg_legenda(titulo_sistema, legenda_estados=None, usados=None):
    o = ['<svg class="fluxo" viewBox="0 0 700 212" xmlns="http://www.w3.org/2000/svg">', f"""<style>
  .l-t {{ font-family:Inter; font-size:10px; font-weight:600; fill:{P['tx']}; }}
  .l-s {{ font-family:Inter; font-size:9px; fill:{P['txs']}; }}
  .l-c {{ font-family:Montserrat; font-size:7.4px; font-weight:700; letter-spacing:1.8px; fill:{P['cab']}; }}
  .l-b {{ font-family:Inter; font-size:9.6px; font-weight:600; fill:{P['tx']}; text-anchor:middle; }}
</style>
<defs><marker id="l-ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0.8 L10,5 L0,9.2 z" fill="{P['seta']}"/></marker>
<marker id="l-ar2" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0.8 L10,5 L0,9.2 z" fill="{P['msg']}"/></marker></defs>"""]
    o.append(f'<rect x="0.5" y="0.5" width="699" height="211" rx="6" fill="none" stroke="{P["borda"]}"/>')
    o.append(f'<line x1="226" y1="10" x2="226" y2="202" stroke="{P["borda"]}"/><line x1="488" y1="10" x2="488" y2="202" stroke="{P["borda"]}"/>')
    # coluna 1: eventos e raia
    o.append('<text class="l-c" x="14" y="20">ONDE COMEÇA E ONDE ACABA</text>')
    linhas = [("inicio", "Início", "o que dispara o processo"), ("fim", "Fim", "onde ele termina"),
              ("elo", "Continua", "segue em outro mapa"), ("tempo", "Hora marcada", "começa pelo relógio")]
    for i, (tipo, t, s) in enumerate(linhas):
        cy = 44 + i * 34
        cx, r = 28, 11
        if tipo == "inicio":
            o.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{P["cx"]}" stroke="{P["rot"]}" stroke-width="1.3"/>')
        elif tipo == "fim":
            o.append(f'<circle cx="{cx}" cy="{cy}" r="{r - 1.2}" fill="{P["cx"]}" stroke="{P["tx"]}" stroke-width="3.4"/>')
        elif tipo == "elo":
            o.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{P["cx"]}" stroke="{P["rot"]}" stroke-width="1.1"/><circle cx="{cx}" cy="{cy}" r="{r - 3}" fill="none" stroke="{P["rot"]}" stroke-width="0.9"/>')
            o.append(f'<path d="M{cx - 5},{cy} L{cx + 4.5},{cy} M{cx + 1},{cy - 3.6} L{cx + 4.8},{cy} L{cx + 1},{cy + 3.6}" fill="none" stroke="{P["rot"]}" stroke-width="1.3"/>')
        else:
            o.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{P["cx"]}" stroke="{P["rot"]}" stroke-width="1.1"/><circle cx="{cx}" cy="{cy}" r="{r - 3}" fill="none" stroke="{P["rot"]}" stroke-width="0.9"/>')
            o.append(f'<path d="M{cx},{cy - 5.5} L{cx},{cy} L{cx + 4},{cy + 2.4}" fill="none" stroke="{P["rot"]}" stroke-width="1.1"/>')
        o.append(f'<text class="l-t" x="50" y="{cy - 1}">{t}</text><text class="l-s" x="50" y="{cy + 11}">{s}</text>')
    o.append('<text class="l-s" x="14" y="190">Cada faixa horizontal (raia) é de quem faz:</text>')
    o.append('<text class="l-s" x="14" y="202">a caixa está na raia de quem executa.</text>')
    # coluna 2: tarefas, decisão, setas
    o.append('<text class="l-c" x="246" y="20">O QUE SE FAZ</text>')
    o.append(f'<rect x="246" y="30" width="92" height="30" rx="7" fill="{P["cx"]}" stroke="{P["cx_b"]}" stroke-width="1.1"/><text class="l-b" x="292" y="49">Tarefa</text>')
    o.append('<text class="l-t" x="348" y="42">Linha cheia</text><text class="l-s" x="348" y="54">é feita ou fica registrada</text>')
    o.append(f'<rect x="246" y="70" width="92" height="30" rx="7" fill="{P["sem"]}" stroke="{P["sem_b"]}" stroke-width="1.1" stroke-dasharray="4 3"/><text class="l-b" x="292" y="89">Tarefa</text>')
    o.append('<text class="l-t" x="348" y="82">Tracejada</text><text class="l-s" x="348" y="94">na conversa, papel ou cabeça</text>')
    cx, cy, r = 292, 128, 16
    o.append(f'<polygon points="{cx},{cy - r} {cx + r},{cy} {cx},{cy + r} {cx - r},{cy}" fill="{P["cx"]}" stroke="{P["rot"]}" stroke-width="1.1"/>')
    o.append(f'<path d="M{cx - 4.5},{cy - 4.5} L{cx + 4.5},{cy + 4.5} M{cx + 4.5},{cy - 4.5} L{cx - 4.5},{cy + 4.5}" stroke="{P["rot"]}" stroke-width="1.5" fill="none"/>')
    o.append('<text class="l-t" x="348" y="124">Decisão</text><text class="l-s" x="348" y="136">um caminho ou o outro</text>')
    o.append(f'<line x1="250" y1="164" x2="334" y2="164" stroke="{P["seta"]}" stroke-width="1.25" marker-end="url(#l-ar)"/>')
    o.append('<text class="l-t" x="348" y="161">Seta cheia</text><text class="l-s" x="348" y="173">a ordem das etapas</text>')
    o.append(f'<line x1="250" y1="192" x2="334" y2="192" stroke="{P["msg"]}" stroke-width="1.25" stroke-dasharray="4 3" marker-end="url(#l-ar2)"/>')
    o.append('<text class="l-t" x="348" y="189">Seta tracejada</text><text class="l-s" x="348" y="201">vai por mensagem</text>')
    # coluna 3: marcadores
    # 25/11/2026: título longo ("Onde o agente e o sistema entram") vazava da caixa (coluna de 184 px).
    # Mede com a própria fonte; passou da coluna, aperta só o espaçamento entre letras até caber.
    tit = titulo_sistema.upper()
    larg = Medidor(FONTES / "montserrat-700.woff2").larg(tit, 7.4) + 1.8 * len(tit)
    aperto = ' textLength="184" lengthAdjust="spacing"' if larg > 184 else ""
    o.append(f'<text class="l-c" x="502" y="20"{aperto}>{E(tit)}</text>')
    est = [("ar", "No ar", "funciona hoje, com dado real"), ("montando", "Montando", "a peça existe, falta o dado"),
           ("planejado", "Planejado", "tem lugar e fase, não foi feito"), ("fora", "Fora do contrato", "se entrar, é à parte"),
           ("combinar", "A combinar", "pedido novo, ainda sem escopo")]
    # 25/11/2026: legenda_estados do JSON sobrescreve o rótulo de um estado ({"combinar": ["A combinar", "depende de escolha ou acesso"]});
    # sem o campo, vale o texto acima. A cor e a forma do selo não mudam.
    m4 = Medidor(FONTES / "inter-400.woff2")
    for k, (e, t, s) in enumerate(est):
        if legenda_estados and e in legenda_estados:
            t, s = legenda_estados[e]
            est[k] = (e, t, s)
    # 29/11/2026: a legenda mostra só os estados que o documento usa (um mapa pode usar três de cinco);
    # documento sem pontos mostra os cinco
    if usados:
        est = [x for x in est if x[0] in usados]
    # 29/11/2026: descrição longa quebra em linhas pela largura medida (era uma linha só, e o texto do plano não cabia);
    # a linha seguinte desce o que a quebra pedir. Passou do quadro da legenda: erro.
    cy = 42
    for e, t, s in est:
        ls = []
        for pal in s.split():
            if ls and m4.larg(ls[-1] + " " + pal, 9) <= 158:
                ls[-1] += " " + pal
            else:
                ls.append(pal)
        if any(m4.larg(l, 9) > 158 for l in ls):
            falha(f"legenda_estados[{e!r}]: uma palavra de {s!r} não cabe na coluna da legenda")
        o.append(selo("n", 516, cy, e))
        o.append(f'<text class="l-t" x="536" y="{cy - 1}">{E(t)}</text>')
        for k, l in enumerate(ls):
            o.append(f'<text class="l-s" x="536" y="{cy + 11 + 11 * k}">{E(l)}</text>')
        cy += 34 + 11 * (len(ls) - 1)
    if cy - 34 + 11 > 206:
        falha("legenda: os estados não cabem no quadro (descrições longas demais)")
    o.append("</svg>")
    return "\n".join(o)


def faixa(prefixo, itens, med6, L):
    """Sob cada diagrama: os pontos daquele mapa, com nome curto e estado."""
    col = 4
    lw = L / col
    linhas = (len(itens) + col - 1) // col
    H = 12 + linhas * 36
    o = [f'<svg class="fluxo" viewBox="0 0 {L} {H}" xmlns="http://www.w3.org/2000/svg">', f"""<style>
  .{prefixo}f-t {{ font-family:Inter; font-size:12px; font-weight:600; fill:{P['tx']}; }}
  .{prefixo}f-e {{ font-family:Montserrat; font-size:8px; font-weight:700; letter-spacing:1.4px; }}
</style>"""]
    for i, m in enumerate(itens):
        x, y = (i % col) * lw + 12, 26 + (i // col) * 36
        if med6.larg(m["nome"], 12) > lw - 44:
            falha(f"ponto {m['n']}: o nome curto {m['nome']!r} não cabe na faixa sob o diagrama")
        o.append(selo(m["n"], x, y - 2, m["estado"]))
        o.append(f'<text class="{prefixo}f-t" x="{x + 18}" y="{y - 3}">{E(m["nome"])}</text>')
        o.append(f'<text class="{prefixo}f-e" x="{x + 18}" y="{y + 10}" fill="{COR_ESTADO[m["estado"]]}">{E(NOME_ESTADO[m["estado"]])}</text>')
    o.append("</svg>")
    return "\n".join(o)


def tabela_pontos(itens, colunas, larguras=("25%", "27%", "20%", "")):
    # 29/11/2026: larguras pelo JSON (pontos_larguras); detalhe longo na primeira coluna empurrava uma linha sozinha para a folha seguinte
    th = "".join(f'<th style="width:{w}">{c}</th>' if w else f"<th>{c}</th>" for c, w in zip(colunas, larguras))
    o = ['<table class="pontos">', f"<tr>{th}</tr>"]
    for m in itens:
        o.append(f'<tr><td><div class="onde"><div class="s">{selo_svg(m["n"], m["estado"])}</div><div class="t"><strong>{m["onde"]}</strong><br>'
                 f'<span class="estado {CLS_ESTADO[m["estado"]]}">{E(NOME_ESTADO[m["estado"]])}</span><span class="det">{m.get("detalhe", "")}</span></div></div></td>'
                 f'<td>{m["como"]}</td><td>{m["pra_que"]}</td><td>{m["porque"]}</td></tr>')
    o.append("</table>")
    return "\n".join(o)


# 02/12/2026: "{ponto:N}" numa célula de tabela vira o selo do ponto N, na forma do mapa (a lista dos pontos do modo
# leitor liga a tabela aos desenhos pela mesma forma)
PONTO_CEL = re.compile(r"\{ponto:(\d+)\}")


def ponto_na_celula(c, ctx):
    def troca(m):
        n = int(m.group(1))
        if n not in ctx["estado"]:
            falha(f"tabela: {{ponto:{n}}} não existe na lista de pontos")
        return selo_svg(n, ctx["estado"][n], mm=4.6)
    return PONTO_CEL.sub(troca, str(c))


# ---------- blocos das páginas de texto (aceitam HTML curto: <strong>, <em>, <br>) ----------
def bloco(b, ctx):
    if "h2" in b:
        return f'<h2>{b["h2"]}</h2>'
    if "p" in b:
        return f'<p>{b["p"]}</p>'
    if "nota" in b:
        return f'<div class="nota">{b["nota"]}</div>'
    if "destaque" in b:
        d = b["destaque"]
        return f'<div class="destaque">\n  <span class="lead">{d["lead"]}</span>\n  <p>{d["texto"]}</p>\n</div>'
    if "tabela" in b:
        t = b["tabela"]
        cls = f' class="{t["classe"]}"' if t.get("classe") else ""
        cab = "".join(f'<th style="width:{w}">{c}</th>' if w else f"<th>{c}</th>" for c, w in t["colunas"])
        lin = "\n".join("  <tr>" + "".join(f"<td>{ponto_na_celula(c, ctx)}</td>" for c in l) + "</tr>" for l in t["linhas"])
        return f"<table{cls}>\n  <tr>{cab}</tr>\n{lin}\n</table>"
    if "passos" in b:
        o = []
        for i, p in enumerate(b["passos"], 1):
            q = f' <span>· {p["quando"]}</span>' if p.get("quando") else ""
            o.append(f'<div class="passo"><div class="num">{i}</div><div class="txt"><strong>{p["titulo"]}{q}</strong>{p.get("texto", "")}</div></div>')
        return "\n".join(o)
    if "numeros" in b:
        # três colunas do .numeros do noturno.css: [[número, legenda], ...] (15/11/2026: o mapa que estima dinheiro)
        cols = "".join(f'<div class="col"><span class="n">{n}</span><span class="lbl">{l}</span></div>' for n, l in b["numeros"])
        return f'<div class="numeros">{cols}</div>'
    if "macro" in b:
        return svg_macro(b["macro"], ctx["med6"], ctx["estado"])
    if "legenda" in b:
        return svg_legenda(ctx["titulo_sistema"], ctx.get("legenda_estados"), ctx.get("usados"))
    if "tela" in b:
        # 29/11/2026: uma tela só, na largura da página ({"tela": {"id": "depois", "legenda": "..."}} ou {"tela": "depois"})
        t = b["tela"] if isinstance(b["tela"], dict) else {"id": b["tela"]}
        leg = f'<p class="lado-leg">{t["legenda"]}</p>' if t.get("legenda") else ""
        return f'<div class="tela-so">{ctx["tela"](t["id"], "inteira").svg()}{leg}</div>'
    falha(f"bloco desconhecido: {list(b)} (h2 · p · nota · destaque · tabela · passos · numeros · macro · legenda · tela)")


def lado(rotulo, t, tela):
    """Um lado da página antes × depois: rótulo, a tela, a legenda."""
    rot = rotulo + (f' <span>· {t["rotulo"]}</span>' if t.get("rotulo") else "")
    leg = f'<p class="lado-leg">{t["legenda"]}</p>' if t.get("legenda") else ""
    return f'<div class="lado"><div class="lado-rot">{rot}</div>{tela.svg()}{leg}</div>'


def cabeca(num, pg):
    dest = f' <span>{pg["destaque"]}</span>' if pg.get("destaque") else ""
    sub = f'\n<p class="sub">{pg["sub"]}</p>' if pg.get("sub") else ""
    return f'<div class="rotulo">{num:02d} · {pg["rotulo"]}</div>\n<h1>{pg["titulo"]}{dest}</h1>{sub}'


def kicker(k):
    if isinstance(k, str):
        return k
    return " &nbsp; · &nbsp; ".join(" ".join("&nbsp;" if c == " " else E(c) for c in parte.upper()) for parte in k)


def montar(cfg):
    usar_paleta(cfg.get("paleta", "marinho"))
    # "sinais": "mono" pinta os cinco estados na tinta; a forma do selo os distingue.
    # 29/11/2026: paleta escura (preto) liga o mono sozinho: verde, âmbar e vermelho de sinal não têm contraste no preto.
    if cfg.get("sinais") == "mono" or cfg.get("paleta") in ESCURAS:
        for e in SINAL:
            SINAL[e] = (P["tx"], P["tx"])
            COR_ESTADO[e] = P["tx"]
    for e, (t, _) in (cfg.get("legenda_estados") or {}).items():
        NOME_ESTADO[e] = t.upper()
    med6 = Medidor(FONTES / "inter-600.woff2")
    pontos = cfg.get("pontos", [])
    leitor = cfg.get("modo") == "leitor"
    if cfg.get("modo") not in (None, "completo", "leitor"):
        falha(f"modo {cfg['modo']!r} (completo · leitor)")
    if leitor:
        for m in pontos:
            if m["estado"] != "ponto":
                falha(f"ponto {m['n']} (modo leitor): estado {m['estado']!r}; no modo leitor todo ponto é \"ponto\" (forma única, sem legenda)")
        for i, pg in enumerate(cfg["paginas"], 1):
            if pg.get("tipo") == "pontos":
                falha(f"página {i} (modo leitor): não há página de pontos; os pontos viram uma tabela simples numa página de texto")
            if any("legenda" in b for b in pg.get("blocos", [])):
                falha(f"página {i} (modo leitor): bloco 'legenda' não entra; folha que precisa de legenda não se lê")
    estado = {m["n"]: m["estado"] for m in pontos}
    for m in pontos:
        if m["estado"] not in SINAL:
            falha(f"ponto {m['n']}: estado {m['estado']!r} (ponto · ar · montando · planejado · fora · combinar)")
    diag, ruim = {}, False
    for dg in cfg["diagramas"]:
        d = montar_diagrama(dg, pontos, leitor)
        er, cruz = d.conferir()
        print(f"mapa {dg['id']}: {len(d.nos)} nós, {len(d.setas)} setas, {cruz} cruzamento(s) de seta, {len(er)} erro(s)")
        for e in er:
            print("   -", e); ruim = True
        diag[dg["id"]] = d
    if ruim:
        sys.exit("diagrama reprovado na conferência: corrigir no mapa.json (posição, texto ou rota da seta)")
    for m in pontos:
        if m["mapa"] not in diag:
            falha(f"ponto {m['n']}: o mapa {m['mapa']!r} não existe")
    total, sem, dono = contagem(cfg.get("contagem", {}), diag.values())
    cont = {e: sum(1 for m in pontos if m["estado"] == e) for e in ESTADOS}
    print(f"tarefas: {total} · tracejadas: {sem} · com o dono: {dono} · pontos: {cont}")
    troca = {"{tarefas}": str(total), "{tracejadas}": str(sem), "{dono}": str(dono), "{pontos}": str(len(pontos)),
             "{estado_em}": cfg.get("estado_em", "")}

    def sub(texto):
        for k, v in troca.items():
            texto = texto.replace(k, v)
        return texto

    # telas (29/11/2026): cada uma é desenhada e conferida na largura em que a página a usa; erro = não gera
    telas_cfg, telas, ruins = cfg.get("telas", {}), {}, []

    def tela(tid, largura):
        if tid not in telas_cfg:
            falha(f"tela {tid!r} não existe no bloco 'telas' ({', '.join(telas_cfg) or 'vazio'})")
        if (tid, largura) not in telas:
            t = Tela(tid, telas_cfg[tid], FONTES, largura, estados=estado, leitor=leitor)
            er = t.conferir()
            print(f"tela {tid} ({largura}): {len(telas_cfg[tid].get('paineis', []))} painel(éis), altura {t.H:.0f}, {len(er)} erro(s)")
            for e in er:
                print("   -", e)
            ruins.extend(er)
            telas[(tid, largura)] = t
        return telas[(tid, largura)]

    ctx = dict(med6=med6, estado=estado, titulo_sistema=cfg.get("legenda_sistema", "Onde o sistema entra"),
               legenda_estados=cfg.get("legenda_estados"), tela=tela, usados={m["estado"] for m in pontos})
    colunas = [sub(c) for c in cfg.get("pontos_colunas", ["Onde · estado em {estado_em}", "Como o sistema entra", "Pra quê", "Por quê"])]
    corpo, anterior = [], None
    for i, pg in enumerate(cfg["paginas"], 1):
        tipo = pg.get("tipo", "texto")
        if tipo == "mapa":
            # 29/11/2026: o mapa ocupa a folha deitada inteira; bloco aqui sumia calado. Agora falha: o texto vai no sub ou numa página de texto
            if pg.get("blocos"):
                falha(f"página {i} (mapa): página de mapa não leva 'blocos'; ponha o texto no 'sub' ou numa página de texto ao lado")
            d = diag.get(pg["diagrama"]) or falha(f"página {i}: o diagrama {pg['diagrama']!r} não existe")
            itens = [m for m in pontos if m["mapa"] == pg["diagrama"]]
            # 02/12/2026: no modo leitor (ou com "faixa_pontos": false na página) o mapa sai sem a faixa de pontos embaixo
            fx = faixa(d.p, itens, med6, d.W) if itens and not leitor and pg.get("faixa_pontos", True) else ""
            corpo.append(f'<div class="paisagem">\n{cabeca(i, pg)}\n{d.svg()}\n{fx}\n</div>')
        else:
            if i > 1 and anterior != "mapa":
                corpo.append('<div class="page-break"></div>')
            partes = [cabeca(i, pg)]
            if tipo == "pontos":
                itens = [m for m in pontos if m["mapa"] == pg["mapa"]]
                partes.append(tabela_pontos(itens, colunas, cfg.get("pontos_larguras", ("25%", "27%", "20%", ""))))
            elif tipo == "antes_depois":
                # 29/11/2026: o antes (com o dono no meio) e o depois (rodando sozinho), lado a lado
                for k in ("antes", "depois"):
                    if not isinstance(pg.get(k), dict) or "tela" not in pg[k]:
                        falha(f"página {i} (antes_depois): falta {k!r} com a 'tela'")
                partes.append('<div class="telas">' + lado(pg.get("antes_rot", "Antes"), pg["antes"], tela(pg["antes"]["tela"], "meia"))
                              + lado(pg.get("depois_rot", "Depois"), pg["depois"], tela(pg["depois"]["tela"], "meia")) + "</div>")
            elif tipo != "texto":
                falha(f"página {i}: tipo {tipo!r} (texto · mapa · pontos · antes_depois)")
            partes += [bloco(b, ctx) for b in pg.get("blocos", [])]
            corpo.append("\n".join(partes))
        anterior = tipo
    if ruins:
        sys.exit("tela reprovada na conferência: corrigir no mapa.json (texto, item ou painel)")
    c = cfg["capa"]
    # css_extra: folhas da própria pasta do JSON, ligadas por último (ex.: a camada de letra maior de uma conta)
    extra = "".join(f'\n<link rel="stylesheet" href="{E(f)}">' for f in cfg.get("css_extra", []))
    return sub(f"""<!DOCTYPE html>
<!-- {E(cfg.get("titulo", "Mapa BPMN"))} · gerado por 90-templates/pdf-bpmn/gerar_bpmn.py (modelo 13): não editar o HTML; edita-se o JSON.
     A fonte é o mapa.json desta pasta. -->
<html lang="pt-BR" data-paleta="{cfg.get("paleta", "marinho")}">
<head><meta charset="utf-8"><title>{E(cfg.get("titulo", "Mapa BPMN"))}</title>
<link rel="stylesheet" href="noturno.css">
<link rel="stylesheet" href="eletrico.css">
<link rel="stylesheet" href="eletrico-claro.css">
<style>{estilo()}</style>{extra}
</head>
<body>

<div class="capa">
  <div class="miolo">
    <div class="kicker">{kicker(c["kicker"])}</div>
    <h1>{c["titulo"]}</h1>
    <p class="lead">{c["lead"]}</p>
    <div class="botao">{c.get("botao", "COMECE PELA PÁGINA 2")}</div>
  </div>
  <div class="rodape">{c.get("rodape", "CONTINUUM AI SYSTEMS · DOCUMENTO DE ESTRUTURA")}</div>
</div>

""" + "\n\n".join(corpo) + "\n\n</body></html>\n")


def main():
    args = [a for a in sys.argv[1:]]
    if not args or args[0].startswith("--"):
        sys.exit(__doc__)
    fonte = Path(args[0]).resolve()
    cfg = json.loads(fonte.read_text(encoding="utf-8"))
    pasta = fonte.parent
    for f in ("noturno.css", "eletrico.css", "eletrico-claro.css"):
        shutil.copy2(NOTURNO / f, pasta / f)
    if not (pasta / "fontes").exists():
        shutil.copytree(FONTES, pasta / "fontes")
    h = pasta / cfg.get("html", "mapa-bpmn.html")
    io.open(h, "w", encoding="utf-8", newline="\n").write(montar(cfg))
    print("HTML:", h)
    if "--so-html" in args:
        return
    pdf = pasta / cfg.get("saida", "Mapa-BPMN.pdf")
    rc = subprocess.run([sys.executable, "-X", "utf8", str(NOTURNO / "gerar_pdf.py"), str(h), str(pdf)]).returncode
    if rc == 0 and "--png" in args:
        import fitz
        destino = Path(args[args.index("--png") + 1]); destino.mkdir(parents=True, exist_ok=True)
        doc = fitz.open(pdf)
        for i, pg in enumerate(doc, 1):
            pg.get_pixmap(dpi=120).save(destino / f"p{i:02d}.png")
        print(f"{len(doc)} página(s) em PNG:", destino)
    sys.exit(rc)


if __name__ == "__main__":
    main()
