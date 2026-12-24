"""Gravador das entregas no CRM (13/12/2026, call de 12/12 com a Qxvendd, ORD-01 e ORD-02 do Qxasse).

ORD-01 [10:21:23] «Observações em alguns campos específicos. Para o Crm ter esses detalhes de que foi entregue. Em tantas
quantidades, em tantos caminhões e tudo mais em tal data» → base do padrão de compra por cliente.
ORD-02 [10:26:36] «cada entrega num Card. E na hora que você clica, ela expande» · pedido dela [10:27:12]: os cartões
«como se fosse um calendário aqui com os dias da semana».

Fonte única: ops.entrega (o que se programa na tela Entregas). O CRM só recebe; entrega não se edita no Twenty.

  * objeto próprio no Twenty, «Entrega» (exceção registrada à regra do orcamento_twenty.py de não criar campo no CRM
    de produção: exceção 12/12/2026, ORD-01 e ORD-02, o objeto Entrega). Um registro por carga;
  * id determinístico: uuid5(id da entrega). Regravar atualiza, não duplica. Cancelada no sistema vira Situação
    «Cancelada»; nunca se apaga no CRM;
  * vínculo com a Empresa (ou a Pessoa) pelo id_crm do cliente no banco (com.cliente, o mesmo que o Ligar usa);
    sem id_crm, sem vínculo, e o nome do cliente fica no próprio registro;
  * Dia (Segunda … Sábado) só para a semana corrente: é o agrupamento do quadro «Semana» (os cartões em calendário).
    Entrega de outra semana fica sem Dia e continua na ficha da Empresa (o padrão de compra);
  * Caminhões = cargas da mesma programação (mesmo grupo).

    python3 entrega_twenty.py                       grava (cria ou atualiza o que mudou)
    python3 entrega_twenty.py --verificar           confere objeto, campos e mutações; não grava
    python3 entrega_twenty.py --criar-objeto        mostra o que falta criar no Twenty (objeto, campos, quadro)
    python3 entrega_twenty.py --criar-objeto aplicar   cria o que falta, relê e confere
"""
import json, os, sys, time
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID, uuid5

from crm_twenty import Banco, carregar_env, chave_crm, http
from ligar_twenty import Pendencia, Twenty
from twenty_vendas import metadata

OBJETO, PLURAL = "entrega", "entregas"
ESPACO = UUID("3b7e9d14-5a62-5c0f-9e81-2d4a6c8b1f07")       # fixo: muda o id de todas as entregas se mudar
JANELA_DIAS = int(os.environ.get("ENTREGA_JANELA_DIAS", "120"))   # entregas mais velhas que isto não se regravam
QUADRO = "Semana"

SITUACOES = {"a_entregar": "A entregar", "saiu": "Saiu", "entregue": "Entregue",
             "retirada_pendente": "Retirada pendente", "retirado": "Retirada", "cancelada": "Cancelada"}
MODOS = {"entrega": "Entrega", "retirada": "Retirada"}
DIAS = {"segunda": "Segunda", "terca": "Terça", "quarta": "Quarta", "quinta": "Quinta", "sexta": "Sexta",
        "sabado": "Sábado", "domingo": "Domingo"}
CHAVE_DIA = tuple(DIAS)                                     # weekday() 0..6

# (nome na API, rótulo, tipo, opções) — a ordem é a do cartão e da ficha
CAMPOS = (
    ("dataPrevista", "Data prevista", "DATE", None),
    ("dia", "Dia", "SELECT", DIAS),
    ("situacao", "Situação", "SELECT", SITUACOES),
    ("modo", "Modo", "SELECT", MODOS),
    ("cliente", "Cliente", "TEXT", None),
    ("veiculo", "Veículo", "TEXT", None),
    ("itens", "Itens", "TEXT", None),
    ("quantidadeTotal", "Quantidade total", "NUMBER", None),
    ("caminhoes", "Caminhões", "NUMBER", None),
    ("montaComMunck", "Monta com Munck", "BOOLEAN", None),
    ("cidade", "Cidade", "TEXT", None),
    ("dataDesfecho", "Data do desfecho", "DATE", None),
    ("programadoPor", "Programado por", "TEXT", None),
    ("chave", "Chave no sistema", "TEXT", None),
)
CARTAO = ("cliente", "veiculo", "itens", "situacao")         # o que o cartão do quadro mostra
RELACOES = (("company", "companyId", "Empresa"), ("person", "personId", "Pessoa"))
SELECAO_ENTREGA = ("id,cliente,cliente_id,cidade,produto,quantidade,veiculo,modo,montagem,status,desfecho,"
                   "data_prevista,data_saida,grupo,itens,criado_por,marcada_em,origem")


