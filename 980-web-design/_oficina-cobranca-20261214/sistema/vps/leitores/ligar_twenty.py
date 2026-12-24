"""Gravador do Ligar. Somente objetos internos do CRM. Uma instância systemd drena a fila."""
import os
import sys
from pathlib import Path
from uuid import UUID, uuid5

from crm_twenty import Banco, CAMPOS_VENDA, CRM, MAPA, RETIRADAS, carregar_env, chave_crm, crm_todos, http

SINGULAR = {"tasks": "task", "opportunities": "opportunity", "taskTargets": "taskTarget"}
ABERTAS = {"orcamento", "enviado", "negociacao"}
ETAPA_NOVA = "ENTENDER_PEDIDO"
# 12/12/2026: o login do portal e o do CRM podem ser e-mails diferentes da mesma pessoa (Qxvend: o Qxdonó passou o
# corporativo para o portal; no Twenty ela entra pelo Gmail). O mapa fica no servidor, fora do repositório:
# {"<e-mail do portal>": "<e-mail do login no Twenty>"}; sem o arquivo, vale só o e-mail igual.
APELIDOS = os.environ.get("CRM_APELIDOS", "/etc/qxfabe/crm-apelidos.json")


def email_no_crm(email):
    try:
        import json
        with open(APELIDOS, encoding="utf-8") as f:
            mapa = {k.casefold(): v for k, v in json.load(f).items() if isinstance(v, str)}
    except (OSError, ValueError, AttributeError):
        return email
    return mapa.get(email.casefold(), email)


CAMPOS_OPORTUNIDADE = "id createdAt updatedAt createdBy { source workspaceMemberId } tipoClienteVenda origemContato"


class Pendencia(RuntimeError):
    """Motivo operacional que pode aparecer na tela. Nunca incluir resposta bruta da API."""


