"""Gravador do orçamento importado (06/12/2026, call de 03/12 com a Qxvend). Uma instância systemd drena a fila.

O portal põe em /opt/qxfabe/orcamentos/<id da importação>.json o orçamento que a vendedora conferiu na tela
Importar. Este gravador cria (ou atualiza) a oportunidade no Twenty, no padrão do Ligar (ligar_twenty.py):

  * id determinístico: uuid5(origem + número do orçamento). Reimportar o mesmo orçamento atualiza valor e nome,
    não duplica (C-11 da call). A etapa só se põe na criação: se a Qxvend já andou com o cartão, fica onde está;
  * nome "Orçamento <nº> · <cliente>", amount = valor, etapa = ETAPA_ORCAMENTO, responsável = o membro do Twenty
    do login de quem importou, autor = esse mesmo membro (como o Ligar);
  * empresa (ou pessoa) ligada só se o nome bater com um único cadastro do CRM; senão, sem vínculo e marcado;
  * peso, origem e produtos não têm campo no Twenty: vão numa nota ligada à oportunidade, com o caminho do PDF
    guardado no servidor. Nenhum campo novo se cria no Twenty (é o CRM de produção).
    Exceção 12/12/2026, ORD-01 e ORD-02 da call com a Qxvendd: o objeto Entrega (entrega_twenty.py).

    python3 orcamento_twenty.py               drena a fila
    python3 orcamento_twenty.py --verificar   confere o contrato do workspace (etapa, responsável, mutações)
"""
import fcntl, json, os, sys, time, unicodedata
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid5

from crm_twenty import carregar_env, chave_crm, crm_todos
from ligar_twenty import Pendencia, Twenty

# A etapa "Orçamento enviado" do funil (MAPA do crm_twenty.py, etapa 4). Por constante: outra tarefa vai renomear
# ou retirar etapas. Se o nome sumir do Twenty, o gravador para com pendência em vez de pôr o cartão noutra etapa.
ETAPA_ORCAMENTO = os.environ.get("ORCAMENTO_ETAPA", "ORCAMENTO_ENVIADO")
PASTA = os.environ.get("ORCAMENTO_FILA", "/opt/qxfabe/orcamentos")
ESPACO = UUID("6f3a1c52-9d4e-5b7a-8c21-0e5d4b3a2f19")       # fixo: muda o id de todos os orçamentos se mudar
ORIGENS = {"computador": "Computador", "celular": "Celular"}
CAMPOS_OPORTUNIDADE = ("id name updatedAt createdAt companyId pointOfContactId "
                       "amount { amountMicros currencyCode } createdBy { source workspaceMemberId }")


def chave_orcamento(origem, numero):
    """Origem + número, sem zero à esquerda nem caixa: '004512' do PDF e '4512' digitado são o mesmo orçamento."""
    if origem not in ORIGENS or not str(numero or "").strip():
        raise Pendencia("Orçamento sem origem ou sem número")
    n = str(numero).strip().upper().lstrip("0") or "0"
    return str(uuid5(ESPACO, origem + "|" + n))


def normalizar(nome):
    t = unicodedata.normalize("NFKD", nome or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).casefold()
    return " ".join("".join(c if c.isalnum() else " " for c in t).split())


def reais(v):
    s = f"{Decimal(str(v)).quantize(Decimal('.01')):,.2f}"
    return "R$ " + s.replace(",", "_").replace(".", ",").replace("_", ".")


