"""Decisão semanal 038 a partir de extratos anonimizados e do registro versionado."""
from collections import defaultdict
from copy import deepcopy
from datetime import timedelta
from functools import lru_cache
import hashlib
import json
import math
import random

from evolution import experimentos_comerciais as EXP
import experimentos_medicao as M


EVENTO_REVISAO = "revisao_guardas_038"
AMOSTRAS = (120_000, 480_000, 1_920_000)
BRACOS = ("A", "B")
PAUSAS = {"pressao", "identidade_enganosa", "teto_atingido"}


@lru_cache(maxsize=64)
def _posterior(dados, minimo, n):
    """Intervalo central e caudas da diferença B − A, com priors Beta(1,1)."""
    rng = random.Random(38)
    beta = rng.betavariate
    parametros = [(p, na + 1, Na - na + 1, nb + 1, Nb - nb + 1) for p, na, Na, nb, Nb in dados]
    diferencas = sorted(sum(p * (beta(b, B) - beta(a, A)) for p, a, A, b, B in parametros)
                       for _ in range(n))
    return (
        100 * sum(p * (nb / Nb - na / Na) for p, na, Na, nb, Nb in dados),
        tuple(100 * diferencas[round(q * (n - 1))] for q in (0.025, 0.975)),
        sum(d <= -minimo for d in diferencas) / n,
        sum(d >= minimo for d in diferencas) / n,
    )


def _estimativa(estratos, metrica, minimo, limiar, *, favorecer=None):
    dados = []
    for _, peso, a, b in estratos:
        ta, tb = (g["atribuicao"] if metrica == "primaria" else g["d7"]["realizadas"] for g in (a, b))
        if not ta["N"] or not tb["N"]:
            return None
        dados.append((peso, ta["n"] + (ta["desconhecidos"] if favorecer == "A" else 0), ta["N"],
                      tb["n"] + (tb["desconhecidos"] if favorecer == "B" else 0), tb["N"]))
    for n in AMOSTRAS:
        diferenca, intervalo, a, b = _posterior(tuple(dados), minimo, n)
        margem = math.sqrt(math.log(1000 * len(AMOSTRAS)) / (2 * n))
        if all(abs(p - limiar) > margem for p in (a, b)):
            break
    return dict(diferenca_B_menos_A_pp=diferenca, intervalo_95_pp=list(intervalo),
                probabilidade={"A": a, "B": b}, amostras=n, margem_monte_carlo=margem)


def _atingiu(estimativa, braco, limiar):
    return (estimativa is not None
            and estimativa["probabilidade"][braco] - estimativa["margem_monte_carlo"] >= limiar)


def _estratos(linhas, ficha):
    pares = defaultdict(dict)
    for linha in linhas:
        estrato = tuple(linha["estrato_inicial"][e] for e in EXP.ESTRATOS)
        pares[estrato][linha["variante_id"]] = linha
    tabela = ficha["peso_estratos"]["tabela"]
    if not tabela and len(pares) == 1:
        pesos = {next(iter(pares)): 1.0}
    else:
        try:
            if not isinstance(tabela, dict):
                raise ValueError("tabela deve ser um objeto")
            pesos = {}
            for estrato, p in tabela.items():
                campos = json.loads(estrato)
                if not isinstance(campos, list):
                    raise ValueError("estrato deve ser uma lista")
                pesos[tuple(campos)] = p
            if (len(pesos) != len(tabela) or not pesos
                    or any(len(k) != len(EXP.ESTRATOS) or not all(isinstance(v, str) and v for v in k)
                           for k in pesos)
                    or any(type(p) not in (float, int) or not 0 < p <= 1 for p in pesos.values())
                    or not math.isclose(sum(pesos.values()), 1, abs_tol=1e-9, rel_tol=0)):
                raise ValueError("pesos inválidos")
        except (TypeError, ValueError):
            return [], "pesos_estratos_ausentes_ou_invalidos"
    if pesos.keys() != pares.keys() or any(not grupos[b]["atribuicao"]["N"]
                                           for grupos in pares.values() for b in BRACOS):
        return [], "estratos_sem_cobertura_comparavel"
    return [(e, pesos[e], pares[e]["A"], pares[e]["B"]) for e in sorted(pesos)], None


