"""Confere saldo devido por grupo e o recibo correspondente no mensageiro."""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import importlib
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

from leitores_trabalho import chave_local, recebimento, registros
from leitores_vigia import data, digest, exportar, item_destino, item_origem, ler_json
from vigia_rotinas import catalogo, instante

ROTINA = "atendente-saldo"
FATOS = ("franquia", "usados_mes", "restantes", "respostas_restantes", "pontos_por_resposta",
         "pontos_por_peca", "renova", "conta_bateu")
# 17/12/2026 (T-2026-12-16-536): o mensageiro só aceita evento em grupo admitido pela escuta 044 (o retrato publicado ao
# lado do atendente.json, `escuta.GRUPOS_ATIVOS`); grupo fora dele (pasta «- prospect», fase fora) recusa com «evento exige
# conversa autorizada» todo dia, e o vigia cobrava essa obrigação que não existe (FALTOU de 26/11 a 16/12).
GRUPOS_ATIVOS = Path(".cache") / "grupos-ativos-044.json"


def grupos_admitidos(config):
    dados = ler_json(Path(config).parent / GRUPOS_ATIVOS)
    if not isinstance(dados, dict):
        raise ValueError("retrato da escuta ilegível")
    return set(dados)


def chaves(chave, dia, conta, grupo):
    return digest(ROTINA, dia, conta, grupo, chave=chave), digest("saldo-grupo", dia, conta, grupo, chave=chave)


def grupos_devidos(cfg, estado, api, janela, agora, fuso, origem_gasto, admitidos):
    local = janela.astimezone(fuso)
    dia = local.date()
    carteira = cfg["carteira"]
    saldo = carteira["saldo_grupo"]
    if not saldo.get("ligado"):
        return
    if int(saldo.get("hora", 19)) != local.hour or agora.astimezone(fuso).date() != dia:
        raise ValueError("janela do vigia diverge da configuração efetiva")
    raizes = set(carteira["raizes_conta"])
    por_conta = defaultdict(list)
    for c in cfg["conversas"]:
        conta, grupo = c.get("conta") or "", str(c.get("jid") or "")
        if (c.get("ligado") and grupo.endswith("@g.us") and grupo in admitidos and conta.split("/")[0] in raizes
                and (c.get("perfil") or "cliente") == "cliente" and c.get("saldo_no_grupo", True)):
            por_conta[conta].append(c)

    ultimas = {}
    for x in estado["_trocas"]:
        em = data(x["ts"]).astimezone(fuso)
        if em.date() == dia and em <= local and x["conta"] in por_conta:
            if x["conta"] not in ultimas or em >= ultimas[x["conta"]][0]:
                ultimas[x["conta"]] = (em, x.get("nome"))
    for conta, grupos in sorted(por_conta.items()):
        ficha = api.ler_ficha(conta, cfg)
        if not isinstance(ficha, dict):
            raise ValueError("ficha da carteira indisponível")
        if ficha.get("perfil", "cliente") != "cliente" or ficha.get("saldo_no_grupo") is False:
            continue
        if saldo.get("so_com_uso", True) and not ficha.get("saldo_todo_dia"):
            e = api.estado_pontos(ficha.get("conta") or conta, ficha, cfg, origem=origem_gasto)
            if e["usados_hoje"] <= 0:
                continue
        nome = ultimas.get(conta, (None, None))[1]
        alvo = next((c for c in grupos if c.get("nome") == nome), grupos[0])
        yield conta, alvo["jid"]


def origem(cfg, estado, api, janela, agora, fuso, origem_gasto, chave, admitidos):
    dia = janela.astimezone(fuso).date().isoformat()
    for conta, grupo in grupos_devidos(cfg, estado, api, janela, agora, fuso, origem_gasto, admitidos):
        ident, versao = chaves(chave, dia, conta, grupo)
        yield item_origem(ident, versao, janela)


def destino(fila, janela, agora, fuso, chave):
    dia = janela.astimezone(fuso).date().isoformat()
    vistos = {}
    for item in registros(fila):
        evento = item.get("evento_044f") or {}
        if evento.get("tipo") != "saldo" or evento.get("referencia") != dia:
            continue
        em = recebimento(item, agora)
        conta, grupo = item.get("conta"), item.get("para")
        fatos = evento.get("fatos") or {}
        if not em or em < janela or not conta or not isinstance(grupo, str) or not grupo.endswith("@g.us"):
            continue
        if any(k not in fatos for k in FATOS):
            raise ValueError("recibo de saldo sem os fatos do dia")
        ident, versao = chaves(chave, dia, conta, grupo)
        provas = {"saldo_do_dia": digest({k: fatos[k] for k in FATOS}, chave=chave),
                  "recibo_no_grupo": digest(item["resposta_id"], chave=chave)}
        if ident not in vistos or em < vistos[ident][0]:
            vistos[ident] = em, item_destino(ident, versao, em, provas)
    yield from (v[1] for v in vistos.values())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("lado", choices=("origem", "destino"))
    p.add_argument("--config", type=Path)
    p.add_argument("--estado", type=Path)
    p.add_argument("--ferramentas", type=Path)
    p.add_argument("--origem-gasto", default="producao")
    p.add_argument("--fila", type=Path)
    p.add_argument("--janela", required=True, type=instante)
    p.add_argument("--saida", required=True, type=Path)
    p.add_argument("--catalogo", type=Path, default=Path(__file__).with_name("rotinas.tsv"))
    args = p.parse_args()
    if not (args.fila if args.lado == "destino" else args.config and args.estado and args.ferramentas):
        p.error("informe os arquivos e o diretório de ferramentas para a ponta escolhida")
    try:
        linha = next(r for r in catalogo(args.catalogo) if r["id"] == ROTINA)
        fuso = ZoneInfo(linha["fuso"])

        def ler(_, j, a):
            chave = chave_local("vigia-chave-opaca")
            if args.lado == "destino":
                return destino(args.fila, j, a, fuso, chave)
            sys.path.insert(0, str(args.ferramentas.resolve()))
            api = importlib.import_module("atendimento")
            return origem(ler_json(args.config), ler_json(args.estado), api, j, a, fuso, args.origem_gasto, chave,
                          grupos_admitidos(args.config))

        agora = datetime.now(timezone.utc)
        print(exportar(linha, args.lado, args.janela, agora, args.saida, ler))
    except (OSError, StopIteration, OverflowError, ImportError, ValueError, KeyError, TypeError):
        p.exit(1, "leitor de saldo sem cobertura completa\n")


if __name__ == "__main__":
    main()
