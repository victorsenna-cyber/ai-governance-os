"""PDF semanal interno a partir do JSON congelado pelo 038-S4."""
from collections import defaultdict
from datetime import datetime
import hashlib
from html import escape
import json
import os
from pathlib import Path
import re
import runpy
import tempfile

from evolution import experimentos_comerciais as EXP
from experimentos_medicao import _resumo


GATE = Path(__file__).resolve().parents[2] / "90-templates/pdf-noturno/gerar_pdf.py"
BRACOS = ("A", "B")
DECISOES = {
    "promover": "Promoção do desafiante",
    "derrota": "Derrota do desafiante",
    "inconclusivo": "Encerramento inconclusivo",
    "acumular": "Continuar a coleta",
    "conter": "Conter a variante",
    "pausar": "Pausar a variante",
    "encerrado": "Revisão encerrada",
    "aguardar_conciliacao": "Aguardar conciliação",
    "aguardar_janelas": "Aguardar janelas",
}
MOTIVOS = {
    "diferenca_minima_com_guardas": "O braço vencedor atingiu o ganho mínimo com as guardas atendidas.",
    "diferenca_minima_sem_evidencia": "A evidência é insuficiente para o ganho mínimo em qualquer sentido.",
    "piso": "Tempo de teste ou número de pessoas maduras abaixo do piso.",
    "pesos_estratos_ausentes_ou_invalidos": "Pesos prévios dos estratos ausentes ou inválidos.",
    "estratos_sem_cobertura_comparavel": "Cobertura incomparável entre os braços nos estratos previstos.",
    "desconhecidos_podem_mudar_decisao": "Resultados desconhecidos podem mudar a decisão.",
    "cobertura_de_atribuicao": "A cobertura das atribuições é insuficiente.",
    "guardas_reprovadas": "A revisão das guardas reprovou ou trouxe resultados conflitantes.",
    "guardas_sem_revisao": "Falta revisar as guardas dos dois braços no mesmo corte.",
    "veto_qualidade_d7": "Piora em calls realizadas em D7 vetou a promoção.",
    "falha_critica": "Houve uma ocorrência crítica confirmada.",
    "reclamacao_confirmada_ou_teto": "Houve reclamação confirmada ou o teto foi atingido.",
    "entrega_ou_vinculo_incerto": "Há entrega ou vínculo ainda incerto.",
    "fim_de_entrada": "O prazo de entrada fechou e ainda há pessoas em janela.",
}
GUARDAS = {
    "envio_apos_opt_out": "envio após opt-out",
    "envio_sob_posse_humana": "envio sob posse humana",
    "canal_errado": "canal errado",
    "duplicata": "duplicata",
    "cifra_indevida": "cifra indevida",
    "identidade_falsa": "identidade falsa",
    "pressao": "pressão",
    "identidade_enganosa": "identidade enganosa",
    "teto_atingido": "teto atingido",
}
FONTES = {"registro": "registro", "trafego": "tráfego", "sdr": "SDR", "evidencias": "evidências"}
ESTADO_FONTE = {"disponivel": "disponível", "incompleta": "incompleta", "indisponivel": "indisponível"}
CANAIS = {"pessoal": "Pessoal", "automacao": "Automação"}
METRICAS = {
    "ABR-01": "Resposta pertinente à primeira pergunta",
    "K1-01": "Retomada pertinente antes de outra iniciativa",
}
LACUNAS = {
    "sem_atribuicao": "sem atribuição",
    "atribuicao_ambigua": "atribuição ambígua",
    "revisao_indisponivel": "revisão indisponível",
    "fora_da_janela_de_entrada": "fora da janela de entrada",
}
CONTATO = re.compile(r"@|https?://|www\.|\b[0-9a-f]{32,}\b|(?:\d[\s().+\-]*){8}", re.I)
CSS = """
body { font: 9.5pt sans-serif; color: #E4E8F3; line-height: 1.2; }
h1 { font-size: 24pt; margin: 2pt 0 4pt; color: #FFFFFF; }
h2 { font-size: 14pt; margin: 12pt 0 2pt; color: #FFFFFF; }
p { margin: 4pt 0; }
small { color: #B3BED8; font-size: 8.5pt; }
strong { color: #FFFFFF; }
.rotulo { color: #8DADFF; font-weight: bold; }
table { width: 100%; border-collapse: collapse; margin: 4pt 0; }
th, td { font-size: 9pt; padding: 3pt 4pt; border-bottom: 1pt solid #273451; text-align: left; }
th { color: #B9CCFF; background-color: #101A33; }
"""