def chave_entrega(id_entrega):
    if id_entrega in (None, ""):
        raise Pendencia("Entrega sem id")
    return str(uuid5(ESPACO, "entrega|" + str(id_entrega)))


def _num(v):
    try:
        d = Decimal(str(v))
    except Exception:
        return None
    return d if d.is_finite() else None


def _qtd_txt(d):
    return format(d.normalize(), "f").replace(".", ",")


def itens_de(e):
    """[(quantidade Decimal | None, produto)] de uma carga: a lista `itens` da tela ou o produto/quantidade antigos."""
    saida = []
    for i in e.get("itens") or []:
        if isinstance(i, dict) and (i.get("produto") or "").strip():
            saida.append((_num(i.get("quantidade")), i["produto"].strip()))
    if saida:
        return saida
    produto = (e.get("produto") or "").strip()
    if not produto:
        return []
    partes = [p.strip() for p in produto.split(" + ") if p.strip()]
    if len(partes) == 1:
        return [(_num(e.get("quantidade")), partes[0])]
    return [(None, p) for p in partes]


def situacao_de(e):
    if e.get("status") == "entregue" and e.get("desfecho") == "retirado":
        return "retirado"
    return e.get("status") if e.get("status") in SITUACOES else "a_entregar"


def nome_programador(quem, nomes):
    """Nome cadastrado de quem programou (lista de acessos do portal, user_metadata.nome). Sem nome cadastrado, vazio:
    nunca o e-mail nem pedaço dele (13/12, Orquestrador: o cartão é lido pelo Qxdonó e pela Qxvendd)."""
    nome = (nomes or {}).get((quem or "").strip().lower())
    return " ".join(nome.split()) or None if nome else None


def nomes_cadastrados(banco):
    """{e-mail: nome} dos acessos do portal. Falhou a leitura, a rodada para (Pendencia): melhor não gravar do que
    apagar o nome de todos os cartões por uma falha de rede."""
    if hasattr(banco, "usuarios"):
        usuarios = banco.usuarios()
    else:
        base = banco.url.split("/rest/v1/")[0] + "/auth/v1/admin/users"
        usuarios, pagina = [], 1
        try:
            while True:
                j, _ = http("GET", f"{base}?page={pagina}&per_page=500", banco.cab)
                lote = j.get("users", []) if isinstance(j, dict) else []
                usuarios += lote
                if len(lote) < 500:
                    break
                pagina += 1
        except Exception:
            raise Pendencia("lista de acessos do portal indisponível (nome de quem programou)")
    return {(u.get("email") or "").strip().lower(): ((u.get("user_metadata") or {}).get("nome") or "").strip()
            for u in usuarios if u.get("email")}


def segunda_da_semana(hoje):
    return hoje - timedelta(days=hoje.weekday())


