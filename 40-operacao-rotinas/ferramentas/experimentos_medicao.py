"""Corte 038 dos extratos JSONL de tráfego e SDR. Nenhuma escrita nos livros."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta
import json
from pathlib import Path
import re
from statistics import median

from evolution import experimentos_comerciais as EXP, trafego
import sdr_medicao


EVENTO = "experimento_comercial"
LIVROS = ("trafego", "sdr")
CLASSIFICACOES = {"pertinente", "impertinente", "automatica", "despedida"}
RESULTADOS = CLASSIFICACOES | {"entrada_humana", "parada", "reacao", "ordem_incerta"}
CALLS = {"call_proposta", "call_convite_confirmado", "call_aceita", "call_marcada",
         "call_realizada", "call_nao_realizada", "qualificado"}
HASH = re.compile(r"[0-9a-f]{64}")
FASES = {"atribuido", "rascunho", "edicao_humana", "ok", "tentativa", "entrega_incerta",
         "ausencia_conciliada", "saida_parcial", "recibo", "veto", "resultado", "classificacao",
         "fonte_indisponivel", "iniciativa", "guarda", "avaliacao_regua", "custo"} | CALLS
D7 = timedelta(days=7)
CRITICAS = {"envio_apos_opt_out", "envio_sob_posse_humana", "canal_errado", "duplicata",
            "cifra_indevida", "identidade_falsa"}
GUARDAS = CRITICAS | {"opt_out", "bloqueio", "reclamacao", "pressao", "identidade_enganosa", "teto_atingido"}


def _data(valor):
    try:
        data = datetime.fromisoformat(valor)
    except (TypeError, ValueError):
        return None
    return data.replace(tzinfo=data.tzinfo or trafego.BRT).astimezone(trafego.BRT)


def _hash(valor):
    return valor if isinstance(valor, str) and HASH.fullmatch(valor) else None


def _texto(valor):
    return valor if isinstance(valor, str) and valor else None


def ler_extrato(caminho):
    """Preserva linhas íntegras de um extrato incompleto e sinaliza a lacuna."""
    linhas, estado = [], "disponivel"
    try:
        with Path(caminho).open("rb") as f:
            for n, linha in enumerate(f):
                if not linha.strip():
                    continue
                try:
                    evento = json.loads(linha.decode("utf-8-sig" if n == 0 else "utf-8"))
                    if not isinstance(evento, dict):
                        raise ValueError("linha sem objeto")
                except ValueError:
                    estado = "incompleta"
                    continue
                linhas.append(evento)
    except OSError:
        estado = "incompleta" if linhas else "indisponivel"
    return linhas, estado


def _estrato(linha):
    estrato = linha.get("estrato_inicial")
    if isinstance(estrato, dict) and _texto(estrato.get("canal_entrada")) in EXP.CANAIS:
        valores = tuple(_texto(estrato.get(k)) for k in EXP.ESTRATOS)
        if all(valores):
            return valores
    return None


def _vinculo(linha):
    eid, pessoa, evento = (linha.get(k) for k in ("experimento_id", "pessoa_id", "evento_id"))
    if _texto(eid) and _hash(pessoa) and _hash(evento):
        return eid, pessoa, evento
    return None


def _versao(linha):
    rev, braco, hash_revisao = linha.get("revisao"), _texto(linha.get("variante_id")), _hash(linha.get("hash_revisao"))
    if type(rev) is int and rev >= 1 and braco in EXP.BRACOS and hash_revisao:
        return rev, braco, hash_revisao


def _evidencia_guarda(fase, linha):
    if fase == "guarda":
        motivo = _texto(linha.get("motivo"))
        return motivo if motivo in GUARDAS else None
    if fase == "avaliacao_regua" and type(linha.get("reprovada")) is bool:
        motivos = linha.get("motivos")
        codigos = tuple(sorted({m for m in motivos if isinstance(m, str) and re.fullmatch(r"L(?:[1-9]|1[0-7])", m)})) if isinstance(motivos, list) else ()
        return linha["reprovada"], codigos if linha["reprovada"] else ()
    if fase == "custo":
        micro = linha.get("custo_microusd")
        return micro if type(micro) is int and micro >= 0 else None


def _marcas(livros, fim):
    por_id = defaultdict(dict)
    leads = defaultdict(set)
    invalidas = 0
    chamadas_legadas = []
    for linhas in livros.values():
        for linha in linhas:
            quando = _data(linha.get("quando") or linha.get("observado_em"))
            observado = _data(linha.get("observado_em")) if linha.get("observado_em") is not None else quando
            if (quando and quando > fim) or (observado and observado > fim):
                continue
            evento = linha.get("evento")
            if evento != EVENTO:
                if isinstance(evento, str) and evento in CALLS and quando:
                    chamadas_legadas.append((evento, quando, _texto(linha.get("lead")), _hash(linha.get("pessoa_id"))))
                continue
            if linha.get("estado_experimento") == "fora_de_experimento":
                continue
            fase, chave = linha.get("fase"), _hash(linha.get("id_evento"))
            vinculo, versao, estrato = _vinculo(linha), _versao(linha), _estrato(linha)
            if (not (quando and observado and chave and vinculo and versao and estrato)
                    or not isinstance(fase, str) or fase not in FASES):
                invalidas += 1
                continue
            if lead := _texto(linha.get("lead")):
                leads[lead].add(vinculo[1])
            # Na atribuição o turno pode passar do identificador da oportunidade para o da fila.
            turno = _texto(linha.get("turno_id")) if fase != "atribuido" else None
            resultado = _texto(linha.get("resultado"))
            tentativa = linha.get("numero_tentativa")
            recibos = linha.get("recibos")
            aliases = frozenset(filter(None, map(_hash, recibos))) if isinstance(recibos, list) else frozenset()
            marca = (vinculo, versao, estrato, fase, quando, turno, _hash(linha.get("recibo_id")), aliases,
                     _hash(linha.get("entrada_id")), resultado, linha.get("espontanea") is True,
                     linha.get("apos_outra_iniciativa") is True, tentativa if type(tentativa) is int else None,
                     linha.get("editado") is True, _evidencia_guarda(fase, linha))
            por_id[chave][marca] = linha

    por_pessoa, conflitos = defaultdict(list), set()
    for variantes in por_id.values():
        if len(variantes) > 1:
            conflitos.update(vinculo[:2] for vinculo, *_ in variantes)
        for (vinculo, versao, estrato, fase, quando, *_), linha in variantes.items():
            # Mantém as atribuições para conciliar a primeira oportunidade mesmo em conflito.
            if len(variantes) == 1 or fase == "atribuido" or (
                    fase == "guarda" and _evidencia_guarda(fase, linha) in CRITICAS):
                por_pessoa[vinculo[:2]].append((vinculo[2], versao, estrato, fase, quando, linha))
    chamadas = defaultdict(set)
    for tipo, quando, lead, pessoa in chamadas_legadas:
        ligadas = leads.get(lead, set())
        if not pessoa and len(ligadas) == 1:
            pessoa = next(iter(ligadas))
        if pessoa:
            chamadas[pessoa].add((tipo, quando))
    return por_pessoa, conflitos, chamadas, invalidas


def _taxa(n, N, desconhecidos=0):
    return dict(n=n, N=N, fracao=f"{n}/{N}", desconhecidos=desconhecidos)


def _d7(marcas, inicio, fim, chamadas):
    janela = inicio + D7
    tipos = {fase for _, _, _, fase, quando, _ in marcas if inicio <= quando <= min(janela, fim)}
    tipos.update(tipo for tipo, quando in chamadas if inicio <= quando <= min(janela, fim))
    realizacao = tipos & {"call_realizada", "call_nao_realizada"}
    return dict(madura_d7=janela <= fim, call_proposta=bool(tipos & {"call_proposta", "call_convite_confirmado"}),
                call_convite_confirmado="call_convite_confirmado" in tipos, call_aceita="call_aceita" in tipos,
                call_marcada="call_marcada" in tipos, qualificado="qualificado" in tipos,
                call_realizada=realizacao == {"call_realizada"}, realizacao_conhecida=len(realizacao) == 1)


def _respostas(marcas, saida, inicio, fim, janela):
    """Vincula classificação à entrada e ao recibo, preservando resultado bruto e ordem."""
    classificados = defaultdict(set)
    for _, _, _, fase, _, linha in marcas:
        if fase == "classificacao" and _texto(linha.get("resultado")) in CLASSIFICACOES:
            chave = _hash(linha.get("entrada_id")), _hash(linha.get("recibo_id"))
            if all(chave):
                classificados[chave].add(linha["resultado"])

    prazo = inicio + janela
    prazo_recibo = saida[0] + janela if saida else None
    iniciativas = [quando for _, _, _, fase, quando, _ in marcas if fase == "iniciativa"
                   and saida and saida[0] < quando]
    proxima = min(iniciativas, default=None)
    pertinente = pertinente_recibo = incerta = incerta_recibo = False
    categorias = set()
    posteriores = {_hash(linha.get("entrada_id")) for _, _, _, fase, _, linha in marcas
                   if fase == "resultado" and linha.get("apos_outra_iniciativa") is True}
    for _, _, _, fase, quando, linha in marcas:
        categoria = _texto(linha.get("resultado"))
        entrada, recibo = _hash(linha.get("entrada_id")), _hash(linha.get("recibo_id"))
        if fase != "resultado" or categoria not in RESULTADOS or not entrada or quando < inicio:
            continue
        no_prazo = quando <= prazo
        if linha.get("espontanea") is True and not recibo and (not saida or quando < saida[0]):
            if no_prazo:
                categorias.add("espontanea" if categoria in {"pertinente", "impertinente", "entrada_humana"} else categoria)
            continue
        if not saida or recibo not in saida[2] or quando < saida[0]:
            continue
        if categoria == "ordem_incerta" or (quando == saida[0] and categoria in CLASSIFICACOES | {"entrada_humana"}):
            incerta |= no_prazo
            incerta_recibo |= quando <= prazo_recibo
            if no_prazo:
                categorias.add("ordem_incerta")
            continue
        evidencias = set().union(*(classificados[entrada, alias] for alias in saida[2]))
        if categoria in CLASSIFICACOES:
            evidencias.add(categoria)
        if categoria in CLASSIFICACOES | {"entrada_humana"}:
            categoria = next(iter(evidencias)) if len(evidencias) == 1 else "sem_classificacao"
        depois = entrada in posteriores or (proxima is not None and proxima <= quando)
        if depois and categoria in {"pertinente", "impertinente", "sem_classificacao"}:
            if no_prazo:
                categorias.add("apos_outra_iniciativa")
            continue
        if no_prazo:
            categorias.add(categoria)
            pertinente |= categoria == "pertinente"
            incerta |= categoria == "sem_classificacao"
        if quando <= min(prazo_recibo, fim):
            pertinente_recibo |= categoria == "pertinente"
            incerta_recibo |= categoria == "sem_classificacao"
    return pertinente, pertinente_recibo, incerta, incerta_recibo, categorias


def _confirmacoes(marcas):
    por_recibo = {}
    for _, _, _, fase, quando, linha in marcas:
        recibo, turno = _hash(linha.get("recibo_id")), _texto(linha.get("turno_id"))
        if fase != "recibo" or not (recibo and turno):
            continue
        outros = linha.get("recibos")
        aliases = set(filter(None, map(_hash, outros))) if isinstance(outros, list) else set()
        anterior = por_recibo.get(recibo)
        if anterior:
            aliases.update(anterior[2])
            quando, turno = min((quando, turno), anterior[:2])
        por_recibo[recibo] = quando, turno, aliases | {recibo}
    return por_recibo


def _guardas_pessoa(marcas, inicio, recibos, saida):
    ocorrencias, avaliacoes, custos = set(), [], []
    por_turno = defaultdict(list)
    for _, turno, aliases in recibos:
        if any(aliases.isdisjoint(outros) for outros in por_turno[turno]):
            ocorrencias.add("duplicata")
        por_turno[turno].append(aliases)
    for _, _, _, fase, quando, linha in marcas:
        if quando < inicio:
            continue
        evidencia = _evidencia_guarda(fase, linha)
        parada = fase == "resultado" and linha.get("resultado") == "parada" and _hash(linha.get("entrada_id"))
        if parada or (fase == "guarda" and evidencia == "opt_out"):
            ocorrencias.add("opt_out")
            if any(quando < r[0] for r in recibos):
                ocorrencias.add("envio_apos_opt_out")
        if fase == "guarda" and evidencia:
            ocorrencias.add(evidencia)
        if fase == "avaliacao_regua" and evidencia is not None:
            avaliacoes.append((quando, linha["id_evento"], evidencia))
        if fase == "custo":
            custos.append(evidencia)
    if ocorrencias & {"pressao", "identidade_enganosa"}:
        ocorrencias.add("reclamacao")
    primeira = min(avaliacoes, default=None)
    return dict(ocorrencias=ocorrencias, primeira_regua=primeira[2] if primeira else None, custos=custos,
                latencia_s=(saida[0] - inicio).total_seconds() if saida else None)


def _pessoa(inicio, fim, janela, marcas, recibos, *, fonte_perdida, conflito):
    prazo = inicio + janela
    validos = [r for r in recibos.values() if inicio <= r[0]]
    saida = min(validos, key=lambda r: r[:2], default=None)
    confirmado = {turno for _, turno, _ in recibos.values()}
    tentativas, resolvidas, parciais = set(), set(), set()
    categorias_operacionais = set()
    for _, _, _, fase, quando, linha in marcas:
        turno, numero = _texto(linha.get("turno_id")), linha.get("numero_tentativa")
        if fase == "ausencia_conciliada" and turno and type(numero) is int:
            resolvidas.add((turno, numero))
        if quando > prazo:
            continue
        if fase in {"tentativa", "entrega_incerta"} and turno and type(numero) is int:
            tentativas.add((turno, numero))
        if fase == "saida_parcial" and turno:
            parciais.add(turno)
        if fase in {"edicao_humana", "ok", "veto", "tentativa", "saida_parcial"}:
            categorias_operacionais.add(fase)

    incerto = bool({turno for turno, _ in tentativas - resolvidas} - confirmado or parciais - confirmado)
    lacuna = fonte_perdida or any(fase == "fonte_indisponivel" and quando >= inicio
                                 for _, _, _, fase, quando, _ in marcas)
    n, n_recibo, u, u_recibo, categorias = _respostas(marcas, saida, inicio, fim, janela)
    cronologia_incerta = conflito or len(validos) > 1
    if cronologia_incerta:
        n = n_recibo = False
    return dict(madura=prazo <= fim, exposta=bool(saida and saida[0] <= prazo),
                exposta_tarde=bool(saida and saida[0] > prazo),
                madura_recibo=bool(saida and saida[0] + janela <= fim),
                pertinente=n, pertinente_recibo=n_recibo, desconhecida=not n and (lacuna or incerto or u or cronologia_incerta),
                desconhecida_recibo=not n_recibo and (lacuna or u_recibo or cronologia_incerta),
                categorias=categorias, operacionais=categorias_operacionais,
                entrega_incerta=incerto, conflito=cronologia_incerta,
                **_guardas_pessoa(marcas, inicio, validos, saida))


def _resumo_guardas(pessoas):
    ocorrencias = Counter(c for p in pessoas for c in p["ocorrencias"])
    expostas = [p for p in pessoas if p["latencia_s"] is not None]
    avaliacoes = [p["primeira_regua"] for p in pessoas if p["primeira_regua"] is not None]
    latencias = sorted(p["latencia_s"] for p in expostas)
    custos = [c for p in pessoas for c in p["custos"] if c is not None]
    conhecido = sum(custos) if custos else None
    retomadas = sum(p["madura"] and p["pertinente"] for p in pessoas)
    return dict(
        ocorrencias=dict(sorted(ocorrencias.items())),
        por_envio_confirmado={k: _taxa(sum(k in p["ocorrencias"] for p in expostas), len(expostas))
                              for k in ("opt_out", "bloqueio", "reclamacao")},
        regua=dict(primeiras_reprovadas=_taxa(sum(a[0] for a in avaliacoes), len(avaliacoes)),
                   motivos=dict(sorted(Counter(m for _, motivos in avaliacoes for m in motivos).items()))),
        custo=dict(conhecido_microusd=conhecido, usos_com_custo=len(custos),
                   usos_sem_custo=sum(c is None for p in pessoas for c in p["custos"]),
                   alocados_sem_uso_vinculado=sum(not p["custos"] for p in pessoas),
                   conhecido_por_alocado_microusd=conhecido / len(pessoas) if custos else None,
                   conhecido_por_retomada_microusd=conhecido / retomadas if custos and retomadas else None),
        primeiro_recibo=dict(sem_recibo=_taxa(len(pessoas) - len(expostas), len(pessoas)),
                             mediana_s=median(latencias) if latencias else None,
                             p90_s=latencias[(9 * len(latencias) - 1) // 10] if latencias else None))


def _resumo(pessoas):
    maduras = [p for p in pessoas if p["madura"]]
    expostas = [p for p in maduras if p["exposta"]]
    maduras_recibo = [p for p in pessoas if p["madura_recibo"]]
    d7 = [p for p in pessoas if p["madura_d7"]]
    d7_contagens = {k: sum(p[k] for p in d7) for k in
                    ("qualificado", "call_proposta", "call_convite_confirmado", "call_aceita", "call_marcada")}
    taxas_d7 = dict(
        qualificados_por_entrada=_taxa(d7_contagens["qualificado"], len(d7)),
        convites_por_qualificado=_taxa(sum(p["call_convite_confirmado"] and p["qualificado"] for p in d7),
                                     d7_contagens["qualificado"]),
        aceites_por_convite=_taxa(sum(p["call_aceita"] and p["call_convite_confirmado"] for p in d7),
                                 d7_contagens["call_convite_confirmado"]),
        marcadas_por_entrada=_taxa(d7_contagens["call_marcada"], len(d7)))
    return dict(alocados=len(pessoas), pendentes=len(pessoas) - len(maduras),
                atribuicao=_taxa(sum(p["pertinente"] for p in maduras), len(maduras),
                                 sum(p["desconhecida"] for p in maduras)),
                envio=_taxa(sum(p["pertinente"] for p in expostas), len(expostas),
                            sum(p["desconhecida"] for p in expostas)),
                janela_apos_recibo=_taxa(sum(p["pertinente_recibo"] for p in maduras_recibo), len(maduras_recibo),
                                         sum(p["desconhecida_recibo"] for p in maduras_recibo)),
                pendentes_apos_recibo=sum((p["exposta"] or p["exposta_tarde"]) and not p["madura_recibo"] for p in pessoas),
                envios_apos_janela=sum(p["exposta_tarde"] for p in pessoas),
                entrega_incerta=sum(p["entrega_incerta"] for p in pessoas),
                pessoas_com_conflito=sum(p["conflito"] for p in pessoas),
                categorias=dict(sorted(Counter(c for p in maduras for c in p["categorias"]).items())),
                operacionais=dict(sorted(Counter(c for p in pessoas for c in p["operacionais"]).items())),
                guardas=_resumo_guardas(pessoas),
                d7=dict(**d7_contagens, pendentes=len(pessoas) - len(d7), taxas=taxas_d7,
                        realizadas=_taxa(sum(p["call_realizada"] for p in d7), len(d7),
                                         sum(not p["realizacao_conhecida"] for p in d7))))


def agregar(livros, fichas, t0, fim, *, fontes=None, janelas_entrada=None):
    """Fecha o corte por pessoa, experimento, revisão, braço e estrato inicial."""
    t0, fim = _data(t0), _data(fim)
    if not t0 or not fim or fim < t0:
        raise ValueError("janela de medição inválida")
    fontes = dict(fontes or {})
    for livro in LIVROS:
        fontes.setdefault(livro, "disponivel" if livro in livros else "indisponivel")
    por_pessoa, conflitos, chamadas, invalidas = _marcas(livros, fim)
    dono_recibo = defaultdict(set)
    oportunidades = []
    ignoradas = Counter()
    for chave, marcas in por_pessoa.items():
        eid, pessoa = chave
        atribuicoes = {(quando, evento, versao, estrato) for evento, versao, estrato, fase, quando, _ in marcas
                       if fase == "atribuido"}
        if not atribuicoes:
            ignoradas["sem_atribuicao"] += 1
            continue
        inicio = min(a[0] for a in atribuicoes)
        primeiras = [a for a in atribuicoes if a[0] == inicio]
        if len(primeiras) > 1:
            ignoradas["atribuicao_ambigua"] += 1
            continue
        _, evento, versao, estrato = primeiras[0]
        rev, braco, hash_revisao = versao
        ficha = fichas.get((eid, rev))
        horas = (ficha.get("metrica") or {}).get("janela_h") if ficha else None
        valida = ficha and EXP._versao(ficha) == hash_revisao and type(horas) is int and horas > 0
        if janelas_entrada is not None and ficha:
            janela = janelas_entrada.get((eid, rev))
            if janela is None or not janela[0] <= inicio < janela[1]:
                ignoradas["fora_da_janela_de_entrada"] += 1
                continue
        relacionadas = [m for m in marcas if m[:3] == (evento, versao, estrato)]
        recibos = _confirmacoes(relacionadas)
        for _, _, aliases in recibos.values():
            for alias in aliases:
                dono_recibo[alias].add(chave)
        if t0 <= inicio <= fim:
            if not valida:
                ignoradas["revisao_indisponivel"] += 1
                continue
            inconsistente = len(atribuicoes) > 1 or len(marcas) != len(relacionadas) or chave in conflitos
            oportunidades.append((chave, versao, estrato, inicio, horas, relacionadas, recibos, inconsistente))

    total, grupos, estratos = [], defaultdict(list), defaultdict(list)
    fonte_perdida = bool(invalidas) or any(e != "disponivel" for e in fontes.values())
    for chave, (rev, braco, hash_revisao), estrato, inicio, horas, marcas, recibos, conflito in oportunidades:
        eid, pessoa = chave
        unicos = {id_: r for id_, r in recibos.items() if all(len(dono_recibo[a]) == 1 for a in r[2])}
        conflito |= len(unicos) != len(recibos)
        resumo = _pessoa(inicio, fim, timedelta(hours=horas), marcas, unicos,
                         fonte_perdida=fonte_perdida, conflito=conflito)
        resumo.update(_d7(marcas, inicio, fim, chamadas[pessoa]))
        for variante in EXP.BRACOS:
            grupos.setdefault((eid, rev, hash_revisao, variante), [])
            estratos.setdefault((eid, rev, hash_revisao, variante, estrato), [])
        grupos[eid, rev, hash_revisao, braco].append(resumo)
        estratos[eid, rev, hash_revisao, braco, estrato].append(resumo)
        total.append(resumo)
    return dict(t0=t0.isoformat(), fim=fim.isoformat(), fontes=fontes, marcas_invalidas=invalidas,
                fora_do_corte=dict(ignoradas), total=_resumo(total),
                grupos=[dict(experimento_id=eid, revisao=rev, hash_revisao=hash_rev, variante_id=braco, **_resumo(ps))
                        for (eid, rev, hash_rev, braco), ps in sorted(grupos.items())],
                estratos=[dict(experimento_id=eid, revisao=rev, hash_revisao=hash_rev, variante_id=braco,
                               estrato_inicial=dict(zip(EXP.ESTRATOS, estrato)), **_resumo(ps))
                          for (eid, rev, hash_rev, braco, estrato), ps in sorted(estratos.items())],
                legado=_legado(livros, t0, fim))


def _legado(livros, t0, fim):
    linhas, vistos = [], set()
    for e in livros.get("trafego", ()):
        quando = _data(e.get("quando"))
        if e.get("evento") == EVENTO or not _texto(e.get("lead")) or not quando or not t0 <= quando <= fim:
            continue
        id_ = _texto(e.get("id"))
        if not id_ or id_ not in vistos:
            linhas.append(e)
            if id_:
                vistos.add(id_)
    traf = trafego.contar(linhas)
    traf.pop("por_anuncio")  # O corte 038 só publica as dimensões autorizadas do registro.
    return dict(trafego=traf, d5=sdr_medicao.agregar(livros.get("sdr", ()), t0.isoformat(), fim.isoformat()))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--trafego", type=Path, required=True)
    p.add_argument("--sdr", type=Path, required=True)
    p.add_argument("--evidencias", type=Path)
    p.add_argument("--registro", type=Path, default=EXP.REGISTRO)
    p.add_argument("--t0", required=True)
    p.add_argument("--fim", required=True)
    p.add_argument("--decidir", action="store_true", help="Emite o corte semanal com decisões e fichas congeladas")
    a = p.parse_args()
    livros, fontes = {}, {}
    for fonte in (*LIVROS, "evidencias"):
        caminho = getattr(a, fonte)
        if caminho is not None:
            livros[fonte], fontes[fonte] = ler_extrato(caminho)
    fichas = EXP.carregar(a.registro)
    fontes["registro"] = "disponivel" if fichas else "indisponivel"
    try:
        if a.decidir:
            from experimentos_decisao import fechar_corte
            resultado = fechar_corte(livros, fichas, a.t0, a.fim, fontes=fontes)
        else:
            resultado = agregar(livros, fichas, a.t0, a.fim, fontes=fontes)
    except ValueError as exc:
        p.error(str(exc))
    print(json.dumps(resultado, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