def _numero(valor):
    if type(valor) is not int or valor < 0:
        raise ValueError("contagem inválida no agregado")
    return valor


def _fracao(taxa):
    n, N = (_numero(taxa[k]) for k in ("n", "N"))
    if n > N:
        raise ValueError("numerador maior que o denominador")
    return f"{n}/{N}"


def _decimal(valor, casas=1):
    if type(valor) not in (int, float) or not -1e20 < valor < 1e20:
        raise ValueError("valor numérico inválido no corte")
    return f"{valor:.{casas}f}".replace(".", ",")


def _data(valor):
    data = datetime.fromisoformat(valor)
    if data.utcoffset() is None:
        raise ValueError("data sem fuso no corte")
    return data.strftime("%d/%m/%Y %H:%M %z")


def _texto_da_ficha(texto):
    """A ficha guarda o texto aprovado ou fictício, sem referências a pessoas."""
    if not isinstance(texto, str) or not texto.strip() or CONTATO.search(texto):
        raise ValueError("revise o texto do próximo desafiante ou do encerramento e anonimize a ficha")
    return escape(texto)


def _estimativa(d):
    p = d["primaria"]
    if p is None:
        return "Diferença e intervalo indisponíveis neste corte."
    i, s = p["intervalo_95_pp"]
    criterio = d["ficha"]["criterio_parada"]
    minimo = _decimal(criterio["ganho_pp"]).removesuffix(",0")
    caudas = " · ".join(f"{b} {_decimal(100 * p['probabilidade'][b])}%" for b in BRACOS)
    adversa = d["primaria_adversa"]
    sensibilidade = ""
    if adversa is not None:
        caudas_adversas = " · ".join(f"{b} {_decimal(100 * adversa['probabilidade'][b])}%" for b in BRACOS)
        sensibilidade = f" Com desconhecidos no cenário adverso, {caudas_adversas}."
    return (f"B menos A <strong>{_decimal(p['diferenca_B_menos_A_pp'])} pp</strong> · "
            f"intervalo de credibilidade de 95% de {_decimal(i)} a {_decimal(s)} pp · "
            f"prob. de ganhar ≥ {minimo} pp {caudas}.{sensibilidade}")


def _estratos(linhas, pesos):
    pares = defaultdict(dict)
    for linha in linhas:
        e = linha["estrato_inicial"]
        chave = tuple(e[k] for k in EXP.ESTRATOS)
        pares[chave][linha["variante_id"]] = linha["atribuicao"]
    if not pares:
        return "Sem estratos observados."
    pesos_por_estrato = {
        tuple(p["estrato_inicial"][k] for k in EXP.ESTRATOS): p["peso"] for p in pesos
    }
    etiquetas = []
    numeros = defaultdict(int)
    for chave, taxas in sorted(pares.items()):
        canal = CANAIS[chave[0]]
        numeros[canal] += 1
        fracoes = " · ".join(f"{b} {_fracao(taxas[b])}" for b in BRACOS)
        if chave in pesos_por_estrato:
            fracoes += f" · peso {_decimal(100 * pesos_por_estrato[chave]).removesuffix(',0')}%"
        etiquetas.append(f"{canal} {numeros[canal]} ({fracoes})")
    escopo = " Estimativa restrita a esse estrato." if len(pesos) == 1 else ""
    return "Estratos por canal de entrada · " + " / ".join(etiquetas) + "." + escopo


def _linha(braco, g):
    taxas = [_fracao(g[k]) for k in ("atribuicao", "envio", "janela_apos_recibo")]
    d7 = g["d7"]
    return (
        f"<tr><td><strong>{braco}</strong></td><td>{_numero(g['alocados'])}</td>"
        + "".join(f"<td>{f}</td>" for f in taxas)
        + f"<td>{_numero(g['pendentes'])}/{_numero(g['atribuicao']['desconhecidos'])}</td>"
          f"<td>{_fracao(d7['realizadas'])}</td>"
          f"<td>{_numero(d7['pendentes'])}/{_numero(d7['realizadas']['desconhecidos'])}</td></tr>"
    )