def montar(entregas, clientes, hoje, nomes=None):
    """Linhas do banco → registros do Twenty (dict por chave). Puro: sem rede, testável."""
    por_id = {c.get("id"): c for c in clientes}
    grupos = {}
    for e in entregas:
        if e.get("grupo") and e.get("status") != "cancelada":
            grupos[e["grupo"]] = grupos.get(e["grupo"], 0) + 1
    inicio, fim = segunda_da_semana(hoje), segunda_da_semana(hoje) + timedelta(days=6)
    corte = hoje - timedelta(days=JANELA_DIAS)
    saida = {}
    for e in entregas:
        try:
            prevista = date.fromisoformat(str(e.get("data_prevista") or ""))
        except ValueError:
            prevista = None
        if prevista and prevista < corte:
            continue
        itens = itens_de(e)
        qtds = [q for q, _ in itens if q is not None]
        cliente = por_id.get(e.get("cliente_id")) or {}
        nome_cliente = (cliente.get("nome") or e.get("cliente") or "").strip() or "(sem cliente)"
        situacao = situacao_de(e)
        desfecho = None
        if situacao in ("entregue", "retirado") and e.get("marcada_em"):
            desfecho = str(e["marcada_em"])[:10]
        elif situacao in ("entregue", "retirado") and e.get("data_saida"):
            desfecho = str(e["data_saida"])[:10]
        modo = e.get("modo") if e.get("modo") in MODOS else "entrega"
        veiculo = (e.get("veiculo") or "").strip() or ("cliente retira" if modo == "retirada" else None)
        reg = {
            "name": f"Entrega {prevista.strftime('%d/%m') if prevista else 's/ data'} · {nome_cliente}"[:200],
            "dataPrevista": prevista.isoformat() if prevista else None,
            "dia": CHAVE_DIA[prevista.weekday()].upper() if prevista and inicio <= prevista <= fim else None,
            "situacao": situacao.upper(),
            "modo": modo.upper(),
            "cliente": nome_cliente[:200],
            "veiculo": veiculo,
            "itens": " · ".join((f"{_qtd_txt(q)} {p}" if q is not None else p) for q, p in itens)[:2000] or None,
            "quantidadeTotal": float(sum(qtds)) if qtds else None,
            "caminhoes": grupos.get(e.get("grupo"), 1) if situacao != "cancelada" else None,
            "montaComMunck": bool(e.get("montagem")),
            "cidade": (e.get("cidade") or "").strip() or None,
            "dataDesfecho": desfecho,
            "programadoPor": nome_programador(e.get("criado_por"), nomes),
            "chave": str(e.get("id")),
        }
        id_crm, tipo = cliente.get("id_crm"), cliente.get("tipo_crm")
        if id_crm and tipo in ("empresa", "pessoa"):
            reg["companyId" if tipo == "empresa" else "personId"] = id_crm
        saida[chave_entrega(e.get("id"))] = reg
    return saida


def _igual(a, b):
    """O Twenty devolve TEXT vazio como '' e o gravador deseja None: os dois são «sem valor» (13/12, 1ª gravação)."""
    return a == b or (a in (None, "") and b in (None, ""))


def diferente(atual, desejado):
    return {k: v for k, v in desejado.items() if not _igual(atual.get(k), v)}


