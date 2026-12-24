"""Última compra na ficha do CRM (T-2026-12-14-011; call de 14/12 com o Qxdonó, P-JD-03 [08:45:04], F-09, D-06).

Para a Qxvend ver de relance, na ficha do cliente no Twenty, o que ele comprou da última vez, e repetir o
comportamento (é como o Qxdonó orienta: "ela dá uma olhada em outras vendas que foi feita para o cliente e se baseia
no próprio comportamento", [08:44:39]). Uma nota por cliente, ligada à empresa ou à pessoa do CRM:

  * id determinístico (uuid5 do id do CRM): rodar de novo atualiza a mesma nota, não duplica;
  * só escreve quando o texto muda: o estado (hash do texto por cliente) fica em /opt/qxfabe/condicao/estado.json,
    então a rodada diária sem ERP novo não faz nenhuma chamada ao CRM;
  * o que entra é o que o relatório de vendas do ERP traz: data, nº do documento e valor das 3 últimas compras.
    Preço por produto, desconto e parcelas não vêm nele; a nota diz isso e aponta o nº do pedido no ERP;
  * sem ranqueamento em faixas (O-03 da call: proposta nossa, sem aceite, contra a régua dele, F-08);
  * nenhum campo novo no Twenty (CRM de produção): só nota e alvo da nota.

    python3 condicao_twenty.py               grava o que mudou
    python3 condicao_twenty.py --simular     mostra quantas notas mudariam, sem escrever no CRM
    python3 condicao_twenty.py --so <id_crm> só um cliente (conferência)
    python3 condicao_twenty.py --verificar   confere o contrato do schema (só leitura)
"""
import hashlib, json, os, sys, time
from decimal import Decimal
from uuid import UUID, uuid5

from crm_twenty import Banco, carregar_env
from ligar_twenty import Twenty

ESPACO = UUID("3b9d6c1e-4f2a-5e8b-9c07-1d2e3f4a5b6c")      # fixo: muda o id de todas as notas se mudar
ESTADO = os.environ.get("CONDICAO_ESTADO", "/opt/qxfabe/condicao/estado.json")
TITULO = "Última compra (ERP)"
ALVO = {"empresa": "targetCompanyId", "pessoa": "targetPersonId"}   # nomes do schema desta VPS (14/12)
QUANTAS = 3
# 14/12: o Twenty desta VPS limita a ~100 chamadas por minuto; a 1ª carga (957 notas) passou disso em 5 s e falhou 931.
INTERVALO = float(os.environ.get("CONDICAO_INTERVALO", "0.7"))
SEGUIDAS = 5          # falhas seguidas que param a rodada (o CRM fora do ar não se martela; a próxima hora retoma)


def reais(v):
    s = f"{Decimal(str(v)).quantize(Decimal('.01')):,.2f}"
    return "R$ " + s.replace(",", "_").replace(".", ",").replace("_", ".")


def data_br(iso):
    a, m, d = str(iso)[:10].split("-")
    return f"{d}/{m}/{a}"


def chave_nota(id_crm):
    return str(uuid5(ESPACO, "condicao|" + id_crm))


def texto_nota(compras, lido_ate):
    """compras: da mais recente para a mais antiga, [{data, documento, valor}]. Só o que o ERP traz."""
    ultima = compras[0]
    linhas = [f"**Última compra:** {data_br(ultima['data'])} · pedido nº {ultima['documento']} · {reais(ultima['valor'])}"]
    antes = compras[1:QUANTAS]
    if antes:
        linhas.append("")
        linhas.append("**Antes dela:**")
        linhas += [f"- {data_br(c['data'])} · nº {c['documento']} · {reais(c['valor'])}" for c in antes]
    linhas += ["",
               f"Desconto, parcelas e preço por produto não vêm no relatório de vendas do ERP: para repetir a condição, "
               f"abra o pedido nº {ultima['documento']} no ERP.",
               "Use como referência quando o cliente pedir condição; não ofereça de saída.",
               "",
               f"_Nota do sistema, refeita a cada leitura do ERP (lido até {data_br(lido_ate)}). Editar aqui não muda o ERP "
               f"e será sobrescrito._"]
    return "\n".join(linhas)


def montar(clientes, vendas):
    """{id_crm: (campo do alvo, texto)} para cada cliente com id do CRM e ao menos uma venda do ERP."""
    por_cliente = {}
    for v in vendas:
        if v.get("cliente_id") is None or v.get("valor") is None or not v.get("data") or not v.get("documento"):
            continue
        por_cliente.setdefault(v["cliente_id"], []).append(v)
    lido_ate = max((v["data"] for v in vendas if v.get("data")), default=None)
    saida = {}
    for c in clientes:
        campo = ALVO.get(c.get("tipo_crm"))
        compras = por_cliente.get(c["id"])
        if not c.get("id_crm") or not campo or not compras:
            continue
        # mais recente primeiro; no mesmo dia, o documento de número maior (o ERP numera em sequência)
        compras = sorted(compras, key=lambda v: (v["data"], int(v["documento"]) if str(v["documento"]).isdigit() else 0),
                         reverse=True)
        saida[c["id_crm"]] = (campo, texto_nota(compras, lido_ate))
    return saida


def resumo(texto):
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def ler_estado(caminho=ESTADO):
    try:
        with open(caminho, encoding="utf-8") as f:
            j = json.load(f)
        return j if isinstance(j, dict) else {}
    except (OSError, ValueError):
        return {}


def gravar_estado(estado, caminho=ESTADO):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(estado, f, ensure_ascii=False, sort_keys=True)
    os.replace(tmp, caminho)