class Twenty:
    def __init__(self):
        self.chave = chave_crm()
        self.headers = {"Authorization": "Bearer " + self.chave, "Content-Type": "application/json"}

    def graphql(self, query, variables):
        j, _ = http("POST", CRM.removesuffix("/rest") + "/graphql", self.headers,
                    {"query": query, "variables": variables}, tentativas=1)
        if j.get("errors"):
            raise RuntimeError("Twenty recusou operação GraphQL")
        return j["data"]

    def obter(self, plural, chave):
        # A busca por ID também pode devolver uma lista vazia.
        campos = {"tasks": "id title status dueAt updatedAt", "opportunities": self._campos_op(), "taskTargets": "id"}
        q = "query($id:UUID!){items:" + plural + "(first:1,filter:{id:{eq:$id}}){edges{node{" + campos[plural] + "}}}}"
        itens = self.graphql(q, {"id": chave})["items"]["edges"]
        return itens[0]["node"] if itens else None

    def garantir(self, plural, chave, campos):
        existente = self.obter(plural, chave)
        if existente:
            return existente
        obj = SINGULAR[plural]
        tipo = obj[0].upper() + obj[1:]
        retorno = self._campos_op() if plural == "opportunities" else "id"
        q = "mutation($d:" + tipo + "CreateInput!){item:create" + tipo + "(data:$d){" + retorno + "}}"
        registro = self.graphql(q, {"d": {"id": chave, **campos}})["item"]
        if registro["id"] != chave:
            raise RuntimeError("Twenty não preservou a identidade da ação")
        return registro

    def _campos_op(self):
        # 12/12/2026: sem autor pleno (já conferido no sincronizar), o responsável volta junto para a autoria se conferir;
        # com autor pleno, a consulta é a mesma de antes
        if getattr(self, "_autor_pleno", None) is False and getattr(self, "_responsavel", None):
            return CAMPOS_OPORTUNIDADE + " " + self._responsavel
        return CAMPOS_OPORTUNIDADE

    def membro(self, email):
        if not isinstance(email, str) or not email.strip():
            raise Pendencia("Autor sem login na fila")
        alvo = email_no_crm(email.strip())
        membros = [x for x in crm_todos(self.chave, "workspaceMembers")
                   if (x.get("userEmail") or "").casefold() == alvo.casefold()]
        if len(membros) != 1:
            raise Pendencia("Autor sem vínculo único no Twenty")
        return membros[0]

    def autor(self, membro):
        nome = membro.get("name") or {}
        nome_completo = " ".join(filter(None, (nome.get("firstName"), nome.get("lastName")))).strip()
        if not nome_completo:
            raise Pendencia("Autor sem nome no Twenty")
        return {"source": "MANUAL", "workspaceMemberId": membro["id"], "name": nome_completo}

    def autor_pleno(self):
        """12/12/2026: o Twenty desta VPS aceita no createdBy só {source, context} (ActorCreateInput); a chave de API não
        consegue gravar o workspaceMemberId do login real. Sem ele, a autoria se prova pelo campo responsável (o login de
        quem ligou), e o «Criado por» do cartão mostra a chave do sistema. Com ele, vale o autor real (ORD-02)."""
        if getattr(self, "_autor_pleno", None) is None:
            c = self.graphql('query($n:String!){__type(name:$n){inputFields{name}}}', {"n": "ActorCreateInput"})
            nomes = {x["name"] for x in ((c.get("__type") or {}).get("inputFields") or [])}
            self._autor_pleno = {"source", "workspaceMemberId", "name"}.issubset(nomes)
        return self._autor_pleno

    def responsavel(self):
        # O workspace pode ter um campo de responsável customizado. Só aceitar relação inequívoca.
        if getattr(self, "_responsavel", None):
            return self._responsavel
        q = '{__type(name:"Opportunity"){fields{name type{name ofType{name}}}}}'
        campos = self.graphql(q, {})["__type"]["fields"]
        relacoes = [c["name"] + "Id" for c in campos
                    if (c["type"]["name"] or (c["type"]["ofType"] or {}).get("name")) == "WorkspaceMember"
                    and any(i["name"] == c["name"] + "Id" for i in campos)]
        for nome in ("ownerId", "responsavelId", "assigneeId"):
            if nome in relacoes:
                self._responsavel = nome
                return nome
        if len(relacoes) == 1:
            self._responsavel = relacoes[0]
            return relacoes[0]
        raise Pendencia("Campo responsável da oportunidade sem vínculo único")

    def etapa(self):
        dados = self.graphql('{__type(name:"Opportunity"){fields{name type{name ofType{name}}}}}', {})
        tipo = next(x["type"] for x in dados["__type"]["fields"] if x["name"] == "stage")
        enum = tipo["name"] or tipo["ofType"]["name"]
        valores = self.graphql('query($e:String!){__type(name:$e){enumValues{name}}}', {"e": enum})
        nomes = [x["name"] for x in valores["__type"]["enumValues"]]
        # 06/12/2026 (P-JD-07): o cartão nasce em «Entender o pedido» (antes, «Montando orçamento», retirada).
        # Fallback: a primeira etapa aberta do select que não seja retirada.
        if ETAPA_NOVA in nomes:
            return ETAPA_NOVA
        return next(x for x in nomes if MAPA.get(x) in ABERTAS and x not in RETIRADAS)

    def abertos(self, a):
        return [o["id"] for o in crm_todos(self.chave, "opportunities")
                if a["cliente_crm"] in (o.get("companyId"), o.get("pointOfContactId")) and MAPA.get(o["stage"]) in ABERTAS]

    def verificar(self):
        self.etapa()
        self.responsavel()
        esquema = self.graphql("{__schema{mutationType{fields{name}}}}", {})
        mutacoes = {c["name"] for c in esquema["__schema"]["mutationType"]["fields"]}
        esperadas = {"createTask", "createTaskTarget", "createOpportunity", "updateTasks", "deleteOpportunities"}
        if not esperadas.issubset(mutacoes):
            raise RuntimeError("Operações necessárias ausentes no schema Twenty")
        for plural, singular in SINGULAR.items():
            tipo = singular[0].upper() + singular[1:] + "CreateInput"
            campos = self.graphql(
                "query($n:String!){__type(name:$n){inputFields{name type{name ofType{name}}}}}", {"n": tipo})
            entradas = {c["name"]: c["type"] for c in campos["__type"]["inputFields"]}
            exigidas = {"id"}
            if plural == "opportunities":
                exigidas.update({"createdBy", *(nome for nome, _, _ in CAMPOS_VENDA.values())})
            if not exigidas.issubset(entradas):
                raise RuntimeError("Schema de criação incompleto para " + plural)
            if plural == "opportunities":
                actor = entradas["createdBy"]
                actor = actor["name"] or actor["ofType"]["name"]
                campos_actor = self.graphql("query($n:String!){__type(name:$n){inputFields{name}}}", {"n": actor})
                if not {"source", "workspaceMemberId", "name"}.issubset(
                    c["name"] for c in campos_actor["__type"]["inputFields"]
                ):
                    if "source" not in {c["name"] for c in campos_actor["__type"]["inputFields"]}:
                        raise RuntimeError("Schema sem os componentes do autor da oportunidade")
                    print("⚠️ Twenty sem workspaceMemberId no autor: a autoria se prova pelo responsável (autor_pleno)")
            self.obter(plural, "00000000-0000-4000-8000-000000000000")
        print("Contrato de leitura e mutações disponíveis no schema")

    def excluir_intacto(self, chave, versao):
        # Filtro no servidor na própria mutação. Nunca chamar destroy (exclusão definitiva).
        self.graphql('mutation($id:UUID!,$v:DateTime!){deleteOpportunities(filter:{id:{eq:$id},updatedAt:{eq:$v}}){id}}',
                     {"id": chave, "v": versao})

    def corrigir_atividade(self, a):
        task = self.obter("tasks", a["id"])
        if not task:
            return
        nota = " · Correção: registro desfeito por " + a["corrigido_por"]
        titulo = task["title"] if nota in task["title"] else task["title"] + nota
        if titulo != task["title"] or task.get("status") != "DONE" or task.get("dueAt"):
            r = self.graphql('mutation($id:UUID!,$v:DateTime!,$t:String!){updateTasks(filter:{id:{eq:$id},updatedAt:{eq:$v}},data:{title:$t,status:DONE,dueAt:null}){id}}',
                             {"id": a["id"], "v": task["updatedAt"], "t": titulo})
            if not r["updateTasks"]:
                raise RuntimeError("Atividade mudou durante a correção")


