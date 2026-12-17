"""Configuração dos campos comerciais do Twenty. Sem argumentos, só confere."""
import argparse

from crm_twenty import CAMPOS_VENDA, CRM, carregar_env, chave_crm, crm_todos, http

# 06/12/2026: o objeto volta a se chamar Oportunidade/Oportunidades (etapas_oportunidade.py); os nomes antigos ficam
VISOES = {"By Stage", "Por etapa", "All {objectLabelPlural}", "All Orçamentos", "Todos os orçamentos",
          "All Oportunidades", "Todas as oportunidades"}


def metadata(chave, query, variables=None):
    resposta, _ = http(
        "POST", CRM.removesuffix("/rest") + "/metadata",
        {"Authorization": "Bearer " + chave, "Content-Type": "application/json"},
        {"query": query, "variables": variables or {}}, tentativas=1,
    )
    if resposta.get("errors"):
        raise RuntimeError("Twenty recusou a operação de metadados")
    return resposta["data"]


def oportunidade(gql):
    dados = gql("{objects(paging:{first:100}){edges{node{id nameSingular "
                "fields(paging:{first:200}){pageInfo{hasNextPage} edges{node{id name label type options defaultValue isNullable isActive}}}}}}}")
    for item in dados["objects"]["edges"]:
        obj = item["node"]
        if obj["nameSingular"] == "opportunity":
            if obj["fields"]["pageInfo"]["hasNextPage"]:
                raise RuntimeError("Leitura parcial dos metadados da oportunidade")
            return obj["id"], {e["node"]["name"]: e["node"] for e in obj["fields"]["edges"]}
    raise RuntimeError("Objeto de oportunidade ausente")


def plano(campos, modo):
    for nome, rotulo, escolhas in CAMPOS_VENDA.values():
        opcoes = [{"value": valor, "label": texto, "color": "gray", "position": pos}
                  for pos, (valor, texto) in enumerate(escolhas.items())]
        campo = campos.get(nome)
        if not campo:
            if modo in ("obrigar", "opcional"):
                raise RuntimeError("Campo comercial ainda ausente: " + nome)
            yield nome, {"name": nome, "label": rotulo, "type": "SELECT",
                         "options": opcoes, "isNullable": True}, None
            continue
        atuais = {o["value"]: o["label"] for o in (campo.get("options") or [])}
        if (campo["type"] != "SELECT" or not campo["isActive"] or campo["label"] != rotulo
                or campo.get("defaultValue") is not None or atuais != escolhas):
            raise RuntimeError("Definição existente diverge para " + nome)
        if modo in ("obrigar", "opcional") and campo["isNullable"] != (modo == "opcional"):
            yield nome, {"isNullable": modo == "opcional"}, campo["id"]


def incompletos(cartoes):
    return sum(any(o.get(nome) not in opcoes for nome, _, opcoes in CAMPOS_VENDA.values()) for o in cartoes)


def configurar(gql, listar_cartoes, modo):
    obj, campos = oportunidade(gql)
    operacoes = list(plano(campos, modo))
    if modo in ("seco", "obrigar"):
        faltam = incompletos(listar_cartoes())
        print(f"Cartões ativos sem classificação completa: {faltam}")
        if modo == "obrigar" and faltam:
            raise RuntimeError("Preencha a classificação histórica antes de tornar obrigatória")
    for nome, dados, id_campo in operacoes:
        print(("Criar " if not id_campo else "Alterar obrigatoriedade de ") + nome)
        if modo == "seco":
            continue
        if id_campo:
            gql("mutation($i:UpdateOneFieldMetadataInput!){updateOneField(input:$i){id isNullable}}",
                {"i": {"id": id_campo, "update": dados}})
        else:
            gql("mutation($i:CreateOneFieldMetadataInput!){createOneField(input:$i){id name}}",
                {"i": {"field": {"objectMetadataId": obj, **dados}}})
    if modo != "seco":
        _, atuais = oportunidade(gql)
        if list(plano(atuais, modo)):
            raise RuntimeError("Twenty não confirmou a configuração solicitada")
    if modo == "instalar":
        exibir(gql, obj, atuais)


def exibir(gql, objeto, campos):
    responsavel = next((nome for nome in ("owner", "responsavel", "assignee")
                        if campos.get(nome, {}).get("isActive")), None)
    nomes = ("createdBy", responsavel, *(nome for nome, _, _ in CAMPOS_VENDA.values()))
    if any(not campos.get(nome, {}).get("isActive") for nome in nomes):
        raise RuntimeError("Campos de autoria, responsável ou classificação indisponíveis nas visões")
    dados = gql("query($o:String!){getViews(objectMetadataId:$o){id name type "
                "viewFields{id fieldMetadataId isVisible position}}}", {"o": objeto})
    visoes = [v for v in dados["getViews"] if v["name"] in VISOES and v["type"] in ("TABLE", "KANBAN")]
    # 01/12/2026: no CRM da Qxfaby há três quadros com nome do funil (Por etapa e dois «Todos os orçamentos», nascidos na
    # call de 18/11); vale para todos, em vez de parar por ambiguidade. Falta de lista ou de quadro ainda para.
    if {v["type"] for v in visoes} != {"KANBAN", "TABLE"}:
        raise RuntimeError("Lista ou quadro padrão do funil ausente")
    for visao in visoes:
        # o cartão do quadro fica enxuto (twenty_quadro.py, promessa à Qxvend de 18/11): autoria e classificação, sem o
        # responsável, que vai só na lista
        alvo = nomes if visao["type"] == "TABLE" else tuple(n for n in nomes if n != responsavel)
        existentes = {f["fieldMetadataId"]: f for f in visao["viewFields"]}
        posicao = max((f["position"] for f in existentes.values()), default=-1) + 1
        for nome in alvo:
            campo = campos[nome]["id"]
            atual = existentes.get(campo)
            if atual and not atual["isVisible"]:
                # Twenty desta VPS: updateViewField(input:{id, update}); a forma (id:, input:) é recusada
                gql("mutation($i:UpdateViewFieldInput!){updateViewField(input:$i){id isVisible}}",
                    {"i": {"id": atual["id"], "update": {"isVisible": True}}})
            if not atual:
                gql("mutation($i:CreateViewFieldInput!){createViewField(input:$i){id isVisible}}",
                    {"i": {"viewId": visao["id"], "fieldMetadataId": campo, "isVisible": True, "position": posicao}})
                posicao += 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modo", choices=("seco", "instalar", "obrigar", "opcional"), default="seco", nargs="?")
    modo = parser.parse_args().modo
    carregar_env()
    chave = chave_crm()

    def gql(query, variables=None):
        return metadata(chave, query, variables)

    try:
        configurar(gql, lambda: crm_todos(chave, "opportunities"), modo)
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from None


if __name__ == "__main__":
    main()
