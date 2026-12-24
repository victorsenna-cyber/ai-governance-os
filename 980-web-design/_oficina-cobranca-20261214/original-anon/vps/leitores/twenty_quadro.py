"""Quadro dos orçamentos com menos campos e Valor em real (promessas à Qxvend na call de 18/11). Sem argumentos, só confere.

  python3 twenty_quadro.py            mostra o que mudaria
  python3 twenty_quadro.py aplicar    grava a cópia do estado atual em ~/backups-crm/ e aplica; relê e confere
  python3 twenty_quadro.py desfazer <cópia.json>   volta o que a cópia guardou

Moeda: o Valor é o campo padrão do Twenty renomeado e ficou com o padrão de fábrica (USD); passa a nascer em BRL,
como o Frete. Quadro: em toda visão em quadro dos orçamentos, o cartão mostra o nome e só Empresa, Valor, Próximo
contato, Prazo de entrega e Criado por (este por ordem do Qxasse de 27/11, ORD-02); os campos de classificação da
venda (CAMPOS_VENDA) entram no cartão quando existirem. O resto fica oculto, não apagado.
"""
import argparse
import json
import os
import sys
import time

from crm_twenty import CAMPOS_VENDA, carregar_env, chave_crm
from twenty_vendas import metadata

MOEDA_BRL = {"amountMicros": None, "currencyCode": "'BRL'"}
CARTAO = ("company", "amount", "proximoContato", "prazoEntrega", "createdBy")


def ler(gql):
    dados = gql("{objects(paging:{first:100}){edges{node{id nameSingular labelIdentifierFieldMetadataId "
                "fields(paging:{first:200}){pageInfo{hasNextPage} edges{node{id name type defaultValue isActive}}}}}}}")
    obj = next((e["node"] for e in dados["objects"]["edges"] if e["node"]["nameSingular"] == "opportunity"), None)
    if not obj or obj["fields"]["pageInfo"]["hasNextPage"]:
        raise RuntimeError("Objeto de orçamentos ausente ou lido pela metade")
    campos = {e["node"]["name"]: e["node"] for e in obj["fields"]["edges"]}
    visoes = gql("query($o:String!){getViews(objectMetadataId:$o){id name type "
                 "viewFields{id fieldMetadataId isVisible position}}}", {"o": obj["id"]})["getViews"]
    return obj, campos, [v for v in visoes if v["type"] == "KANBAN"]


def no_cartao(obj, campos):
    nomes = list(CARTAO) + [n for n, _, _ in CAMPOS_VENDA.values()]
    faltam = [n for n in CARTAO if not (campos.get(n) or {}).get("isActive")]
    if faltam:
        raise RuntimeError("Campos do cartão ausentes no CRM: " + ", ".join(faltam))
    ids = [obj["labelIdentifierFieldMetadataId"]] + [campos[n]["id"] for n in nomes if (campos.get(n) or {}).get("isActive")]
    return list(dict.fromkeys(ids))


def plano(obj, campos, quadros):
    """[(operação, alvo, dados)]: o que falta para o estado pedido. Vazio = já está."""
    ops = []
    valor = campos.get("amount")
    if not valor or valor["type"] != "CURRENCY":
        raise RuntimeError("Campo Valor (amount) ausente ou fora do tipo moeda")
    if (valor.get("defaultValue") or {}).get("currencyCode") != MOEDA_BRL["currencyCode"]:
        ops.append(("moeda", valor["id"], MOEDA_BRL))
    if not quadros:
        raise RuntimeError("Nenhuma visão em quadro dos orçamentos")
    visiveis = no_cartao(obj, campos)
    for v in quadros:
        existentes = {f["fieldMetadataId"]: f for f in v["viewFields"]}
        for pos, fid in enumerate(visiveis):
            f = existentes.get(fid)
            if not f:
                ops.append(("criar", v["id"], {"fieldMetadataId": fid, "isVisible": True, "position": pos}))
            elif not f["isVisible"] or f["position"] != pos:
                ops.append(("alterar", f["id"], {"isVisible": True, "position": pos}))
        for fid, f in existentes.items():
            if fid not in visiveis and f["isVisible"]:
                ops.append(("alterar", f["id"], {"isVisible": False}))
    return ops


