"""Oportunidade em vez de Orçamento, e duas etapas a menos no funil (call de 03/12 com a Qxvend, P-JD-07). Sem argumentos, só confere.

  python3 etapas_oportunidade.py                       mostra o estado e o que mudaria (não grava nada)
  python3 etapas_oportunidade.py --aplicar             guarda a cópia em ~/backups-crm/, move os cartões, tira as
                                                       duas etapas do select e troca o rótulo; relê e confere
  python3 etapas_oportunidade.py --desfazer <cópia.json>   recoloca etapas e rótulo; os cartões voltam pela cópia

O que muda no Twenty:
  * objeto opportunity: rótulo Orçamento/Orçamentos → Oportunidade/Oportunidades (o CRM guarda também o lead que
    ainda não virou orçamento: «vou mudar o nome novamente no sistema para sair de orçamento e colocar oportunidade»);
  * campo stage: saem MONTANDO_ORCAMENTO e FATURA_PAGAMENTO («ou ele está montado, ou ele não está»; fechar não pode
    depender de confirmar banco). Antes, os cartões delas vão para a vizinha do mesmo bloco (crm_twenty.RETIRADAS):
    Montando orçamento → Entender o pedido · Fatura e pagamento → Pedido fechado. Nenhum cartão se perde.

Ordem: mover primeiro, tirar a opção depois (se o Twenty aceitasse tirar opção com cartão nela, o cartão ficaria sem
etapa). Idempotente: o plano sai do estado lido; rodar de novo com tudo feito não muda nada.
Roteiro de publicação: PUBLICAR-ETAPAS.md.
"""
import argparse
import json
import os
import re
import sys
import time

from crm_twenty import CRM, RETIRADAS, carregar_env, chave_crm, http

ROTULOS = {"labelSingular": "Oportunidade", "labelPlural": "Oportunidades"}
VALOR = re.compile(r"^[A-Z][A-Z0-9_]*$")     # valor de etapa vai literal na mutação: só o formato de enum


# ── Leitura ──────────────────────────────────────────────────────────────────────────────
def ler_objeto(meta):
    dados = meta("{objects(paging:{first:100}){edges{node{id nameSingular labelSingular labelPlural "
                 "fields(paging:{first:200}){pageInfo{hasNextPage} edges{node{id name type options defaultValue isActive}}}}}}}")
    obj = next((e["node"] for e in dados["objects"]["edges"] if e["node"]["nameSingular"] == "opportunity"), None)
    if not obj or obj["fields"]["pageInfo"]["hasNextPage"]:
        raise RuntimeError("Objeto opportunity ausente ou lido pela metade")
    etapa = next((e["node"] for e in obj["fields"]["edges"] if e["node"]["name"] == "stage"), None)
    if not etapa or etapa["type"] != "SELECT" or not etapa.get("options"):
        raise RuntimeError("Campo stage ausente ou fora do tipo seleção")
    return obj, etapa


def listar_cartoes(dados):
    """Todos os cartões ativos (a API GraphQL não devolve os da lixeira): [{id, name, stage}]."""
    saida, cursor = [], None
    while True:
        j = dados("query($c:String){opportunities(first:200,after:$c){edges{node{id name stage}} "
                  "pageInfo{hasNextPage endCursor}}}", {"c": cursor})["opportunities"]
        saida += [e["node"] for e in j["edges"]]
        pi = j["pageInfo"]
        if not pi["hasNextPage"]:
            return saida
        if not j["edges"] or not pi.get("endCursor") or pi["endCursor"] == cursor:
            raise RuntimeError("Paginação incompleta nos cartões")
        cursor = pi["endCursor"]


def ler(meta, dados):
    obj, etapa = ler_objeto(meta)
    return obj, etapa, listar_cartoes(dados)


# ── Plano ────────────────────────────────────────────────────────────────────────────────
def sem_aspas(v):
    return v.strip("'") if isinstance(v, str) else v


