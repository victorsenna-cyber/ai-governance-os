#!/usr/bin/env python3
"""R6 · CRM Twenty → banco (manual: 70-sistema/rotinas/R6-SYNC-SUPABASE.md).

O CRM é a fonte. A cada rodada o banco recebe a cópia:
  * Pessoas e Empresas do Twenty → com.cliente   (upsert por id_crm; código do ERP, documento,
    cidade e telefone: o banco é o lugar do dado sensível, o repositório não; RLS da 0001)
    e, desde a migração 0005 (16/11/2026), a última compra, o número de compras e o montante
    comprado (do ERP, importados no CRM em 13/11) e o tipo (pessoa ou empresa): é o que ordena
    a lista "Ligar hoje" (valor × tempo parado)
  * Oportunidades (opportunities; rótulo «Orçamentos» até 06/12/2026) → com.oportunidade (upsert por id_crm; etapa pelo MAPA abaixo)
  * desde a 0017 (06/12/2026, tela Comercial): a etapa do Twenty (as 10, não só os 7 estágios), a criação e o
    primeiro instante em que cada oportunidade foi vista em Orçamento enviado e em ganho (crm_oportunidade_etapas).
    Sem a 0017 no banco, a chamada devolve 404 e a leitura segue igual à de antes
  * o que sumiu do CRM some do banco (cliente só se nada no banco apontar para ele)
  * cada leitura grava uma linha em ops.ingestao (fonte crm_twenty:clientes e crm_twenty:orcamentos)

Roda no servidor a cada 15 minutos pelo qxfabe-crm.timer (systemd), como o usuário qxfabe:
    python3 crm_twenty.py            lê o CRM e grava no banco
    python3 crm_twenty.py --seco     lê o CRM e só mostra as contagens (não grava)
    python3 crm_twenty.py --contar   compara as contagens do CRM com as do banco

Chaves (nenhuma no repositório): a do CRM vem do systemd (LoadCredential=crm, que lê
/home/usuario/.twenty-trava-key, chave "Trava pedido fechado", vale até 15/11/2029) ou de
TWENTY_KEY_FILE; a do banco, de SUPABASE_URL e SUPABASE_SERVICE_KEY (/etc/qxfabe/login.env).
O log sai só com contagens: nenhum nome, documento ou telefone.
"""
import json, os, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

CRM = os.environ.get("TWENTY_URL", "http://127.0.0.1:3000").rstrip("/") + "/rest"
LOTE = 500

# ── As etapas do funil do CRM → os 7 valores de com.oportunidade.estagio (0001) ─────────────────
# Sem migração: o schema já tinha os 7 valores. Funil: entregaveis/2026-11-14 - crm funil 12 etapas.
# A tela Processos junta de novo em 5 blocos (MAPA_TELA): Orçamento = 1–5 · Fechado = 6–7 ·
# Em produção = 8 · Saiu = 9–11 · Faturado = do ERP (com.venda), nunca do CRM.
# 06/12/2026 (call de 03/12 com a Qxvend, P-JD-07): o funil ativo tem 10 etapas; as duas de RETIRADAS saem do
# select do Twenty (etapas_oportunidade.py) e seus cartões vão para a etapa ao lado. Continuam no MAPA só para
# ler histórico (cartão que ainda esteja nelas não quebra o espelho).
MAPA = {
    "NOVO_CONTATO":       "orcamento",    # 1  Novo contato
    "ENTENDER_PEDIDO":    "orcamento",    # 2  Entender o pedido   (desde 06/12, a etapa onde o Ligar cria)
    "MONTANDO_ORCAMENTO": "orcamento",    # 3  Montando orçamento  · RETIRADA em 06/12/2026 → ENTENDER_PEDIDO
    "ORCAMENTO_ENVIADO":  "enviado",      # 4  Orçamento enviado
    "NEGOCIACAO":         "negociacao",   # 5  Negociação
    "FATURA_PAGAMENTO":   "pedido",       # 6  Fatura e pagamento  · RETIRADA em 06/12/2026 → PEDIDO_FECHADO
    "PEDIDO_FECHADO":     "pedido",       # 7  Pedido fechado
    "EM_PRODUCAO":        "producao",     # 8  Em produção
    "ENTREGA_PROGRAMADA": "entregue",     # 9  Entrega programada  (saiu do funil de venda: é ganho)
    "ENTREGUE":           "entregue",     # 10 Entregue            (ganho)
    "POS_VENDA":          "entregue",     # 11 Pós-venda           (ganho; a recompra se lê da base)
    "PERDIDO":            "perdido",      # 12 Perdido
}
# Etapa retirada → para onde vão os cartões dela (mesmo bloco da tela: o espelho no banco não muda de estágio).
RETIRADAS = {"MONTANDO_ORCAMENTO": "ENTENDER_PEDIDO", "FATURA_PAGAMENTO": "PEDIDO_FECHADO"}
MAPA_TELA = {"orcamento": "orcamento", "enviado": "orcamento", "negociacao": "orcamento",
             "pedido": "fechado", "producao": "producao", "entregue": "saiu", "perdido": "perdido"}