def sincronizar(crm, a, salvar):
    chave = str(UUID(a["id"]))
    cartao = a.get("indicado")
    if a.get("corrigido_em"):
        if a["resultado"] == "orcamento" and not cartao:
            objeto = crm.obter("opportunities", chave)
            if objeto:
                crm.excluir_intacto(chave, a.get("versao_cartao") or objeto["createdAt"])
        crm.corrigir_atividade(a)
        salvar({"estado": "corrigido", "erro": None})
        return
    membro = crm.membro(a["por"])
    registro = " · ".join(("Ligação", a["resultado"], a["por"], a.get("quando") or a["dia"]))
    for campo in ("motivo", "passo"):
        if a.get(campo):
            registro += " · " + a[campo]
    tarefa = {"title": registro, "assigneeId": membro["id"], "status": "TODO" if a.get("passo") else "DONE"}
    if a.get("retorno"):
        tarefa["dueAt"] = a["retorno"] + "T12:00:00Z"
    crm.garantir("tasks", chave, tarefa)
    empresa = a["tipo_crm"] == "empresa"
    def vincular(tipo, alvo):
        target = str(uuid5(UUID(chave), tipo + alvo))
        crm.garantir("taskTargets", target, {"taskId": chave, tipo: alvo})
    vincular("targetCompanyId" if empresa else "targetPersonId", a["cliente_crm"])
    if a["resultado"] == "orcamento":
        # 12/12/2026: autoria (autor_pleno) e responsável antes da 1ª leitura, para o reenvio trazer o responsável junto
        pleno = getattr(crm, "autor_pleno", lambda: True)()
        dono = crm.responsavel()
        existente = None if cartao else crm.obter("opportunities", chave)
        if not existente:
            abertos = crm.abertos(a)
            if (cartao and cartao not in abertos) or (not cartao and abertos):
                raise Pendencia("Conferir o cartão indicado")
        if not cartao:
            classificacao = {}
            for campo, (nome, _, opcoes) in CAMPOS_VENDA.items():
                valor = a.get(campo)
                if valor is not None and valor not in opcoes:
                    raise Pendencia("Classificação comercial inválida")
                if valor is not None:
                    classificacao[nome] = valor
            if classificacao and len(classificacao) != len(CAMPOS_VENDA):
                raise Pendencia("Classificação comercial incompleta")
            novo = {"name": "Orçamento · " + a["dia"], "stage": crm.etapa(), dono: membro["id"],
                    "companyId" if empresa else "pointOfContactId": a["cliente_crm"], **classificacao}
            if pleno:
                novo["createdBy"] = crm.autor(membro)
            obj = existente or crm.garantir("opportunities", chave, novo)
            gravado = obj.get("createdBy") or {}
            if pleno and (gravado.get("source"), gravado.get("workspaceMemberId")) != ("MANUAL", membro["id"]):
                raise Pendencia("Twenty não confirmou o autor real do orçamento")
            if not pleno and obj.get(dono) != membro["id"]:
                raise Pendencia("Twenty não confirmou o responsável do orçamento")
            if any(obj.get(nome) != valor for nome, valor in classificacao.items()):
                raise Pendencia("Twenty não confirmou a classificação do orçamento")
            cartao = chave
            versao_inicial = obj["createdAt"] if existente else obj["updatedAt"]
            salvar({"cartao": chave, "versao_cartao": a.get("versao_cartao") or versao_inicial})
        vincular("targetOpportunityId", cartao)
    salvar({"estado": "confirmado", "cartao": cartao, "erro": None})