def _revisoes_guardas(linhas, fim):
    revisoes = defaultdict(set)
    for linha in linhas:
        if (linha.get("evento") == EVENTO_REVISAO and M._data(linha.get("ate")) == fim
                and isinstance(linha.get("experimento_id"), str) and type(linha.get("revisao")) is int
                and M._hash(linha.get("hash_revisao")) and linha.get("variante_id") in BRACOS
                and type(linha.get("atendidas")) is bool):
            observado = M._data(linha.get("observado_em")) if "observado_em" in linha else fim
            if observado is not None and observado <= fim:
                k = tuple(linha[k] for k in ("experimento_id", "revisao", "hash_revisao", "variante_id"))
                revisoes[k].add(linha["atendidas"])
    return revisoes


def _decidir(ficha, grupos, linhas_estratos, fechado, revisoes_guardas, intervalo, agregado):
    inicio, prazo = intervalo
    corte = M._data(agregado["fim"])
    eid, revisao, versao = ficha["experimento_id"], ficha["revisao"], EXP._versao(ficha)
    campeao = ficha["campeao"]
    desafiante = "B" if campeao == "A" else "A"
    fim_real = EXP._data(ficha["fim_real"])
    prazo_atingido = corte >= prazo
    revisoes = {b: revisoes_guardas.get((eid, revisao, versao, b), set()) for b in BRACOS}
    alertas = {b: set(grupos[b]["guardas"]["ocorrencias"]) for b in BRACOS}
    criticas = {b: sorted(alertas[b] & M.CRITICAS) for b in BRACOS if alertas[b] & M.CRITICAS}
    pausas = {b: sorted(alertas[b] & PAUSAS) for b in BRACOS if alertas[b] & PAUSAS}
    realizadas = {b: grupos[b]["d7"]["realizadas"] for b in BRACOS}
    resultado = dict(
        experimento_id=eid, revisao=revisao, hash_revisao=versao,
        hash_ficha=hashlib.sha256(EXP._serializar(ficha)).hexdigest(), ficha=ficha,
        t0=inicio.isoformat(), fim_entrada=prazo.isoformat(), prazo_atingido=prazo_atingido,
        entrada_aberta_no_registro=not prazo_atingido and not fechado and ficha["ligado"],
        campeao=campeao, desafiante=desafiante, guardas_revisadas={b: sorted(v) for b, v in revisoes.items()},
        criticas=criticas, pausas=pausas, pesos_estratos=[], primaria=None, primaria_adversa=None,
        qualidade_d7=None, realizadas_d7=realizadas,
        avaliacao_d7="sem_estimativa" if any(r["n"] for r in realizadas.values()) else "sem_realizacao_confirmada",
        d7_com_lacunas=any(grupos[b]["d7"]["pendentes"] or grupos[b]["d7"]["realizadas"]["desconhecidos"]
                          for b in BRACOS))

    def decidir(estado, motivo, **campos):
        fim_proposto = corte.isoformat() if estado in {"promover", "derrota", "inconclusivo"} else None
        return dict(resultado, decisao=estado, motivo=motivo, fim_real_proposto=fim_proposto, **campos)

    def acumular(motivo):
        return decidir("inconclusivo" if prazo_atingido else "acumular", motivo, favorece=None)

    if criticas:
        return decidir("conter", "falha_critica", variantes_afetadas=sorted(criticas), favorece=None)
    if pausas:
        return decidir("pausar", "reclamacao_confirmada_ou_teto", variantes_afetadas=sorted(pausas), favorece=None)
    if fechado:
        return decidir("encerrado", ficha["motivo_fim"], fim_real=fim_real.isoformat(), favorece=None)
    if any(g["entrega_incerta"] or g["pessoas_com_conflito"] for g in grupos.values()):
        return decidir("aguardar_conciliacao", "entrega_ou_vinculo_incerto", favorece=None)
    if prazo_atingido and any(g["pendentes"] or g["d7"]["pendentes"] for g in grupos.values()):
        return decidir("aguardar_janelas", "fim_de_entrada", favorece=None)
    piso = ficha["piso"]
    if (corte - inicio < timedelta(days=piso["dias"])
            or min(g["atribuicao"]["N"] for g in grupos.values()) < piso["maduros_por_braco"]):
        return acumular("piso")
    estratos, lacuna = _estratos(linhas_estratos, ficha)
    if lacuna:
        return acumular(lacuna)
    resultado["pesos_estratos"] = [dict(estrato_inicial=dict(zip(EXP.ESTRATOS, e)), peso=p)
                                  for e, p, _, _ in estratos]
    criterio = ficha["criterio_parada"]
    minimo, limiar = criterio["ganho_pp"] / 100, criterio["probabilidade_minima"]
    primaria = resultado["primaria"] = _estimativa(estratos, "primaria", minimo, limiar)
    piora_d7 = False
    if any(r["n"] for r in realizadas.values()):
        d7 = resultado["qualidade_d7"] = _estimativa(estratos, "d7", 0.05, 0.95, favorecer=desafiante)
        piora_d7 = _atingiu(d7, campeao, 0.95)
        if d7 is not None:
            resultado["avaliacao_d7"] = "piora_confirmada" if piora_d7 else "piora_nao_demonstrada"
    vencedor = next((b for b in BRACOS if _atingiu(primaria, b, limiar)), None)
    if not vencedor:
        return acumular("diferenca_minima_sem_evidencia")
    outro = "B" if vencedor == "A" else "A"
    if grupos[outro]["atribuicao"]["desconhecidos"]:
        adversa = resultado["primaria_adversa"] = _estimativa(estratos, "primaria", minimo, limiar, favorecer=outro)
        if not _atingiu(adversa, vencedor, limiar):
            return acumular("desconhecidos_podem_mudar_decisao")
    if (agregado["fontes"].get("trafego" if ficha["agente"] == "atendente" else "sdr") != "disponivel"
            or any(agregado["fora_do_corte"].get(k) for k in ("atribuicao_ambigua", "revisao_indisponivel"))):
        return acumular("cobertura_de_atribuicao")
    if (agregado["fontes"].get("evidencias", "disponivel") != "disponivel"
            or any(v != {True} for v in revisoes.values())):
        return acumular("guardas_reprovadas" if any(False in v for v in revisoes.values())
                        else "guardas_sem_revisao")
    if vencedor == desafiante and piora_d7:
        return acumular("veto_qualidade_d7")
    return decidir("promover" if vencedor == desafiante else "derrota", "diferenca_minima_com_guardas",
                   favorece=vencedor)