# Nomes no contrato do Ligar, nomes no Twenty e valores dos SELECTs.
CAMPOS_VENDA = {
    "tipo_cliente_venda": ("tipoClienteVenda", "Tipo de cliente da venda", {
        "CLIENTE_NOVO": "Cliente novo",
        "RECOMPRA_MESMO_PRODUTO": "Recompra (mesmo produto)",
        "RECOMPRA_NOVO_PRODUTO": "Recompra (novo tipo de produto)",
    }),
    "origem_contato": ("origemContato", "Origem do contato", {
        "PROSPECCAO_ATIVA": "Prospecção ativa (vendedora buscou)",
        "PROCURA_CLIENTE": "Procura do cliente (cliente veio até a fábrica/WhatsApp)",
    }),
}


def carregar_env():
    for arq in ("/etc/qxfabe/login.env", "/opt/qxfabe/.env"):
        try:
            for linha in open(arq, encoding="utf-8"):
                if "=" in linha and not linha.lstrip().startswith("#"):
                    k, v = linha.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"'))
        except OSError:
            pass


def chave_crm():
    candidatos = []
    if os.environ.get("CREDENTIALS_DIRECTORY"):
        candidatos.append(os.path.join(os.environ["CREDENTIALS_DIRECTORY"], "crm"))
    if os.environ.get("TWENTY_KEY_FILE"):
        candidatos.append(os.environ["TWENTY_KEY_FILE"])
    candidatos.append(os.path.expanduser("~/.twenty-trava-key"))
    for c in candidatos:
        if os.path.exists(c):
            return open(c, encoding="utf-8").read().strip()
    raise SystemExit("sem a chave do CRM (LoadCredential=crm ou TWENTY_KEY_FILE)")


def http(metodo, url, cab, corpo=None, tentativas=4):
    dado = json.dumps(corpo).encode("utf-8") if corpo is not None else None
    for n in range(tentativas):
        pedido = urllib.request.Request(url, data=dado, method=metodo, headers=cab)
        try:
            with urllib.request.urlopen(pedido, timeout=120) as r:
                texto = r.read()
                return (json.loads(texto) if texto else None), dict(r.headers)
        except urllib.error.HTTPError as e:

            if e.code in (429, 502, 503, 504) and n + 1 < tentativas:
                time.sleep(4 * (n + 1)); continue
            raise RuntimeError(f"{metodo} {url.split('?')[0].rsplit('/', 2)[-1]}: HTTP {e.code}")
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            if n + 1 < tentativas:
                time.sleep(4 * (n + 1)); continue
            raise RuntimeError(f"{metodo} {url.split('?')[0].rsplit('/', 1)[-1]}: sem resposta")


# ── Leitura do CRM ─────────────────────────────────────────────────────────────────────
def crm_todos(chave, plural):
    cab = {"Authorization": "Bearer " + chave}
    saida, cursor = [], None
    while True:
        url = f"{CRM}/{plural}?limit=200" + (f"&starting_after={cursor}" if cursor else "")
        j, _ = http("GET", url, cab)
        itens = j["data"][plural]
        saida += [i for i in itens if not i.get("deletedAt")]
        pi = j.get("pageInfo") or {}
        if not isinstance(pi.get("hasNextPage"), bool):
            raise RuntimeError("Resposta do CRM sem informação de paginação")
        if not pi["hasNextPage"]:
            return saida
        proximo = pi.get("endCursor")
        if not itens or not proximo or proximo == cursor:
            raise RuntimeError("Paginação incompleta no CRM")
        cursor = proximo


def texto(v):
    v = (v or "").strip() if isinstance(v, str) else v
    return v or None


def telefone(f):
    numero = texto((f or {}).get("primaryPhoneNumber"))
    if not numero:
        return None
    return ((f.get("primaryPhoneCallingCode") or "+55") + numero).replace(" ", "")