class TwentyEntrega(Twenty):
    def __init__(self):
        super().__init__()
        self._campos_ok = None

    def gql_meta(self, query, variables=None):
        return metadata(self.chave, query, variables)

    # ── leitura e escrita dos registros ──────────────────────────────────────────────────────────────
    def campos_registro(self):
        if self._campos_ok is None:
            dados = self.graphql('query($n:String!){__type(name:$n){fields{name}}}', {"n": "Entrega"})
            if not dados.get("__type"):
                raise Pendencia("Objeto Entrega ainda não existe no Twenty (--criar-objeto aplicar)")
            nomes = {f["name"] for f in dados["__type"]["fields"]}
            faltam = [n for n, *_ in CAMPOS if n not in nomes]
            if faltam:
                raise Pendencia("Campos da Entrega ausentes no Twenty: " + ", ".join(faltam))
            self._campos_ok = " ".join(["id", "name"] + [n for n, *_ in CAMPOS] +
                                       [fk for _, fk, _ in RELACOES if fk in nomes])
        return self._campos_ok

    def entrega(self, chave):
        q = ("query($id:UUID!){items:" + PLURAL + "(first:1,filter:{id:{eq:$id}}){edges{node{"
             + self.campos_registro() + "}}}}")
        itens = self.graphql(q, {"id": chave})["items"]["edges"]
        return itens[0]["node"] if itens else None

    def criar_entrega(self, dados):
        q = "mutation($d:EntregaCreateInput!){item:createEntrega(data:$d){id}}"
        if self.graphql(q, {"d": dados})["item"]["id"] != dados["id"]:
            raise RuntimeError("Twenty não preservou a identidade da entrega")

    def atualizar_entrega(self, chave, dados):
        self.graphql("mutation($id:UUID!,$d:EntregaUpdateInput!){updateEntrega(id:$id,data:$d){id}}",
                     {"id": chave, "d": dados})

    # ── metadados: objeto, campos, relações e o quadro «Semana» ──────────────────────────────────────
    def ler_objeto(self):
        dados = self.gql_meta("{objects(paging:{first:200}){edges{node{id nameSingular labelIdentifierFieldMetadataId "
                              "fields(paging:{first:200}){edges{node{id name type isActive}}}}}}}")
        objs = {e["node"]["nameSingular"]: e["node"] for e in dados["objects"]["edges"]}
        return objs, objs.get(OBJETO)

    def plano_objeto(self):
        objs, obj = self.ler_objeto()
        for alvo, _, _ in RELACOES:
            if alvo not in objs:
                raise RuntimeError("Objeto padrão ausente no Twenty: " + alvo)
        ops = []
        if not obj:
            ops.append(("objeto", None, {"nameSingular": OBJETO, "namePlural": PLURAL, "labelSingular": "Entrega",
                                         "labelPlural": "Entregas", "icon": "IconTruckDelivery",
                                         "description": "Cargas programadas na tela Entregas (sistema Qxfaby)"}))
            existentes = set()
        else:
            existentes = {e["node"]["name"] for e in obj["fields"]["edges"]}
        for nome, rotulo, tipo, opcoes in CAMPOS:
            if nome in existentes:
                continue
            campo = {"name": nome, "label": rotulo, "type": tipo, "isNullable": True}
            if opcoes:
                campo["options"] = [{"value": k.upper(), "label": v, "color": "gray", "position": i}
                                    for i, (k, v) in enumerate(opcoes.items())]
            ops.append(("campo", nome, campo))
        for alvo, fk, rotulo in RELACOES:
            if alvo not in existentes:
                ops.append(("relacao", alvo, {"name": alvo, "label": rotulo, "type": "RELATION",
                                              "relationCreationPayload": {"targetObjectMetadataId": objs[alvo]["id"],
                                                                          "type": "MANY_TO_ONE",
                                                                          "targetFieldLabel": "Entregas",
                                                                          "targetFieldIcon": "IconTruckDelivery"}}))
        if obj:
            visoes = self.gql_meta("query($o:String!){getViews(objectMetadataId:$o){id name type}}",
                                   {"o": obj["id"]})["getViews"]
            quadro = next((v for v in visoes if v["name"] == QUADRO and v["type"] == "KANBAN"), None)
            if not quadro:
                ops.append(("quadro", QUADRO, None))
            elif self.grupos_sem_valor_visiveis(quadro["id"]):
                ops.append(("sem_valor", QUADRO, None))
        else:
            ops.append(("quadro", QUADRO, None))
        return ops

    def aplicar_objeto(self, ops):
        objs, obj = self.ler_objeto()
        for op, alvo, dados in ops:
            if op == "objeto":
                self.gql_meta("mutation($i:CreateOneObjectInput!){createOneObject(input:$i){id}}", {"i": {"object": dados}})
                objs, obj = self.ler_objeto()
            elif op in ("campo", "relacao"):
                self.gql_meta("mutation($i:CreateOneFieldMetadataInput!){createOneField(input:$i){id name}}",
                              {"i": {"field": {"objectMetadataId": obj["id"], **dados}}})
            elif op == "quadro":
                self.criar_quadro(obj)
            elif op == "sem_valor":
                visoes = self.gql_meta("query($o:String!){getViews(objectMetadataId:$o){id name type}}",
                                       {"o": obj["id"]})["getViews"]
                self.esconder_sem_valor(next(v["id"] for v in visoes if v["name"] == QUADRO and v["type"] == "KANBAN"))

    def grupos_sem_valor_visiveis(self, id_visao):
        """Coluna «sem valor» do quadro: entrega fora da semana corrente não tem Dia e cairia nela (13/12, Fable:
        esconder). As passadas e as futuras continuam na lista Entregas e na ficha do cliente."""
        grupos = self.gql_meta("query($v:String!){getViewGroups(viewId:$v){id fieldValue isVisible}}",
                               {"v": id_visao})["getViewGroups"]
        return [g["id"] for g in grupos if not g.get("fieldValue") and g.get("isVisible")]

    def esconder_sem_valor(self, id_visao):
        for gid in self.grupos_sem_valor_visiveis(id_visao):
            self.gql_meta("mutation($i:UpdateViewGroupInput!){updateViewGroup(input:$i){id}}",
                          {"i": {"id": gid, "update": {"isVisible": False}}})

    def criar_quadro(self, obj):
        """Quadro «Semana»: agrupado por Dia, cartão com cliente, veículo, itens e situação. O nome do campo de
        agrupamento muda entre versões do Twenty; lê-se o CreateViewInput em vez de adivinhar."""
        _, obj = self.ler_objeto()
        campos = {e["node"]["name"]: e["node"]["id"] for e in obj["fields"]["edges"]}
        entrada = self.gql_meta('query($n:String!){__type(name:$n){inputFields{name}}}', {"n": "CreateViewInput"})
        aceitos = {c["name"] for c in ((entrada.get("__type") or {}).get("inputFields") or [])}
        agrupar = next((n for n in ("mainGroupByFieldMetadataId", "kanbanFieldMetadataId") if n in aceitos), None)
        if not aceitos or not agrupar:
            raise RuntimeError("Este Twenty não cria quadro por API: criar o quadro «Semana» agrupado por Dia na tela")
        visao = {"objectMetadataId": obj["id"], "name": QUADRO, "type": "KANBAN", "icon": "IconCalendarWeek",
                 agrupar: campos["dia"]}
        if "key" in aceitos:
            visao["key"] = None
        criado = self.gql_meta("mutation($i:CreateViewInput!){createView(input:$i){id}}", {"i": visao})["createView"]
        for pos, nome in enumerate(CARTAO):
            self.gql_meta("mutation($i:CreateViewFieldInput!){createViewField(input:$i){id}}",
                          {"i": {"viewId": criado["id"], "fieldMetadataId": campos[nome], "isVisible": True,
                                 "position": pos}})
        self.esconder_sem_valor(criado["id"])

    def verificar(self):
        faltam = self.plano_objeto()
        if faltam:
            raise RuntimeError("Falta no Twenty: " + ", ".join(f"{op} {alvo or ''}".strip() for op, alvo, _ in faltam))
        self.campos_registro()
        esquema = self.graphql("{__schema{mutationType{fields{name}}}}", {})
        mutacoes = {c["name"] for c in esquema["__schema"]["mutationType"]["fields"]}
        if not {"createEntrega", "updateEntrega"}.issubset(mutacoes):
            raise RuntimeError("Operações da Entrega ausentes no schema Twenty")
        self.entrega("00000000-0000-4000-8000-000000000000")
        print("Contrato da Entrega disponível no Twenty (objeto, campos, quadro Semana)")