def mudar_campo(gql, id_campo, dados):
    # Twenty desta VPS: updateViewField(input:{id, update}); a forma (id:, input:) é recusada.
    gql("mutation($i:UpdateViewFieldInput!){updateViewField(input:$i){id}}", {"i": {"id": id_campo, "update": dados}})


def aplicar(gql, ops):
    for op, alvo, dados in ops:
        if op == "moeda":
            gql("mutation($i:UpdateOneFieldMetadataInput!){updateOneField(input:$i){id defaultValue}}",
                {"i": {"id": alvo, "update": {"defaultValue": dados}}})
        elif op == "criar":
            gql("mutation($i:CreateViewFieldInput!){createViewField(input:$i){id}}", {"i": {"viewId": alvo, **dados}})
        else:
            mudar_campo(gql, alvo, dados)


def copia(campos, quadros):
    return {"amount": {"id": campos["amount"]["id"], "defaultValue": campos["amount"].get("defaultValue")},
            "viewFields": [{"id": f["id"], "isVisible": f["isVisible"], "position": f["position"]}
                           for v in quadros for f in v["viewFields"]]}


def desfazer(gql, guardado):
    gql("mutation($i:UpdateOneFieldMetadataInput!){updateOneField(input:$i){id}}",
        {"i": {"id": guardado["amount"]["id"], "update": {"defaultValue": guardado["amount"]["defaultValue"]}}})
    for f in guardado["viewFields"]:
        mudar_campo(gql, f["id"], {"isVisible": f["isVisible"], "position": f["position"]})
    conhecidos = {f["id"] for f in guardado["viewFields"]}
    for v in ler(gql)[2]:          # campo que o aplicar criou no quadro: não estava na cópia, volta a ficar oculto
        for f in v["viewFields"]:
            if f["id"] not in conhecidos and f["isVisible"]:
                mudar_campo(gql, f["id"], {"isVisible": False})


def executar(gql, modo, destino=None):
    obj, campos, quadros = ler(gql)
    ops = plano(obj, campos, quadros)
    for op, alvo, dados in ops:
        print(op, alvo, json.dumps(dados, ensure_ascii=False))
    if modo == "seco" or not ops:
        print("Nada a mudar." if not ops else f"{len(ops)} mudança(s) pendente(s).")
        return ops
    if destino:
        os.makedirs(os.path.dirname(destino), mode=0o700, exist_ok=True)
        with open(destino, "w", encoding="utf-8") as arq:
            json.dump(copia(campos, quadros), arq, ensure_ascii=False, indent=1)
        print("Cópia do estado anterior:", destino)
    aplicar(gql, ops)
    if plano(*ler(gql)):
        raise RuntimeError("Twenty não confirmou o quadro e a moeda pedidos")
    print(f"Aplicado e conferido: {len(ops)} mudança(s).")
    return ops


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("modo", choices=("seco", "aplicar", "desfazer"), default="seco", nargs="?")
    p.add_argument("copia", nargs="?")
    a = p.parse_args()
    carregar_env()
    chave = chave_crm()

    def gql(query, variables=None):
        return metadata(chave, query, variables)

    try:
        if a.modo == "desfazer":
            desfazer(gql, json.load(open(a.copia, encoding="utf-8")))
            print("Desfeito pela cópia", a.copia)
            return
        destino = os.path.expanduser(time.strftime("~/backups-crm/quadro-%Y%m%d-%H%M%S.json"))
        executar(gql, a.modo, destino if a.modo == "aplicar" else None)
    except RuntimeError as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