def compras(x):
    """Os três campos do ERP que o CRM guarda: última compra, quantas compras e o montante (em micros)."""
    micros = (x.get("montante") or {}).get("amountMicros")
    qtde = x.get("qtdeCompras")
    return {"ultima_compra": (x.get("ultimaCompra") or "")[:10] or None,
            "qtde_compras": int(qtde) if isinstance(qtde, (int, float)) and qtde >= 0 else None,
            "montante": float((Decimal(str(micros)) / 1_000_000).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)) if isinstance(micros, (int, float)) and micros >= 0 else None}


def endereco(a):
    """O endereço inteiro do Twenty (endereco da pessoa, address da empresa) nas chaves do lote da 0014.
    endereco_linha1 sempre vai (é a chave que liga o modo novo do crm_espelhar). Na 0014, chave presente com
    nulo LIMPA o campo e chave ausente o preserva: lat/lng só entram quando o Twenty devolve os dois, senão o
    ponto exato marcado na tela ficaria apagado pela leitura seguinte (hoje o Twenty devolve nulo em 100%)."""
    a = a or {}
    saida = {"endereco_linha1": texto(a.get("addressStreet1")), "endereco_linha2": texto(a.get("addressStreet2")),
             "endereco_uf": texto(a.get("addressState")), "endereco_cep": texto(a.get("addressPostcode"))}
    lat, lng = a.get("addressLat"), a.get("addressLng")
    if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (lat, lng)):
        saida.update(endereco_lat=float(lat), endereco_lng=float(lng))
    return saida


def cliente_de_pessoa(p):
    n = p.get("name") or {}
    nome = " ".join(x for x in (texto(n.get("firstName")), texto(n.get("lastName"))) if x) or "(sem nome no CRM)"
    return {"id_crm": p["id"], "nome": nome, "documento": texto(p.get("cpfCnpj")),
            "cidade": texto((p.get("endereco") or {}).get("addressCity")),
            "telefone": telefone(p.get("phones")), "codigo_erp": texto(p.get("codigoErp")),
            "tipo_crm": "pessoa", "presente_crm": True, **compras(p), **endereco(p.get("endereco"))}


def cliente_de_empresa(c):
    return {"id_crm": c["id"], "nome": texto(c.get("name")) or "(sem nome no CRM)", "documento": texto(c.get("cpfCnpj")),
            "cidade": texto((c.get("address") or {}).get("addressCity")),
            "telefone": telefone(c.get("telefones")), "codigo_erp": texto(c.get("codigoErp")),
            "tipo_crm": "empresa", "presente_crm": True, **compras(c), **endereco(c.get("address"))}


def montar_clientes(pessoas, empresas):
    """Devolve (linhas, avisos). Código do ERP repetido no CRM: o segundo entra sem código (único no banco)."""
    linhas, vistos, avisos = [], set(), []
    for c in [cliente_de_pessoa(p) for p in pessoas] + [cliente_de_empresa(e) for e in empresas]:
        if c["codigo_erp"] and c["codigo_erp"] in vistos:
            avisos.append("código do ERP repetido no CRM: o 2º registro entrou sem código")
            c["codigo_erp"] = None
        if c["codigo_erp"]:
            vistos.add(c["codigo_erp"])
        linhas.append(c)
    return linhas, avisos


def montar_oportunidades(orcamentos, id_cliente):
    """id_cliente: {id_crm de pessoa ou empresa: com.cliente.id}. Devolve (linhas, avisos)."""
    linhas, avisos = [], []
    for o in orcamentos:
        etapa = o.get("stage")
        estagio = MAPA.get(etapa)
        if not estagio:
            avisos.append(f"etapa do CRM sem mapa: {etapa!r} (orçamento fora da contagem)")
            continue
        micros = (o.get("amount") or {}).get("amountMicros")
        cliente = id_cliente.get(o.get("companyId")) or id_cliente.get(o.get("pointOfContactId"))
        linhas.append({"id_crm": o["id"], "cliente_id": cliente, "titulo": texto(o.get("name")),
                       "pessoa_crm": o.get("pointOfContactId"), "empresa_crm": o.get("companyId"),
                       "responsavel_crm": o.get("ownerId") or o.get("responsavelId") or o.get("assigneeId"),
                       "estagio": estagio, "valor": float((Decimal(str(micros)) / 1_000_000).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)) if micros is not None else None,
                       "previsao": (o.get("closeDate") or "")[:10] or None,
                       "atualizado_em": o.get("updatedAt") or datetime.now(timezone.utc).isoformat(),
                       # 0017 (tela Comercial): a crm_espelhar ignora estas duas; crm_oportunidade_etapas as grava
                       "etapa_crm": etapa, "criado_crm": o.get("createdAt") or None})
    return linhas, avisos