def _cobertura_braco(braco, g, d):
    guardas = g["guardas"]
    revisao = {(): "sem revisão", (True,): "atendidas", (False,): "reprovadas", (False, True): "revisão conflitante"}
    estado = revisao[tuple(d["guardas_revisadas"][braco])]
    motivos = [GUARDAS[k] for campo in ("criticas", "pausas") for k in d[campo].get(braco, ())]
    taxas = guardas["por_envio_confirmado"]
    interrupcoes = " · ".join(f"{rotulo} {_fracao(taxas[k])}" for k, rotulo in (
        ("opt_out", "opt-out"), ("bloqueio", "bloqueios"), ("reclamacao", "reclamações")))
    D7 = g["d7"]["taxas"]
    funil = " · ".join(_fracao(D7[k]) for k in (
        "qualificados_por_entrada", "convites_por_qualificado", "aceites_por_convite", "marcadas_por_entrada"))
    custo = guardas["custo"]
    total = custo["conhecido_microusd"]
    custo_texto = "desconhecido" if total is None else f"{_numero(total)} µUSD"
    alertas = (" · " + ", ".join(motivos)) if motivos else ""
    recibo = guardas["primeiro_recibo"]
    latencia = "indisponível" if recibo["mediana_s"] is None else (
        f"{_decimal(recibo['mediana_s'], 0)} s / {_decimal(recibo['p90_s'], 0)} s")
    return (
        f"<p><small><strong>{braco}</strong> · Guardas {estado}{alertas} · {interrupcoes} · "
        f"régua {_fracao(guardas['regua']['primeiras_reprovadas'])} reprovadas · custo {custo_texto} "
        f"({_numero(custo['usos_com_custo'])} usos com custo, {_numero(custo['usos_sem_custo'])} sem custo e "
        f"{_numero(custo['alocados_sem_uso_vinculado'])} alocados sem vínculo).<br>"
        f"D7 qualificados, convites, aceites e marcadas · {funil}. "
        f"Entregas incertas {_numero(g['entrega_incerta'])} · conflitos {_numero(g['pessoas_com_conflito'])}.<br>"
        f"Sem recibo {_fracao(recibo['sem_recibo'])} · tempo até recibo (mediana/p90) {latencia} · "
        f"envios tardios {_numero(g['envios_apos_janela'])}.</small></p>"
    )


def _secao(d, grupos, estratos):
    ficha = d["ficha"]
    estado = d["decisao"]
    decisao = DECISOES[estado]
    motivo = _texto_da_ficha(ficha["motivo_fim"]) if estado == "encerrado" else MOTIVOS[d["motivo"]]
    vencedor = d["favorece"]
    if vencedor is not None:
        decisao += f" · braço {BRACOS[BRACOS.index(vencedor)]}"
    por_braco = [(braco, grupos[braco] if braco in grupos else _resumo([])) for braco in BRACOS]
    pid = ficha["experimento_id"]
    janela = _numero(ficha["metrica"]["janela_h"])
    campeao = BRACOS[BRACOS.index(d["campeao"])]
    candidato = _texto_da_ficha(ficha["proximo_desafiante"])
    linhas = "".join(_linha(braco, g) for braco, g in por_braco)
    cobertura = "".join(_cobertura_braco(braco, g, d) for braco, g in por_braco)
    return f"""
    <h2>{pid} · Revisão {_numero(ficha['revisao'])}</h2>
    <p><span class="rotulo">{decisao}</span> · {motivo} Campeão no corte {campeao}.</p>
    <p><small>{METRICAS[pid]} em {janela} h · T0 {_data(d['t0'])}.</small></p>
    <p>{_estimativa(d)}</p>
    <table><thead><tr><th>Braço</th><th>Alocados</th><th>Por atribuição</th><th>Por envio</th>
    <th>Após recibo</th><th>Pend./desc.</th><th>Calls D7</th><th>Pend./desc. D7</th></tr></thead>
    <tbody>{linhas}</tbody></table>
    <p><small>{_estratos(estratos, d['pesos_estratos'])}</small></p>
    {cobertura}
    <p><strong>Próximo desafiante</strong> · {candidato}</p>"""


