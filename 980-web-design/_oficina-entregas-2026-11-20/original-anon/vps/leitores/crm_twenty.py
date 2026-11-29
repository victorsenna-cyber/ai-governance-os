#!/usr/bin/env python3
"""R6 · CRM Twenty → banco (manual: 70-sistema/rotinas/R6-SYNC-SUPABASE.md).

O CRM é a fonte. A cada rodada o banco recebe a cópia:
  * Pessoas e Empresas do Twenty → com.cliente   (upsert por id_crm; código do ERP, documento,
    cidade e telefone: o banco é o lugar do dado sensível, o repositório não; RLS da 0001)
    e, desde a migração 0005 (16/11/2026), a última compra, o número de compras e o montante
    comprado (do ERP, importados no CRM em 13/11) e o tipo (pessoa ou empresa): é o que ordena
    a lista "Ligar hoje" (valor × tempo parado)
  * Orçamentos (opportunities)   → com.oportunidade (upsert por id_crm; etapa pelo MAPA abaixo)
  * o que sumiu do CRM some do banco (cliente só se nada no banco apontar para ele)
  * cada leitura grava uma linha em ops.ingestao (fonte crm_twenty:clientes e crm_twenty:orcamentos)

Roda no servidor, de hora em hora, pelo fabricax-crm.timer (systemd), como o usuário fabricax:
    python3 crm_twenty.py            lê o CRM e grava no banco
    python3 crm_twenty.py --seco     lê o CRM e só mostra as contagens (não grava)
    python3 crm_twenty.py --contar   compara as contagens do CRM com as do banco

Chaves (nenhuma no repositório): a do CRM vem do systemd (LoadCredential=crm, que lê
/home/continuum/.twenty-trava-key, chave "Trava pedido fechado", vale até 15/11/2029) ou de
TWENTY_KEY_FILE; a do banco, de SUPABASE_URL e SUPABASE_SERVICE_KEY (/etc/fabricax/login.env).
O log sai só com contagens: nenhum nome, documento ou telefone.
"""
import json, os, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone

CRM = os.environ.get("TWENTY_URL", "http://127.0.0.1:3000").rstrip("/") + "/rest"
LOTE = 500

# ── As 12 etapas do funil do CRM → os 7 valores de com.oportunidade.estagio (0001) ──────────────
# Sem migração: o schema já tinha os 7 valores. Funil: entregaveis/2026-11-14 - crm funil 12 etapas.
# A tela Processos junta de novo em 5 blocos (MAPA_TELA): Orçamento = 1–5 · Fechado = 6–7 ·
# Em produção = 8 · Saiu = 9–11 · Faturado = do ERP (com.venda), nunca do CRM.
MAPA = {
    "NOVO_CONTATO":       "orcamento",    # 1  Novo contato
    "ENTENDER_PEDIDO":    "orcamento",    # 2  Entender o pedido
    "MONTANDO_ORCAMENTO": "orcamento",    # 3  Montando orçamento
    "ORCAMENTO_ENVIADO":  "enviado",      # 4  Orçamento enviado
    "NEGOCIACAO":         "negociacao",   # 5  Negociação
    "FATURA_PAGAMENTO":   "pedido",       # 6  Fatura e pagamento combinados
    "PEDIDO_FECHADO":     "pedido",       # 7  Pedido fechado
    "EM_PRODUCAO":        "producao",     # 8  Em produção
    "ENTREGA_PROGRAMADA": "entregue",     # 9  Entrega programada  (saiu do funil de venda: é ganho)
    "ENTREGUE":           "entregue",     # 10 Entregue            (ganho)
    "POS_VENDA":          "entregue",     # 11 Pós-venda           (ganho; a recompra se lê da base)
    "PERDIDO":            "perdido",      # 12 Perdido
}
MAPA_TELA = {"orcamento": "orcamento", "enviado": "orcamento", "negociacao": "orcamento",
             "pedido": "fechado", "producao": "producao", "entregue": "saiu", "perdido": "perdido"}


def carregar_env():
    for arq in ("/etc/fabricax/login.env", "/opt/fabricax/.env"):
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
            msg = e.read().decode("utf-8", "replace")[:300]
            if e.code in (429, 502, 503, 504) and n + 1 < tentativas:
                time.sleep(4 * (n + 1)); continue
            raise RuntimeError(f"{metodo} {url.split('?')[0].rsplit('/', 2)[-1]}: HTTP {e.code} {msg}")
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            if n + 1 < tentativas:
                time.sleep(4 * (n + 1)); continue
            raise RuntimeError(f"{metodo} {url.split('?')[0].rsplit('/', 1)[-1]}: sem resposta ({e})")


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
        if not pi.get("hasNextPage") or not itens:
            return saida
        cursor = pi.get("endCursor")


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
            "montante": round(micros / 1_000_000, 2) if isinstance(micros, (int, float)) and micros >= 0 else None}