def fechar_corte(livros, fichas, t0, fim, *, fontes=None):
    """Congela a ficha integral, o agregado e a decisão de cada revisão iniciada."""
    inicio, corte = M._data(t0), M._data(fim)
    if not inicio or not corte or corte < inicio:
        raise ValueError("janela de decisão inválida")
    fichas = deepcopy(fichas)
    janelas, encerradas = {}, set()
    for chave, ficha in fichas.items():
        comeco, real = map(EXP._data, (ficha["t0"], ficha["fim_real"]))
        if comeco is None or comeco > corte:
            continue
        prazo = EXP.fim_entrada(ficha)
        if real and real <= corte:
            prazo = min(prazo, real)
            encerradas.add(chave)
        # A seleção do período preserva toda a coorte da revisão que o intersecta.
        if prazo >= inicio or chave not in encerradas:
            janelas[chave] = comeco, prazo
    livros = {nome: tuple(linhas) for nome, linhas in livros.items()}
    inicio_agregado = min((inicio, *(p[0] for p in janelas.values())))
    agregado = M.agregar(livros, fichas, inicio_agregado.isoformat(), corte.isoformat(),
                         fontes=fontes, janelas_entrada=janelas)
    grupos, estratos = defaultdict(dict), defaultdict(list)
    for linha in agregado["grupos"]:
        grupos[linha["experimento_id"], linha["revisao"]][linha["variante_id"]] = linha
    for linha in agregado["estratos"]:
        estratos[linha["experimento_id"], linha["revisao"]].append(linha)
    revisoes = _revisoes_guardas(livros.get("evidencias", ()), corte)
    grupos_vazios = {b: M._resumo([]) for b in BRACOS}
    decisoes = [_decidir(fichas[k], grupos.get(k, grupos_vazios),
                         estratos[k], k in encerradas, revisoes, janelas[k], agregado)
                for k in sorted(janelas)]
    return dict(versao_corte=1, inicio_solicitado=inicio.isoformat(), agregado=agregado, decisoes=decisoes)