def sincronizar(crm, registros):
    """Cria o que falta e atualiza só o que mudou. Devolve (criadas, atualizadas, iguais). Repetir é seguro."""
    criadas = atualizadas = iguais = 0
    for chave, reg in registros.items():
        atual = crm.entrega(chave)
        if not atual:
            crm.criar_entrega({"id": chave, **{k: v for k, v in reg.items() if v is not None}})
            criadas += 1
            continue
        mudou = diferente(atual, reg)
        for fk in ("companyId", "personId"):              # vínculo feito à mão no CRM não se desfaz
            if fk in mudou and mudou[fk] is None:
                mudou.pop(fk)
        if mudou:
            crm.atualizar_entrega(chave, mudou)
            atualizadas += 1
        else:
            iguais += 1
    return criadas, atualizadas, iguais


def rodar(banco=None, crm=None, hoje=None, nomes=None):
    banco = banco or Banco()
    entregas = banco.ler("ops", "entrega", SELECAO_ENTREGA)
    clientes = banco.ler("com", "cliente", "id,nome,id_crm,tipo_crm")
    registros = montar(entregas, clientes, hoje or date.today(), nomes if nomes is not None else nomes_cadastrados(banco))
    crm = crm or TwentyEntrega()
    c, a, i = sincronizar(crm, registros)
    print(f"Entregas no CRM: {c} criada(s), {a} atualizada(s), {i} igual(is)", flush=True)
    return c, a, i


def main(args):
    carregar_env()
    if "--verificar" in args:
        TwentyEntrega().verificar()
        return 0
    if "--criar-objeto" in args:
        crm = TwentyEntrega()
        ops = crm.plano_objeto()
        for op, alvo, dados in ops:
            print(op, alvo or "", json.dumps(dados, ensure_ascii=False) if dados else "")
        if "aplicar" not in args or not ops:
            print("Nada a criar." if not ops else f"{len(ops)} item(ns) a criar (rode com: --criar-objeto aplicar)")
            return 0
        crm.aplicar_objeto(ops)
        resto = crm.plano_objeto()
        if resto:
            raise SystemExit("Twenty não confirmou: " + ", ".join(f"{op} {alvo or ''}" for op, alvo, _ in resto))
        print(f"Criado e conferido: {len(ops)} item(ns).")
        return 0
    try:
        rodar()
    except Pendencia as p:
        print("Entregas pendentes:", p, flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