def contar_por_tela(linhas):
    conta = {"orcamento": 0, "fechado": 0, "producao": 0, "saiu": 0, "perdido": 0}
    for l in linhas:
        conta[MAPA_TELA[l["estagio"]]] += 1
    return conta


# ── Banco ──────────────────────────────────────────────────────────────────────────────
class Banco:
    def __init__(self):
        self.url = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1/"
        k = os.environ.get("SUPABASE_SERVICE_KEY") or os.environ["SUPABASE_SERVICE_ROLE_KEY"]
        self.cab = {"apikey": k, "Authorization": "Bearer " + k, "Content-Type": "application/json"}

    def ler(self, schema, tabela, select):
        saida, desde = [], 0
        while True:
            j, _ = http("GET", f"{self.url}{tabela}?select={select}&order=id&offset={desde}&limit=1000",
                        {**self.cab, "Accept-Profile": schema})
            saida += j
            if len(j) < 1000:
                return saida
            desde += 1000

    def upsert(self, schema, tabela, linhas):
        for i in range(0, len(linhas), LOTE):
            http("POST", f"{self.url}{tabela}?on_conflict=id_crm",
                 {**self.cab, "Content-Profile": schema, "Prefer": "resolution=merge-duplicates,return=minimal"},
                 linhas[i:i + LOTE])

    def mudar(self, schema, tabela, ids, corpo=None):
        for i in range(0, len(ids), 100):
            filtro = "id=in.(" + ",".join(str(x) for x in ids[i:i + 100]) + ")"
            http("PATCH" if corpo else "DELETE", f"{self.url}{tabela}?{filtro}",
                 {**self.cab, "Content-Profile": schema, "Prefer": "return=minimal"}, corpo)

    def ingestao(self, fonte, lidas, novas, erro=None, cursor=None):
        http("POST", self.url + "ingestao", {**self.cab, "Content-Profile": "ops", "Prefer": "return=minimal"},
             {"rotina": "R6", "fonte": fonte, "lidas": lidas, "novas": novas,
              "status": "erro" if erro and not erro.startswith("aviso") else "ok",
              "erro": (erro or None) and erro[:500], "cursor": cursor})


def gravar(banco, clientes, orcamentos_crm, inicio=None, completo=False):
    """inicio: o instante ANTES da primeira página lida (vale como p_lido_em da 0014: lote lido antes da última
    confirmação de endereço não desfaz o endereço). completo=True só quando todas as páginas vieram sem erro:
    é o que deixa a 0014 apagar ausentes."""
    oportunidades, avisos = montar_oportunidades(orcamentos_crm, {})
    if avisos:
        raise RuntimeError("Etapa sem correspondência: espelho anterior preservado")
    inicio = inicio or datetime.now(timezone.utc).isoformat()
    lote = {"clientes": clientes, "oportunidades": oportunidades, "inicio": inicio,
            "p_lido_em": inicio, "p_completo": completo is True}
    resposta, _ = http("POST", banco.url + "rpc/crm_espelhar", banco.cab, lote)
    return resposta["novos"], resposta["ausentes"], oportunidades, resposta["novas"], []


def gravar_etapas(banco, oportunidades):
    """0017 (tela Comercial): grava a etapa do Twenty e a criação; o banco marca quando cada uma entrou em Orçamento
    enviado e em ganho. Não derruba a leitura: sem a 0017 (404) não faz nada; outro erro volta como aviso."""
    lote = [{k: o.get(k) for k in ("id_crm", "etapa_crm", "criado_crm", "atualizado_em")} for o in oportunidades]
    if not lote:
        return None
    try:
        http("POST", banco.url + "rpc/crm_oportunidade_etapas", banco.cab, {"oportunidades": lote}, tentativas=2)
    except Exception as e:                     # o espelho já gravou: a falha daqui vira aviso, nunca derruba a rodada
        return None if "HTTP 404" in str(e) else "etapas da tela Comercial não gravaram (" + str(e)[:80] + ")"
    return None