class TwentyCondicao(Twenty):
    _ultima = 0.0

    def graphql(self, query, variables):
        """Uma chamada a cada INTERVALO; no 429 (limite do CRM), espera e tenta de novo até 3 vezes."""
        for n in range(4):
            espera = self._ultima + INTERVALO - time.monotonic()
            if espera > 0:
                time.sleep(espera)
            self._ultima = time.monotonic()
            try:
                return super().graphql(query, variables)
            except RuntimeError as e:
                if "HTTP 429" not in str(e) or n == 3:
                    raise
                time.sleep(20 * (n + 1))

    def corpo_nota(self, texto):
        # Versões novas do Twenty: bodyV2 (markdown); antigas: body (o mesmo do orcamento_twenty.py)
        if not hasattr(self, "_corpo"):
            campos = self.graphql('query($n:String!){__type(name:$n){inputFields{name}}}', {"n": "NoteCreateInput"})
            nomes = {c["name"] for c in campos["__type"]["inputFields"]}
            self._corpo = "bodyV2" if "bodyV2" in nomes else "body" if "body" in nomes else None
            if not self._corpo:
                raise RuntimeError("Nota do Twenty sem campo de texto conhecido")
        return {"bodyV2": {"markdown": texto}} if self._corpo == "bodyV2" else {"body": texto}

    def garantir_nota(self, chave, campo, id_crm, texto):
        dados = {"title": TITULO, **self.corpo_nota(texto)}
        q = "query($id:UUID!){items:notes(first:1,filter:{id:{eq:$id}}){edges{node{id}}}}"
        if self.graphql(q, {"id": chave})["items"]["edges"]:
            self.graphql("mutation($id:UUID!,$d:NoteUpdateInput!){updateNote(id:$id,data:$d){id}}", {"id": chave, "d": dados})
        else:
            self.graphql("mutation($d:NoteCreateInput!){createNote(data:$d){id}}", {"d": {"id": chave, **dados}})
        alvo = str(uuid5(UUID(chave), "alvo"))
        q = "query($id:UUID!){items:noteTargets(first:1,filter:{id:{eq:$id}}){edges{node{id}}}}"
        if not self.graphql(q, {"id": alvo})["items"]["edges"]:
            self.graphql("mutation($d:NoteTargetCreateInput!){createNoteTarget(data:$d){id}}",
                         {"d": {"id": alvo, "noteId": chave, campo: id_crm}})


    def verificar(self):
        """Só leitura: o schema tem nota, alvo da nota por empresa e por pessoa, e as mutações usadas."""
        campos = self.graphql('query($n:String!){__type(name:$n){inputFields{name}}}', {"n": "NoteTargetCreateInput"})
        nomes = {c["name"] for c in campos["__type"]["inputFields"]}
        faltam = {"noteId", *ALVO.values()} - nomes
        esquema = self.graphql("{__schema{mutationType{fields{name}}}}", {})
        mutacoes = {c["name"] for c in esquema["__schema"]["mutationType"]["fields"]}
        faltam |= {"createNote", "updateNote", "createNoteTarget"} - mutacoes
        self.corpo_nota("")
        if faltam:
            raise RuntimeError("Faltam no schema do Twenty: " + ", ".join(sorted(faltam)))
        print("Contrato da nota de última compra disponível no schema (" + self._corpo + ")")


def sincronizar(crm, notas, estado, simular=False, pausa=0.0, salvar=None):
    """Grava só o que mudou desde a última rodada. Devolve (gravadas, iguais, falhas). O estado avança por nota e
    se salva a cada 25 gravadas; SEGUIDAS falhas em fila param a rodada (as que faltam ficam para a próxima)."""
    gravadas = iguais = falhas = seguidas = 0
    for id_crm, (campo, texto) in sorted(notas.items()):
        h = resumo(campo + "|" + texto)
        if estado.get(id_crm) == h:
            iguais += 1
            continue
        if simular:
            gravadas += 1
            continue
        try:
            crm.garantir_nota(chave_nota(id_crm), campo, id_crm, texto)
        except RuntimeError:
            falhas += 1
            seguidas += 1
            if seguidas >= SEGUIDAS:
                break
            continue
        seguidas = 0
        estado[id_crm] = h
        gravadas += 1
        if salvar and gravadas % 25 == 0:
            salvar(estado)
        if pausa:
            time.sleep(pausa)
    return gravadas, iguais, falhas


def main(argv):
    carregar_env()
    if "--verificar" in argv:
        TwentyCondicao().verificar()
        return 0
    simular = "--simular" in argv
    so = argv[argv.index("--so") + 1] if "--so" in argv else None
    banco = Banco()
    clientes = banco.ler("com", "cliente", "id,id_crm,tipo_crm")
    vendas = [v for v in banco.ler("com", "venda", "id,cliente_id,data,documento,valor,origem") if v.get("origem") == "erp_pdf"]
    notas = montar(clientes, vendas)
    if so:
        notas = {k: v for k, v in notas.items() if k == so}
        if not notas:
            raise SystemExit("cliente sem id do CRM ou sem venda do ERP")
    estado = ler_estado()
    crm = None if simular else TwentyCondicao()
    gravadas, iguais, falhas = sincronizar(crm, notas, estado, simular=simular, salvar=None if simular else gravar_estado)
    if not simular:
        gravar_estado(estado)
    verbo = "mudariam" if simular else "gravadas"
    print(f"condição da última compra: {len(notas)} clientes · {gravadas} {verbo} · {iguais} iguais · {falhas} falhas")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