class TwentyOrcamento(Twenty):
    def etapa(self):
        dados = self.graphql('{__type(name:"Opportunity"){fields{name type{name ofType{name}}}}}', {})
        tipo = next(x["type"] for x in dados["__type"]["fields"] if x["name"] == "stage")
        enum = tipo["name"] or tipo["ofType"]["name"]
        valores = self.graphql('query($e:String!){__type(name:$e){enumValues{name}}}', {"e": enum})
        if ETAPA_ORCAMENTO not in {x["name"] for x in valores["__type"]["enumValues"]}:
            raise Pendencia("Etapa de orçamento enviado não existe no Twenty")
        return ETAPA_ORCAMENTO

    def oportunidade(self, chave):
        q = "query($id:UUID!){items:opportunities(first:1,filter:{id:{eq:$id}}){edges{node{" + self._campos_orc() + "}}}}"
        itens = self.graphql(q, {"id": chave})["items"]["edges"]
        return itens[0]["node"] if itens else None

    def criar_oportunidade(self, dados):
        q = "mutation($d:OpportunityCreateInput!){item:createOpportunity(data:$d){" + self._campos_orc() + "}}"
        registro = self.graphql(q, {"d": dados})["item"]
        if registro["id"] != dados["id"]:
            raise RuntimeError("Twenty não preservou a identidade do orçamento")
        return registro

    def atualizar_oportunidade(self, chave, dados):
        self.graphql("mutation($id:UUID!,$d:OpportunityUpdateInput!){updateOpportunity(id:$id,data:$d){id}}",
                     {"id": chave, "d": dados})

    def cliente(self, nome):
        """('companyId', id) ou ('pointOfContactId', id) quando o nome bate com UM cadastro; senão None."""
        alvo = normalizar(nome)
        if not alvo:
            return None
        empresas = [c["id"] for c in crm_todos(self.chave, "companies") if normalizar(c.get("name")) == alvo]
        if len(empresas) == 1:
            return ("companyId", empresas[0])
        if empresas:
            return None
        pessoas = [p["id"] for p in crm_todos(self.chave, "people")
                   if normalizar(" ".join(filter(None, ((p.get("name") or {}).get("firstName"),
                                                        (p.get("name") or {}).get("lastName"))))) == alvo]
        return ("pointOfContactId", pessoas[0]) if len(pessoas) == 1 else None

    def corpo_nota(self, texto):
        # Versões novas do Twenty: bodyV2 (markdown); antigas: body. Sem adivinhar: lê o schema.
        if not hasattr(self, "_corpo"):
            campos = self.graphql('query($n:String!){__type(name:$n){inputFields{name}}}', {"n": "NoteCreateInput"})
            nomes = {c["name"] for c in campos["__type"]["inputFields"]}
            self._corpo = "bodyV2" if "bodyV2" in nomes else "body" if "body" in nomes else None
        if self._corpo == "bodyV2":
            return {"bodyV2": {"markdown": texto}}
        return {"body": texto} if self._corpo == "body" else {}

    def garantir_nota(self, chave_nota, chave_op, titulo, texto):
        q = "query($id:UUID!){items:notes(first:1,filter:{id:{eq:$id}}){edges{node{id}}}}"
        dados = {"title": titulo, **self.corpo_nota(texto)}
        if self.graphql(q, {"id": chave_nota})["items"]["edges"]:
            self.graphql("mutation($id:UUID!,$d:NoteUpdateInput!){updateNote(id:$id,data:$d){id}}",
                         {"id": chave_nota, "d": dados})
        else:
            self.graphql("mutation($d:NoteCreateInput!){createNote(data:$d){id}}", {"d": {"id": chave_nota, **dados}})
        alvo = str(uuid5(UUID(chave_nota), "alvo"))
        q = "query($id:UUID!){items:noteTargets(first:1,filter:{id:{eq:$id}}){edges{node{id}}}}"
        if not self.graphql(q, {"id": alvo})["items"]["edges"]:
            self.graphql("mutation($d:NoteTargetCreateInput!){createNoteTarget(data:$d){id}}",
                         {"d": {"id": alvo, "noteId": chave_nota, "targetOpportunityId": chave_op}})

    def _campos_orc(self):
        # 12/12/2026: sem autor pleno (Twenty desta VPS), o responsável volta junto para a autoria se conferir
        if getattr(self, "_autor_pleno", None) is False and getattr(self, "_responsavel", None):
            return CAMPOS_OPORTUNIDADE + " " + self._responsavel
        return CAMPOS_OPORTUNIDADE

    def verificar(self):
        self.etapa()
        self.responsavel()
        esquema = self.graphql("{__schema{mutationType{fields{name}}}}", {})
        mutacoes = {c["name"] for c in esquema["__schema"]["mutationType"]["fields"]}
        esperadas = {"createOpportunity", "updateOpportunity", "createNote", "updateNote", "createNoteTarget"}
        if not esperadas.issubset(mutacoes):
            raise RuntimeError("Operações necessárias ausentes no schema Twenty")
        # 14/12/2026: o alvo da nota no schema desta VPS é targetOpportunityId (era opportunityId, que o Twenty recusa;
        # nenhum orçamento tinha sido importado, então o erro nunca apareceu). Achado no T-2026-12-14-011.
        alvo = self.graphql('query($n:String!){__type(name:$n){inputFields{name}}}', {"n": "NoteTargetCreateInput"})
        if "targetOpportunityId" not in {c["name"] for c in alvo["__type"]["inputFields"]}:
            raise RuntimeError("Alvo de nota por oportunidade ausente no schema Twenty")
        self.corpo_nota("")
        if not self._corpo:
            raise RuntimeError("Nota do Twenty sem campo de texto conhecido")
        self.oportunidade("00000000-0000-4000-8000-000000000000")
        print("Contrato do orçamento disponível no schema (etapa " + ETAPA_ORCAMENTO + ")")