def plano(obj, etapa, cartoes):
    """O que falta para o estado pedido. Tudo vazio/None = já está."""
    valores = [o["value"] for o in etapa["options"]]
    faltam = [para for de, para in RETIRADAS.items() if de in valores and para not in valores]
    if faltam:
        raise RuntimeError("Etapa de destino ausente no select: " + ", ".join(faltam))
    mover = [{"id": c["id"], "nome": c.get("name") or "(sem nome)", "de": c["stage"], "para": RETIRADAS[c["stage"]]}
             for c in cartoes if c.get("stage") in RETIRADAS]
    opcoes = None
    if any(v in RETIRADAS for v in valores):
        restantes = sorted((o for o in etapa["options"] if o["value"] not in RETIRADAS), key=lambda o: o.get("position", 0))
        opcoes = [dict(o, position=i) for i, o in enumerate(restantes)]
    padrao = None
    if sem_aspas(etapa.get("defaultValue")) in RETIRADAS:
        padrao = "'" + RETIRADAS[sem_aspas(etapa["defaultValue"])] + "'"
    rotulos = {k: v for k, v in ROTULOS.items() if obj.get(k) != v} or None
    return {"mover": mover, "opcoes": opcoes, "padrao": padrao, "rotulos": rotulos}


def vazio(p):
    return not p["mover"] and p["opcoes"] is None and p["padrao"] is None and p["rotulos"] is None


def mostrar(obj, etapa, cartoes, p):
    print(f"Objeto: {obj.get('labelSingular')} / {obj.get('labelPlural')}"
          + (f"  →  {ROTULOS['labelSingular']} / {ROTULOS['labelPlural']}" if p["rotulos"] else "  (já está)"))
    conta = {}
    for c in cartoes:
        conta[c.get("stage")] = conta.get(c.get("stage"), 0) + 1
    print(f"Etapas do select (padrão {etapa.get('defaultValue')}) e cartões ativos em cada uma ({len(cartoes)} no total):")
    for o in sorted(etapa["options"], key=lambda o: o.get("position", 0)):
        marca = f"  · SAI → {RETIRADAS[o['value']]}" if o["value"] in RETIRADAS else ""
        print(f"  {o['value']:<20} {o.get('label', ''):<34} {conta.pop(o['value'], 0):>4}{marca}")
    for v, n in conta.items():
        print(f"  {str(v):<20} {'(fora do select)':<34} {n:>4}" + (f"  · MOVE → {RETIRADAS[v]}" if v in RETIRADAS else ""))
    print(f"Cartões a mover: {len(p['mover'])}")
    for m in p["mover"]:
        print(f"  {m['id']}  {m['nome']}  {m['de']} → {m['para']}")
    if p["opcoes"] is not None:
        print("Select stage: tirar " + ", ".join(v for v in RETIRADAS if v in [o["value"] for o in etapa["options"]]))
    if p["padrao"]:
        print(f"Padrão do stage: {etapa.get('defaultValue')} → {p['padrao']}")


# ── Escrita ──────────────────────────────────────────────────────────────────────────────
def mover(dados, chave, de, para):
    """Só move se o cartão ainda estiver em `de` (filtro no servidor): seguro contra edição concorrente e repetição."""
    if not (VALOR.match(de) and VALOR.match(para)):
        raise RuntimeError("Valor de etapa fora do formato")
    r = dados("mutation($id:UUID!){r:updateOpportunities(filter:{id:{eq:$id},stage:{eq:" + de + "}},"
              "data:{stage:" + para + "}){id stage}}", {"id": chave})["r"]
    return bool(r)


def mudar_campo(meta, id_campo, update):
    meta("mutation($i:UpdateOneFieldMetadataInput!){updateOneField(input:$i){id}}", {"i": {"id": id_campo, "update": update}})


def mudar_objeto(meta, id_obj, update):
    meta("mutation($i:UpdateOneObjectInput!){updateOneObject(input:$i){id}}", {"i": {"id": id_obj, "update": update}})


def gravar_copia(destino, copia):
    if destino:
        os.makedirs(os.path.dirname(destino), mode=0o700, exist_ok=True)
        with open(destino, "w", encoding="utf-8") as arq:
            json.dump(copia, arq, ensure_ascii=False, indent=1)