def drenar():
    carregar_env()
    banco, crm = Banco(), Twenty()
    # Uma instância systemd, inclusive na recuperação periódica. Reivindicação condicional
    # impede que Desfazer durante um envio seja sobrescrito pela confirmação do gravador.
    cab = {**banco.cab, "Accept-Profile": "com", "Content-Profile": "com", "Prefer": "return=representation"}
    url = banco.url + "ligar_acao"
    ultimo = None
    falhas = 0
    while True:
        filtro = "&id=gt." + ultimo if ultimo else ""
        linhas, _ = http("GET", url + "?estado=in.(pendente,enviando,corrigir)&order=id&limit=100" + filtro, cab)
        if not linhas:
            break
        for a in linhas:
            ultimo = a["id"]
            estado = "corrigir" if a["corrigido_em"] else "enviando"
            alvo = url + "?id=eq." + ultimo + "&estado=eq."
            try:
                tomados, _ = http("PATCH", alvo + a["estado"], cab, {"estado": estado})
                if tomados:
                    def salvar(dados):
                        alteradas, _ = http("PATCH", alvo + estado, cab, dados)
                        if not alteradas:
                            raise RuntimeError("Ação corrigida durante o envio")
                    sincronizar(crm, tomados[0], salvar)
            except Exception as erro:
                falhas += 1
                print("Ligar pendente:", ultimo, type(erro).__name__, flush=True)
                motivo = str(erro) if isinstance(erro, Pendencia) else "Aguardando reenvio"
                http("PATCH", alvo + estado, cab, {"erro": motivo})
    return falhas


if __name__ == "__main__":
    if "--verificar" in sys.argv:
        Twenty().verificar()
        raise SystemExit(0)
    Path(os.environ.get("LIGAR_AVISO", "/opt/qxfabe/ligar/acordar")).unlink(missing_ok=True)
    falhas = drenar()
    import endereco_twenty      # 28/11/2026 (0014): a fila do endereço vai ao Twenty na mesma unidade
    falhas += endereco_twenty.rodar(chave_crm())
    raise SystemExit(bool(falhas))