def texto_nota(f, sem_vinculo):
    peso = f.get("peso")
    linhas = [f"Orçamento nº {f['numero']} · origem: {ORIGENS.get(f['origem'], f['origem'])}",
              f"Valor: {reais(f['valor'])} · Peso: " + (f"{Decimal(str(peso)).normalize():f} kg".replace(".", ",") if peso else "não informado"),
              f"Cliente (como no orçamento): {f['cliente']}"
              + (" · não encontrado no CRM pelo nome: ligar a empresa ou a pessoa à mão" if sem_vinculo else "")]
    produtos = f.get("produtos") or []
    if produtos:
        linhas.append("Produtos (lidos do PDF):")
        for p in produtos[:50]:
            q = p.get("quantidade")
            linhas.append(f"- {q:g} × {p.get('descricao')}" if isinstance(q, (int, float)) else f"- {p.get('descricao')}")
    linhas += [f"Importado por {f.get('por')}; conferido e enviado por {f.get('enviado_por')} em {f.get('enviado_em')}.",
               f"PDF guardado no servidor: {f.get('arquivo')} (importação {f.get('id')}; arquivo original: "
               f"{f.get('arquivo_original')})."]
    return "\n".join(linhas)


def sincronizar(crm, f):
    """Grava uma ficha conferida. Devolve o que muda na ficha. Repetir é seguro (id determinístico)."""
    chave = chave_orcamento(f.get("origem"), f.get("numero"))
    membro = crm.membro(f.get("por"))
    nome = f"Orçamento {f['numero']} · {f['cliente']}"
    valor = {"amountMicros": int(Decimal(str(f["valor"])) * 1_000_000), "currencyCode": "BRL"}
    # 12/12/2026: autoria antes da 1ª leitura (ligar_twenty.Twenty.autor_pleno): sem workspaceMemberId no createdBy,
    # a autoria se prova pelo responsável, que é o login de quem importou
    pleno = getattr(crm, "autor_pleno", lambda: True)()
    dono = crm.responsavel()
    existente = crm.oportunidade(chave)
    vinculo = crm.cliente(f["cliente"])
    if existente:
        dados = {"name": nome, "amount": valor}
        ja_ligado = existente.get("companyId") or existente.get("pointOfContactId")
        if vinculo and not ja_ligado:
            dados[vinculo[0]] = vinculo[1]
        crm.atualizar_oportunidade(chave, dados)
        sem_vinculo = not (ja_ligado or vinculo)
    else:
        dados = {"id": chave, "name": nome, "amount": valor, "stage": crm.etapa(), dono: membro["id"]}
        if pleno:
            dados["createdBy"] = crm.autor(membro)
        if vinculo:
            dados[vinculo[0]] = vinculo[1]
        obj = crm.criar_oportunidade(dados)
        gravado = obj.get("createdBy") or {}
        if pleno and (gravado.get("source"), gravado.get("workspaceMemberId")) != ("MANUAL", membro["id"]):
            raise Pendencia("Twenty não confirmou o autor real do orçamento")
        if not pleno and obj.get(dono) != membro["id"]:
            raise Pendencia("Twenty não confirmou o responsável do orçamento")
        sem_vinculo = not vinculo
    crm.garantir_nota(str(uuid5(UUID(chave), "nota")), chave, nome, texto_nota(f, sem_vinculo))
    return {"estado": "confirmado", "erro": None, "oportunidade": chave, "sem_empresa": sem_vinculo,
            "atualizado": bool(existente), "confirmado_em": time.strftime("%Y-%m-%dT%H:%M:%S%z")}


def ler(caminho):
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def salvar(caminho, versao, mudancas):
    """Grava o resultado só se a ficha não mudou enquanto ia ao Twenty (a vendedora pode ter reenviado)."""
    with open(os.path.join(os.path.dirname(caminho), ".trava"), "a") as trava:
        fcntl.flock(trava, fcntl.LOCK_EX)
        try:
            atual = ler(caminho)
        except (OSError, ValueError):
            return False
        if atual.get("versao") != versao:
            return False                                 # reenvio no meio: a próxima rodada grava a versão nova
        atual.update(mudancas)
        with open(str(caminho) + ".tmp", "w", encoding="utf-8") as f:
            json.dump(atual, f, ensure_ascii=False, indent=1)
        os.replace(str(caminho) + ".tmp", caminho)
        return True


def drenar(pasta=PASTA, crm=None):
    falhas = 0
    for caminho in sorted(Path(pasta).glob("*.json")):  # ordem da importação: a mais nova grava por último
        try:
            ficha = ler(caminho)
        except (OSError, ValueError):
            continue
        if ficha.get("estado") != "pendente":
            continue
        crm = crm or TwentyOrcamento()
        try:
            mudancas = sincronizar(crm, ficha)
        except Exception as erro:
            falhas += 1
            print("Orçamento pendente:", caminho.stem, type(erro).__name__, flush=True)   # sem cliente nem valor
            mudancas = {"erro": str(erro) if isinstance(erro, Pendencia) else "Aguardando reenvio"}
        salvar(caminho, ficha.get("versao"), mudancas)
    return falhas


if __name__ == "__main__":
    carregar_env()
    if "--verificar" in sys.argv:
        TwentyOrcamento().verificar()
        raise SystemExit(0)
    Path(PASTA, "acordar").unlink(missing_ok=True)
    raise SystemExit(bool(drenar()))