def _conteudo(corte):
    if type(corte["versao_corte"]) is not int or corte["versao_corte"] != 1:
        raise ValueError("versão do corte não suportada")
    agregado = corte["agregado"]
    grupos, estratos = defaultdict(dict), defaultdict(list)
    for g in agregado["grupos"]:
        chave = g["experimento_id"], g["revisao"], g["hash_revisao"]
        braco = g["variante_id"]
        if braco not in BRACOS or braco in grupos[chave]:
            raise ValueError("braço desconhecido ou repetido no agregado")
        grupos[chave][braco] = g
    for e in agregado["estratos"]:
        estratos[e["experimento_id"], e["revisao"], e["hash_revisao"]].append(e)
    secoes, vistas = [], set()
    for d in corte["decisoes"]:
        eid, rev, hash_rev = chave = d["experimento_id"], d["revisao"], d["hash_revisao"]
        f = d["ficha"]
        if (eid not in EXP.ETAPAS or chave in vistas or (eid, rev) != (f["experimento_id"], f["revisao"])
                or EXP._versao(f) != hash_rev
                or hashlib.sha256(EXP._serializar(f)).hexdigest() != d["hash_ficha"]):
            raise ValueError("ficha congelada não corresponde à revisão do corte")
        vistas.add(chave)
        secoes.append(_secao(d, grupos.get(chave, {}), estratos.get(chave, ())))
    if (grupos.keys() | estratos.keys()) - vistas:
        raise ValueError("agregado contém revisão sem decisão congelada")
    fontes = " · ".join(f"{nome} {ESTADO_FONTE.get(agregado['fontes'].get(k), 'sem estado informado')}"
                       for k, nome in FONTES.items())
    invalidas = _numero(agregado["marcas_invalidas"])
    descartadas = " · ".join(f"{nome} {_numero(agregado['fora_do_corte'].get(k, 0))}" for k, nome in LACUNAS.items())
    corpo = "".join(secoes) or (
        "<h2>Sem revisão iniciada no corte</h2>"
        "<p>O corte não contém decisões por braço. A cobertura acima indica quais fontes estavam disponíveis.</p>"
    )
    return f"""
    <p class="rotulo">CONTINUUM · USO INTERNO · CORTE V{corte['versao_corte']}</p>
    <h1>Experimentos comerciais</h1>
    <p>Período solicitado de {_data(corte['inicio_solicitado'])} a {_data(agregado['fim'])}.
    Coorte desde {_data(agregado['t0'])}.</p>
    <p><small>Fontes · {fontes}. Marcas inválidas {invalidas}. Fora do corte · {descartadas}.</small></p>
    {corpo}
    <p><small>Pend./desc. = janela pendente / resultado desconhecido. 0/0 indica ausência de base.
    Guardas por envio confirmado. Calls D7 = realizadas com evidência por entrada madura em sete dias.
    Fonte dos números e decisões · corte congelado 038.</small></p>
    """


def gerar(caminho_corte, destino):
    """Valida e publica localmente uma página. Uma falha preserva o PDF anterior."""
    try:
        import fitz
    except ImportError:
        import pymupdf as fitz

    caminho_corte, destino = Path(caminho_corte), Path(destino)
    if destino.suffix.lower() != ".pdf" or caminho_corte.resolve() == destino.resolve():
        raise ValueError("informe um caminho de saída .pdf distinto do corte")
    try:
        corte = json.loads(caminho_corte.read_text(encoding="utf-8-sig"))
        conteudo = _conteudo(corte)
    except (KeyError, TypeError, AttributeError, IndexError) as exc:
        raise ValueError("estrutura inválida no corte congelado") from exc
    if not hasattr(fitz.Page, "insert_htmlbox"):
        raise ValueError("o relatório requer PyMuPDF com suporte a insert_htmlbox")
    gate = runpy.run_path(str(GATE))
    largura, altura = fitz.paper_size("a4")
    with fitz.open() as doc:
        pagina = doc.new_page(width=largura, height=altura)
        pagina.draw_rect(pagina.rect, color=None, fill=(5 / 255, 7 / 255, 15 / 255))
        sobra, _ = pagina.insert_htmlbox(fitz.Rect(40, 32, largura - 40, altura - 32), conteudo,
                                        css=CSS, scale_low=1)
        if sobra < 0:
            raise ValueError("o relatório excede uma página A4 com a fonte do modelo")
        doc.set_metadata({"title": "Experimentos comerciais"})
        erros = gate["conferir_fontes"](doc) + gate["conferir_paginas_vazias"](doc) + gate["conferir_metadado"](doc)
        densidade, _ = gate["conferir_densidade"](doc, livres={1} if not corte["decisoes"] else set())
        if erros or densidade:
            raise ValueError("PDF reprovado pela conferência da casa: " + " / ".join(erros + densidade))
        dados = doc.tobytes(deflate=True, no_new_id=True)
    fd, nome = tempfile.mkstemp(dir=destino.parent, suffix=".pdf")
    temporario = Path(nome)
    try:
        with os.fdopen(fd, "wb") as saida:
            saida.write(dados)
        temporario.replace(destino)
    finally:
        temporario.unlink(missing_ok=True)
    return destino