def cliente_de_pessoa(p):
    n = p.get("name") or {}
    nome = " ".join(x for x in (texto(n.get("firstName")), texto(n.get("lastName"))) if x) or "(sem nome no CRM)"
    return {"id_crm": p["id"], "nome": nome, "documento": texto(p.get("cpfCnpj")),
            "cidade": texto((p.get("endereco") or {}).get("addressCity")),
            "telefone": telefone(p.get("phones")), "codigo_erp": texto(p.get("codigoErp")),
            "tipo_crm": "pessoa", **compras(p)}


def cliente_de_empresa(c):
    return {"id_crm": c["id"], "nome": texto(c.get("name")) or "(sem nome no CRM)", "documento": texto(c.get("cpfCnpj")),
            "cidade": texto((c.get("address") or {}).get("addressCity")),
            "telefone": telefone(c.get("telefones")), "codigo_erp": texto(c.get("codigoErp")),
            "tipo_crm": "empresa", **compras(c)}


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
                       "estagio": estagio, "valor": round(micros / 1_000_000, 2) if micros else None,
                       "previsao": (o.get("closeDate") or "")[:10] or None,
                       "atualizado_em": o.get("updatedAt") or datetime.now(timezone.utc).isoformat()})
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


def gravar(banco, clientes, orcamentos_crm):
    # 1. clientes: o que sumiu do CRM sai (ou perde o código, se algo no banco aponta para ele)
    antes = banco.ler("com", "cliente", "id,id_crm,codigo_erp")
    no_crm = {c["id_crm"] for c in clientes}
    ficam = {o["id"] for o in orcamentos_crm}          # orçamento que saiu do CRM não segura cliente
    usados = {r["cliente_id"] for r in banco.ler("com", "oportunidade", "id,id_crm,cliente_id")
              if r["cliente_id"] and r["id_crm"] in ficam}
    usados |= {r["cliente_id"] for r in banco.ler("com", "venda", "id,cliente_id") if r["cliente_id"]}
    # quem já foi procurado pela lista "Ligar hoje" (0005) fica: o histórico do contato não se perde
    usados |= {r["cliente_id"] for r in banco.ler("com", "contato_recompra", "id,cliente_id") if r["cliente_id"]}
    sumiram = [r for r in antes if r["id_crm"] not in no_crm]
    if len(antes) >= 20 and len(sumiram) > len(antes) / 2:
        raise RuntimeError(f"o CRM devolveu {len(clientes)} clientes e o banco tem {len(antes)}: "
                           "mais da metade sumiria; nada apagado (conferir a leitura do CRM)")
    banco.mudar("com", "cliente", [r["id"] for r in sumiram if r["id"] not in usados])
    presos = [r["id"] for r in sumiram if r["id"] in usados and r["codigo_erp"]]
    if presos:
        banco.mudar("com", "cliente", presos, {"codigo_erp": None})
    banco.upsert("com", "cliente", clientes)
    novos_cli = len(no_crm - {r["id_crm"] for r in antes})

    # 2. orçamentos, com o cliente já no banco
    id_cliente = {r["id_crm"]: r["id"] for r in banco.ler("com", "cliente", "id,id_crm")}
    opps, avisos = montar_oportunidades(orcamentos_crm, id_cliente)
    antes_o = banco.ler("com", "oportunidade", "id,id_crm")
    no_crm_o = {o["id_crm"] for o in opps}
    banco.mudar("com", "oportunidade", [r["id"] for r in antes_o if r["id_crm"] not in no_crm_o])
    banco.upsert("com", "oportunidade", opps)
    novos_o = len(no_crm_o - {r["id_crm"] for r in antes_o})
    return novos_cli, len(sumiram), opps, novos_o, avisos


def registrar_falha(banco, lidas, frase):
    if not banco:
        return
    try:
        banco.ingestao("crm_twenty:clientes", lidas, None, frase)
    except Exception:
        pass                      # banco fora do ar: o erro fica no diário do systemd


def main():
    carregar_env()
    seco, contar = "--seco" in sys.argv, "--contar" in sys.argv
    chave = chave_crm()
    banco = None if seco else Banco()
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
            cli = b.ler("com", "cliente", "id,codigo_erp")
            op = b.ler("com", "oportunidade", "id,estagio")
            print(f"banco: {len(cli)} clientes ({sum(1 for c in cli if c['codigo_erp'])} com código do ERP) · "
                  f"{len(op)} orçamentos · por bloco {contar_por_tela(op)}")
            igual = len(cli) == len(clientes) and len(op) == len(montar_oportunidades(orcamentos, {})[0])
            print("✅ CRM e banco batem" if igual else "🔴 CRM e banco divergem")
            sys.exit(0 if igual else 1)
        return
    try:
        novos_cli, saiu_cli, opps, novos_o, avisos_o = gravar(banco, clientes, orcamentos)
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
