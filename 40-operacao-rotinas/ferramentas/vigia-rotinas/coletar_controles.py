"""Concilia duas projeções independentes e grava a observação da janela."""
import argparse
from collections import Counter
from datetime import datetime, time, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

from coletar_anexos import carregar
from vigia_rotinas import catalogo, gravar, instante, minutos, unicos

OPAQUE = re.compile(r"[0-9a-f]{64}")
MAX_ITENS = 250_000
MAX_BYTES = 64 * 1024 * 1024


def anterior(rotina, janela):
    fuso = ZoneInfo(rotina["fuso"])
    dia = janela.astimezone(fuso).date()
    horario = list(minutos(rotina["horario"]))
    dias = rotina["dias"].split(",")
    for delta in range(8):
        data = dia - timedelta(days=delta)
        if dias == ["*"] or str(data.weekday()) in dias:
            for minuto in reversed(horario):
                candidato = datetime.combine(data, time(minuto // 60, minuto % 60), fuso)
                if candidato < janela:
                    return candidato
    raise ValueError("janela anterior ausente")


def omite_ids(rotina, janela, observado_em, completa, problemas):
    return dict(rotina=rotina, janela=janela.isoformat(), observado_em=observado_em.isoformat(),
                completa=completa, itens={
                    hashlib.sha256(motivo.encode()).hexdigest()[:16]: dict(motivo=motivo, n=n)
                    for motivo, n in sorted(problemas.items()) if n
                })


def ler_lado(path, rotina, lado, janela, inicio, obtida, provas):
    with path.open("rb") as f:
        dados = f.read(MAX_BYTES + 1)
    if len(dados) > MAX_BYTES:
        raise ValueError("projeção excede o limite de leitura")
    doc = json.loads(dados.decode("utf-8-sig"), object_pairs_hook=unicos)
    escopo = (doc["rotina"], doc["lado"], instante(doc["desde"]), instante(doc["janela"]))
    leitura = instante(doc["observado_em"])
    if (escopo != (rotina, lado, inicio, janela) or not janela <= leitura <= obtida
            or doc["completa"] is not True):
        raise ValueError("janela, lado ou cobertura da projeção inválidos")
    paginas = doc["paginas"]
    total = doc["total"]
    if not isinstance(paginas, list) or not paginas or type(total) is not int or not 0 <= total <= MAX_ITENS:
        raise ValueError("paginação inválida")
    vistos = {}
    for indice, pagina in enumerate(paginas, 1):
        if (type(pagina["numero"]) is not int or pagina["numero"] != indice
                or pagina["ultima"] is not (indice == len(paginas)) or not isinstance(pagina["itens"], list)
                or not pagina["itens"] and len(paginas) > 1):
            raise ValueError("cobertura da paginação inválida")
        for item in pagina["itens"]:
            ident, versao = item["id"], item["versao"]
            if not OPAQUE.fullmatch(ident) or not OPAQUE.fullmatch(versao) or ident in vistos:
                raise ValueError("id ou versão inválida ou duplicada")
            if lado == "origem":
                if not inicio < instante(item["devido_em"]) <= janela:
                    raise ValueError("obrigação fora do intervalo")
                vistos[ident] = versao
            else:
                evidencias = item["provas"]
                if (not isinstance(evidencias, dict) or not evidencias.keys() <= provas
                        or any(not OPAQUE.fullmatch(valor) for valor in evidencias.values())):
                    raise ValueError("prova fora do contrato")
                if not inicio < instante(item["efetivado_em"]) <= leitura:
                    raise ValueError("prova fora do intervalo de leitura")
                vistos[ident] = versao, evidencias
            if len(vistos) > total:
                raise ValueError("total menor que a leitura")
    if len(vistos) != total:
        raise ValueError("total maior que a leitura")
    return vistos


def conciliar(origem, destino, alternativas, vazio):
    problemas = Counter()
    if not origem and vazio != "sim":
        problemas["entrega obrigatória sem obrigação na origem"] += 1
    for ident, versao in origem.items():
        if ident not in destino:
            problemas["obrigação ausente no destino"] += 1
            continue
        recebida, provas = destino[ident]
        if recebida != versao:
            problemas["versão divergente no destino"] += 1
        elif not any(caminho <= provas.keys() for caminho in alternativas):
            problemas["entrega sem conjunto completo de provas"] += 1
    return problemas


def publicar(linha, janela, agora, evidencias, verificar):
    if janela.utcoffset() is None or janela.second or janela.microsecond:
        raise ValueError("janela inválida")
    local = janela.astimezone(ZoneInfo(linha["fuso"]))
    minutos_locais = local.hour * 60 + local.minute
    if (linha["adaptador"] not in {"conciliar", "anexos", "importacoes"} or linha["modo"] not in {"vigiar", "mapear"}
            or minutos_locais not in minutos(linha["horario"])
            or linha["dias"] != "*" and str(local.weekday()) not in linha["dias"].split(",")):
        raise ValueError("janela fora da agenda")
    limite = janela + timedelta(minutes=int(linha["tolerancia_min"]))
    if not janela <= agora <= limite:
        raise ValueError("coleta fora da tolerância")
    rotina = linha["id"]
    chave = janela.astimezone(timezone.utc).strftime("%Y%m%dT%H%MZ")
    arquivo = evidencias / rotina / chave / "observacao.json"
    try:
        problemas = verificar()
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        obs = omite_ids(rotina, janela, agora, False, {})
        gravar(arquivo, json.dumps(obs, ensure_ascii=False))
        raise ValueError("leitura incompleta da origem ou do destino") from None
    obs = omite_ids(rotina, janela, agora, True, problemas)
    gravar(arquivo, json.dumps(obs, ensure_ascii=False))
    return arquivo


def coletar(linha, alternativas, janela, agora, origem, destino, evidencias):
    inicio = anterior(linha, janela)
    alternativas = [set(caminho) for caminho in alternativas]

    def verificar():
        if not alternativas or any(not chaves for chaves in alternativas):
            raise ValueError("perfil sem provas")
        if origem.samefile(destino):
            raise ValueError("origem e destino devem ser independentes")
        provas = set.union(*alternativas)
        esperado = ler_lado(origem, linha["id"], "origem", janela, inicio, agora, provas)
        efetivo = ler_lado(destino, linha["id"], "destino", janela, inicio, agora, provas)
        return conciliar(esperado, efetivo, alternativas, linha["vazio"])

    return publicar(linha, janela, agora, evidencias, verificar)


def main():
    pasta = Path(__file__).resolve().parent
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--catalogo", type=Path, default=pasta / "rotinas.tsv")
    p.add_argument("--perfis", type=Path, required=True)
    p.add_argument("--rotina", required=True)
    p.add_argument("--janela", type=instante, required=True)
    p.add_argument("--origem", type=Path, required=True)
    p.add_argument("--destino", type=Path, required=True)
    p.add_argument("--evidencias", type=Path, required=True)
    args = p.parse_args()
    try:
        linha = next(r for r in catalogo(args.catalogo) if r["id"] == args.rotina)
        perfil = carregar(args.perfis)[args.rotina]
        print(coletar(linha, perfil, args.janela, datetime.now(timezone.utc),
                       args.origem, args.destino, args.evidencias))
    except (OSError, StopIteration, ValueError, KeyError, TypeError):
        p.exit(1, "coleta sem prova completa\n")


if __name__ == "__main__":
    main()