def executar(meta, dados, modo, destino=None):
    obj, etapa, cartoes = ler(meta, dados)
    p = plano(obj, etapa, cartoes)
    mostrar(obj, etapa, cartoes, p)
    if modo == "conferir" or vazio(p):
        print("Nada a mudar." if vazio(p) else "Só conferido: nada foi gravado (use --aplicar).")
        return p
    copia = {"objeto": {"id": obj["id"], "labelSingular": obj.get("labelSingular"), "labelPlural": obj.get("labelPlural")},
             "stage": {"id": etapa["id"], "options": etapa["options"], "defaultValue": etapa.get("defaultValue")},
             "movidos": []}
    gravar_copia(destino, copia)
    if destino:
        print("Cópia do estado anterior:", destino)
    # 1. cartões: até três passadas (um cartão pode cair numa etapa retirada enquanto o script roda)
    pendentes = p["mover"]
    for _ in range(3):
        for m in pendentes:
            if mover(dados, m["id"], m["de"], m["para"]):
                copia["movidos"].append({"id": m["id"], "de": m["de"], "para": m["para"]})
            else:
                print(f"  {m['id']} mudou de etapa durante a rodada: não movido")
        gravar_copia(destino, copia)
        pendentes = plano(obj, etapa, listar_cartoes(dados))["mover"]
        if not pendentes:
            break
    else:
        raise RuntimeError(f"{len(pendentes)} cartão(ões) ainda nas etapas retiradas: o select não foi mexido")
    print(f"Cartões movidos: {len(copia['movidos'])}")
    # 2. metadado: só depois de nenhum cartão nas etapas retiradas
    update = {}
    if p["opcoes"] is not None:
        update["options"] = p["opcoes"]
    if p["padrao"]:
        update["defaultValue"] = p["padrao"]
    if update:
        mudar_campo(meta, etapa["id"], update)
    if p["rotulos"]:
        mudar_objeto(meta, obj["id"], p["rotulos"])
    if not vazio(plano(*ler(meta, dados))):
        raise RuntimeError("Twenty não confirmou as etapas e o rótulo pedidos (a cópia permite desfazer)")
    print("Aplicado e conferido.")
    return p


def desfazer(meta, dados, guardado):
    obj, etapa = ler_objeto(meta)
    st = guardado["stage"]
    if etapa["id"] != st["id"] or obj["id"] != guardado["objeto"]["id"]:
        raise RuntimeError("A cópia é de outro objeto ou campo")
    update = {}
    if [o["value"] for o in etapa["options"]] != [o["value"] for o in st["options"]]:
        update["options"] = st["options"]
    if etapa.get("defaultValue") != st["defaultValue"]:
        update["defaultValue"] = st["defaultValue"]
    if update:                                   # primeiro as opções: o cartão só volta para etapa que existe
        mudar_campo(meta, st["id"], update)
    rotulos = {k: guardado["objeto"][k] for k in ROTULOS if obj.get(k) != guardado["objeto"][k]}
    if rotulos:
        mudar_objeto(meta, obj["id"], rotulos)
    voltaram = sum(mover(dados, m["id"], m["para"], m["de"]) for m in guardado["movidos"])
    print(f"Etapas e rótulo restaurados; cartões de volta: {voltaram} de {len(guardado['movidos'])}"
          + (" (os demais mudaram de etapa depois do aplicar e ficam onde estão)" if voltaram < len(guardado["movidos"]) else ""))
    return voltaram


# ── Twenty real ──────────────────────────────────────────────────────────────────────────
def api(chave, rota):
    def gql(query, variables=None):
        resposta, _ = http("POST", CRM.removesuffix("/rest") + rota,
                           {"Authorization": "Bearer " + chave, "Content-Type": "application/json"},
                           {"query": query, "variables": variables or {}}, tentativas=1)
        if resposta.get("errors"):
            # script de administrador, no terminal: a mensagem do Twenty diz qual hipótese da API falhou
            raise RuntimeError(f"Twenty recusou ({rota}): " + str(resposta["errors"][0].get("message"))[:300])
        return resposta["data"]
    return gql


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--conferir", action="store_true", help="padrão: só lê")
    g.add_argument("--aplicar", action="store_true")
    g.add_argument("--desfazer", metavar="COPIA_JSON")
    a = p.parse_args()
    carregar_env()
    chave = chave_crm()
    meta, dados = api(chave, "/metadata"), api(chave, "/graphql")
    try:
        if a.desfazer:
            with open(a.desfazer, encoding="utf-8") as arq:
                guardado = json.load(arq)
            desfazer(meta, dados, guardado)
            return
        destino = os.path.expanduser(time.strftime("~/backups-crm/etapas-%Y%m%d-%H%M%S.json"))
        executar(meta, dados, "aplicar" if a.aplicar else "conferir", destino if a.aplicar else None)
    except RuntimeError as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