def atualizar_atividades(banco, acoes, tarefas):
    por_id = {t["id"]: t for t in tarefas}
    for a in acoes:
        t = por_id.get(a["id"])
        if not t:
            if a["atualizado_crm"] and not a.get("concluida"):
                banco.mudar("com", "ligar_acao", [a["id"]], {"concluida": True, "vencimento_crm": None})
            continue
        if t.get("updatedAt") != a["atualizado_crm"]:
            banco.mudar("com", "ligar_acao", [a["id"]], {
                "atividade": t.get("title"), "vencimento_crm": (t.get("dueAt") or "")[:10] or None,
                "atualizado_crm": t.get("updatedAt"), "concluida": t.get("status") == "DONE"})


def registrar_falha(banco, lidas, frase):
    if not banco:
        return
    for fonte in ("crm_twenty:clientes", "crm_twenty:orcamentos"):
        try:
            banco.ingestao(fonte, lidas, None, frase)
        except Exception:
            pass                      # banco fora do ar: o erro fica no diário do systemd


def main():
    carregar_env()
    seco, contar = "--seco" in sys.argv, "--contar" in sys.argv
    chave = chave_crm()
    banco = None if seco or contar else Banco()
    inicio = datetime.now(timezone.utc).isoformat()
    agora = f"{datetime.now():%d/%m/%Y %H:%M}"
    try:
        pessoas, empresas = crm_todos(chave, "people"), crm_todos(chave, "companies")
        orcamentos = crm_todos(chave, "opportunities")
    except Exception as e:
        registrar_falha(banco, 0, f"leitura do CRM falhou: {e}")
        raise SystemExit(f"{agora} · 🔴 CRM: {e}")
    clientes, avisos_c = montar_clientes(pessoas, empresas)
    if seco or contar:
        opps, avisos_o = montar_oportunidades(orcamentos, {})
        print(f"{agora} · CRM: {len(pessoas)} pessoas + {len(empresas)} empresas = {len(clientes)} clientes "
              f"({sum(1 for c in clientes if c['codigo_erp'])} com código do ERP) · {len(orcamentos)} orçamentos "
              f"· por bloco da tela {contar_por_tela(opps)}", *sorted(set(avisos_c + avisos_o)), sep="\n")
        if contar:
            b = Banco()
            cli = [c for c in b.ler("com", "cliente", "id,id_crm,codigo_erp,presente_crm") if c["presente_crm"] and c["id_crm"]]
            op = b.ler("com", "oportunidade", "id,estagio")
            print(f"banco: {len(cli)} clientes ({sum(1 for c in cli if c['codigo_erp'])} com código do ERP) · "
                  f"{len(op)} orçamentos · por bloco {contar_por_tela(op)}")
            igual = len(cli) == len(clientes) and len(op) == len(opps) and not avisos_o and contar_por_tela(op) == contar_por_tela(opps)
            print("✅ CRM e banco batem" if igual else "🔴 CRM e banco divergem")
            sys.exit(0 if igual else 1)
        return
    try:
        # chegar aqui = as três leituras paginadas terminaram sem erro (crm_todos levanta em qualquer página)
        novos_cli, saiu_cli, opps, novos_o, avisos_o = gravar(banco, clientes, orcamentos, inicio, completo=True)
        aviso_etapas = gravar_etapas(banco, opps)
        if aviso_etapas:
            avisos_o = avisos_o + [aviso_etapas]
        acoes = banco.ler("com", "ligar_acao", "id,atualizado_crm,concluida")
        if acoes:
            atualizar_atividades(banco, acoes, crm_todos(chave, "tasks"))
    except Exception as e:
        registrar_falha(banco, len(clientes), f"gravação falhou: {e}")
        raise SystemExit(f"{agora} · 🔴 banco: {e}")
    aviso_c = ("aviso: " + "; ".join(sorted(set(avisos_c)))) if avisos_c else None
    aviso_o = ("aviso: " + "; ".join(sorted(set(avisos_o)))) if avisos_o else None
    marca = max([x.get("updatedAt") or "" for x in pessoas + empresas] or [""]) or None
    banco.ingestao("crm_twenty:clientes", len(clientes), novos_cli, aviso_c, marca)
    banco.ingestao("crm_twenty:orcamentos", len(orcamentos), novos_o, aviso_o,
                   max([o.get("updatedAt") or "" for o in orcamentos] or [""]) or None)
    print(f"{agora} · {len(clientes)} clientes ({novos_cli} novos, {saiu_cli} saíram do CRM) · "
          f"{len(opps)} orçamentos ({novos_o} novos) · por bloco {contar_por_tela(opps)}",
          *sorted(set(avisos_c + avisos_o)), sep="\n")


if __name__ == "__main__":
    main()
