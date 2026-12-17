"""Teste da tela Comercial (06/12/2026, call de 03/12 com a Qxvend): a agregação do funil e a rota /api/comercial.
   uso: python3 teste_comercial.python3 portal.py      (nenhum dado real: nomes e números fictícios)"""
import importlib.util, io, json, os, sys, tempfile
from datetime import datetime
from zoneinfo import ZoneInfo

PORTAL = sys.argv[1] if len(sys.argv) > 1 else "portal.py"
os.environ.update(QXFABE_BASE=tempfile.mkdtemp(), SUPABASE_URL="https://x.supabase.co", SUPABASE_ANON_KEY="anon",
                  SUPABASE_SERVICE_KEY="servico")
spec = importlib.util.spec_from_file_location("portal", PORTAL)
p = importlib.util.module_from_spec(spec); spec.loader.exec_module(p)
aqui = os.path.dirname(os.path.abspath(PORTAL))
spec = importlib.util.spec_from_file_location("crm", os.path.join(aqui, "..", "leitores", "crm_twenty.py"))
crm = importlib.util.module_from_spec(spec); spec.loader.exec_module(crm)

ok = 0
def confere(cond, frase):
    global ok
    assert cond, frase
    ok += 1; print("  ok ·", frase)

# ── o espelho do leitor ─────────────────────────────────────────────────────────────────────────
confere(p.RETIRADAS_COMERCIAL == crm.RETIRADAS, "as retiradas da tela são as do leitor")
confere([c for c, _, _ in p.ETAPAS_COMERCIAL] == [e for e in crm.MAPA if e not in crm.RETIRADAS],
        "as 10 etapas ativas, na ordem do quadro do Twenty")
confere(all(crm.MAPA[c] in p.ESTAGIOS_ABERTOS for c, _, g in p.ETAPAS_COMERCIAL if g == "aberta")
        and all(crm.MAPA[c] not in p.ESTAGIOS_ABERTOS for c, _, g in p.ETAPAS_COMERCIAL if g != "aberta"),
        "abertas na tela fina = abertas na tela grossa (Novo contato a Negociação)")
confere({c for c, _, _ in p.ETAPAS_GROSSAS} == set(crm.MAPA.values()), "sem a 0017, os 7 estágios do banco")

# ── agregação com a 0017 ───────────────────────────────────────────────────────────────────────
CBA = ZoneInfo("America/Cuiaba")
agora = datetime(2026, 12, 7, 10, 0, tzinfo=CBA)                       # segunda-feira, 10h em Cuiabá
def L(etapa, estagio, valor, atualizado, **k):
    return {"titulo": k.pop("titulo", "Orçamento " + etapa.lower()), "estagio": estagio, "valor": valor, "atualizado_em": atualizado,
            "cliente": {"nome": k.pop("cliente", "Cliente Exemplo")}, "etapa_crm": etapa,
            **{c: k.get(c) for c in ("criado_crm", "enviado_em", "fechado_em")}}
linhas = [
    L("NOVO_CONTATO", "orcamento", None, "2026-12-07T13:00:00+00:00", criado_crm="2026-12-07T13:00:00+00:00"),
    # 03:30 UTC de segunda = 23:30 de domingo em Cuiabá: criada ontem, não hoje (fuso)
    L("NOVO_CONTATO", "orcamento", 1000, "2026-12-07T03:30:00+00:00", criado_crm="2026-12-07T03:30:00+00:00"),
    L("MONTANDO_ORCAMENTO", "orcamento", 2000, "2026-12-03T12:00:00+00:00", titulo="Antigo montando",
      criado_crm="2026-11-20T12:00:00+00:00"),                       # retirada → Entender o pedido; parado
    L("ENTENDER_PEDIDO", "orcamento", 500, "2026-12-04T13:00:00+00:00", criado_crm="2026-11-30T12:00:00+00:00"),  # sexta: não parado
    L("ORCAMENTO_ENVIADO", "enviado", 3000, "2026-12-02T12:00:00+00:00", titulo="Enviado quarta", cliente="Fazenda Exemplo",
      criado_crm="2026-12-01T12:00:00+00:00", enviado_em="2026-12-02T12:00:00+00:00"),
    L("ORCAMENTO_ENVIADO", "enviado", 1500, "2026-12-07T12:30:00+00:00", enviado_em="2026-12-07T12:30:00+00:00",
      criado_crm="2026-11-01T12:00:00+00:00"),
    L("NEGOCIACAO", "negociacao", 4000, "2026-12-05T12:00:00+00:00", enviado_em="2026-11-28T12:00:00+00:00"),  # sábado: vence terça
    L("FATURA_PAGAMENTO", "pedido", 7000, "2026-11-10T12:00:00+00:00", fechado_em="2026-12-01T12:00:00+00:00"),  # retirada → Pedido fechado
    L("PEDIDO_FECHADO", "pedido", 3000, "2026-12-06T12:00:00+00:00", fechado_em="2026-12-06T12:00:00+00:00"),
    L("EM_PRODUCAO", "producao", 2500, "2026-11-01T12:00:00+00:00", fechado_em="2026-11-30T12:00:00+00:00"),  # fechou em novembro
    L("ENTREGUE", "entregue", 6000, "2026-11-01T12:00:00+00:00", fechado_em="2026-12-02T12:00:00+00:00"),
    L("POS_VENDA", "entregue", 1000, "2026-11-01T12:00:00+00:00"),
    L("PERDIDO", "perdido", 9000, "2026-11-01T12:00:00+00:00", fechado_em="2026-12-03T12:00:00+00:00"),       # perdido não é fechado
]
r = p.comercial_agregar(linhas, agora, True)
et = {e["chave"]: e for e in r["etapas"]}
confere(r["fino"] and [e["chave"] for e in r["etapas"]] == [c for c, _, _ in p.ETAPAS_COMERCIAL], "fino: as 10 etapas, na ordem")
confere(et["ENTENDER_PEDIDO"]["n"] == 2 and et["ENTENDER_PEDIDO"]["valor"] == 2500, "Montando orçamento conta em Entender o pedido")
confere(et["PEDIDO_FECHADO"]["n"] == 2 and et["PEDIDO_FECHADO"]["valor"] == 10000, "Fatura e pagamento conta em Pedido fechado")
confere(et["NOVO_CONTATO"]["n"] == 2 and et["NOVO_CONTATO"]["valor"] == 1000 and et["NOVO_CONTATO"]["sem_valor"] == 1,
        "valor somado; oportunidade sem valor conta e é dita (sem_valor), não vira zero calado")
confere(r["aberto"] == {"n": 7, "valor": 12000.0, "sem_valor": 1}, "em aberto: Novo contato a Negociação")
confere(r["ganhos"] == {"n": 2, "valor": 7000.0, "sem_valor": 0}, "ganhos: Entrega programada, Entregue e Pós-venda")
confere(et["PERDIDO"]["n"] == 1 and et["PERDIDO"]["grupo"] == "perdido", "Perdido à parte")
d = r["dia"]
confere((d["criadas_hoje"], d["criadas_7d"]) == (1, 3), "criadas hoje e em 7 dias, no fuso de Cuiabá (23h30 de domingo é domingo)")
confere((d["enviados_hoje"], d["enviados_7d"], d["em_enviado"]) == (1, 2, 2), "enviados hoje, em 7 dias e em Orçamento enviado agora")
confere(d["fechados_mes"] == {"n": 3, "valor": 16000.0}, "fechados no mês: dezembro, sem Perdido e sem o de novembro")
confere([x["titulo"] for x in r["parados"]] == ["Enviado quarta", "Antigo montando"] and r["parados_total"] == 2,
        "parados: abertos sem mexer há mais de 2 dias úteis, o mais antigo primeiro (sexta e sábado ainda não)")
x = r["parados"][0]
confere((x["cliente"], x["etapa"], x["dias"]) == ("Fazenda Exemplo", "Orçamento enviado", 5), "parado: cliente, etapa e dias")
confere(r["parados"][1]["etapa"] == "Entender o pedido", "parado na retirada aparece com o nome da etapa de destino")
confere(p.prazo_util(datetime(2026, 12, 4, 9, 0, tzinfo=CBA)) == datetime(2026, 12, 8, 9, 0, tzinfo=CBA),
        "2 dias úteis a partir de sexta vencem na terça (sábado e domingo não contam)")

muitos = [L("NEGOCIACAO", "negociacao", 10, f"2026-11-{10 + i:02d}T12:00:00+00:00", titulo=f"N{i}") for i in range(18)]
r = p.comercial_agregar(muitos, agora, True)
confere(len(r["parados"]) == 15 and r["parados_total"] == 18 and r["parados"][0]["titulo"] == "N0", "até 15 parados, total dito")

# ── sem a 0017 (ou cartão ainda sem etapa): funil pelos 7 estágios ────────────────────────────────
grossas = [{k: v for k, v in l.items() if k not in ("etapa_crm", "criado_crm", "enviado_em", "fechado_em")} for l in linhas]
r = p.comercial_agregar(grossas, agora, False)
eg = {e["chave"]: e for e in r["etapas"]}
confere(not r["fino"] and len(r["etapas"]) == 7 and eg["orcamento"]["n"] == 4 and eg["entregue"]["n"] == 2,
        "grosso: Novo contato e Entender juntos; Entrega, Entregue e Pós-venda juntos")
confere(all(r["dia"][k] is None for k in ("criadas_hoje", "criadas_7d", "enviados_hoje", "enviados_7d", "fechados_mes"))
        and r["dia"]["em_enviado"] == 2, "grosso: o que não se sabe é nulo (a tela diz), não zero; em Orçamento enviado agora sim")
confere(r["aberto"]["n"] == 7 and r["parados_total"] == 2, "grosso: em aberto e parados iguais aos do fino")
r = p.comercial_agregar(linhas[:3] + [dict(linhas[3], etapa_crm=None)], agora, True)
confere(not r["fino"], "um cartão sem etapa gravada (a 0017 ainda não leu): a tela inteira cai para o grosso, não some cartão")

# ── a rota /api/comercial: quem abre, o que lê, o aviso sem dado ───────────────────────────────────
U = {"tk-dono": {"id": "1", "email": "d@x.com", "app_metadata": {"nivel": "dono"}},
     "tk-adm": {"id": "2", "email": "a@x.com", "app_metadata": {"nivel": "administrador"}},
     "tk-ven": {"id": "5", "email": "v@x.com", "app_metadata": {"nivel": "leitura", "setores": ["vendas"]}},
     "tk-fin": {"id": "3", "email": "f@x.com", "app_metadata": {"nivel": "operador", "setores": ["financeiro"]}}}
pedidas, LEITURAS = [], {"v": []}
def falso_rest(schema, consulta, token=None, contar=False):
    if token is None:
        return LEITURAS["v"], None
    pedidas.append(consulta)
    return ([] if "offset=0" not in consulta else [dict(l) for l in grossas]), None
p.rest_ler = falso_rest
p.BANCO_0009 = False
p.sb = lambda m, rota, corpo=None, chave="anon", token=None: U[token] if rota == "/auth/v1/user" and token in U else (_ for _ in ()).throw(p.Falha(401, "jwt"))
p.marcar_uso = lambda a: None

class Req(p.Porta):
    def __init__(self, caminho, cookie=""):
        self.path = caminho; self.command = "GET"
        self.headers = {"Cookie": cookie, "Content-Length": "0"}
        self.rfile = io.BytesIO(); self.wfile = io.BytesIO(); self._acesso = None; self._cookies_saida = []
    def send_response(self, c): self.codigo = c
    def send_header(self, k, v): pass
    def end_headers(self): pass
    def log_message(self, *a): pass

def pedir(rota, quem=None):
    r = Req(rota, ("gs_acesso=" + quem) if quem else ""); r.do_GET()
    return r.codigo, json.loads(r.wfile.getvalue())

confere(pedir("/api/comercial")[0] == 401, "sem login: 401")
confere(pedir("/api/comercial", "tk-fin")[0] == 403, "financeiro não abre a Comercial (não lê oportunidade na RLS)")
confere(all(pedir("/api/comercial", t)[0] == 200 for t in ("tk-dono", "tk-adm", "tk-ven")), "dono, gestão e vendas abrem")
confere(p.coisa_da_tela("/comercial") == "comercial" and p.coisa_da_tela("/comercial.html") == "comercial",
        "a tela passa pelo mesmo crivo (forward_auth do Caddy)")
confere(pedir("/api/eu", "tk-ven")[1]["pode"]["comercial"] is True and pedir("/api/eu", "tk-fin")[1]["pode"]["comercial"] is False,
        "/api/eu diz ao menu quem vê Comercial")
pedidas.clear()
c, j = pedir("/api/comercial", "tk-ven")
confere(c == 200 and j["aviso"] == p.AVISOS["crm"] and j["fonte"] is None, "CRM nunca lido: aviso claro em vez de zero")
confere(all("etapa_crm" not in q for q in pedidas) and j["sem_registro"] and not j["fino"],
        "COMERCIAL_ETAPAS=0: não pede coluna da 0017 e diz o que falta")
LEITURAS["v"] = [{"fonte": "crm_twenty:orcamentos", "iniciada_em": "2026-12-07T13:45:00+00:00", "status": "ok"}]
p.COMERCIAL_ETAPAS = True
pedidas.clear()
c, j = pedir("/api/comercial", "tk-ven")
confere(c == 200 and j["fonte"]["quando"] == "2026-12-07T13:45:00+00:00" and j["aviso"] is None, "lido: a fonte vai junto")
confere(any("etapa_crm,criado_crm,enviado_em,fechado_em" in q for q in pedidas), "COMERCIAL_ETAPAS=1: pede as colunas da 0017")
confere(not j["fino"] and j["sem_registro"], "colunas ainda vazias: cai para o grosso, com o aviso")
# Janeiro: o grupo é fechado pelo recorte do plano, independente do CRM.
rota = "/api/comercial/carteira-janeiro"
def venda(ident, valor, dia="2026-02-01"):
    return {"cliente_id": ident, "data": dia, "valor": valor,
            "cliente": {"nome": "Homônimo", "cidade": "Vila", "telefone": None, "tipo_crm": "empresa",
                        "id_crm": "feace000-0000-4000-8000-000000000001"}}

vendas = [venda(i, i) for i in range(22, 0, -1)]
vendas.extend([venda(None, 10000), venda(1, 10.10, "2026-11-23"), venda(1, 12.20), venda(2, 2)])
def vendas_rest(schema, consulta, token=None, contar=False):
    assert token in ("tk-dono", "tk-ven") and schema == "com"
    assert consulta.startswith("venda?") and "origem=eq.erp_pdf" in consulta and "cliente_id=not.is.null" in consulta
    assert "data=gte.2026-01-01&data=lte.2026-11-23&order=id" in consulta
    if "offset=0&" in consulta:
        return vendas[:22], None
    return (vendas[22:] if "offset=22&" in consulta else []), None

p.rest_ler = vendas_rest
confere(pedir(rota)[0] == 401 and pedir(rota, "tk-fin")[0] == 403, "carteira exige acesso ao Comercial")
c, j = pedir(rota, "tk-dono")
itens = j["contas"]
confere(c == 200 and [a["id"] for a in itens] == [1] + list(range(22, 4, -1)) + [2],
        "20 por valor somado em todas as páginas, sem nulos, desempate por id e homônimos separados")
confere(itens[0]["valor"] == 23.30 and itens[0]["compras"] == 3 and itens[0]["ultima"] == "2026-11-23",
        "valor em centavos, documentos distintos do mesmo dia e última compra no recorte")
c, j = pedir(rota, "tk-ven")
confere(c == 200 and [a["id"] for a in j["contas"]] == [a["id"] for a in itens]
        and all("valor" not in a and "total" not in a for a in j["contas"]), "Vendas vê as mesmas contas sem os valores")
confere(not itens[0]["fone"] and "/object/company/" in itens[0]["crm"], "sem telefone mantém a ficha do CRM")
# 14/12: o Qxdonó marca quem liga (ele ou a Qxvend) e a ordem; a Qxvend vê, não muda (T-2026-12-14-012)
class ReqPost(Req):
    def __init__(self, caminho, cookie, corpo):
        Req.__init__(self, caminho, cookie)
        dado = json.dumps(corpo).encode()
        self.command = "POST"; self.headers = {"Cookie": cookie, "Content-Length": str(len(dado))}
        self.rfile = io.BytesIO(dado)
def marcar(quem, corpo):
    r = ReqPost(rota, "gs_acesso=" + quem, corpo); r.do_POST()
    return r.codigo, json.loads(r.wfile.getvalue())
def contas_de(quem):
    return {c["id"]: c for c in pedir(rota, quem)[1]["contas"]}
c, j = pedir(rota, "tk-dono")
confere(j["pode_marcar"] is True and pedir(rota, "tk-ven")[1]["pode_marcar"] is False, "só dono e gestão marcam; Vendas vê")
confere(all(x["quem"] is None and x["ordem"] is None for x in j["contas"]), "sem marca: ninguém definido, sem ordem")
confere(marcar("tk-ven", {"id": 1, "quem": "qxvend"})[0] == 403, "a Qxvend não muda quem liga")
c, j = marcar("tk-dono", {"id": 1, "quem": "qxdono", "ordem": 1})
confere(c == 200 and j["marcas"]["1"] == {"quem": "qxdono", "ordem": 1}, "Qxdonó marca a conta 1: ele liga, 1º")
confere(contas_de("tk-ven")[1]["quem"] == "qxdono" and contas_de("tk-ven")[1]["ordem"] == 1, "a marca aparece para a Qxvend")
confere(marcar("tk-dono", {"id": 22, "quem": "qxvend", "ordem": 2})[0] == 200, "conta 22: Qxvend, 2º")
c, j = marcar("tk-dono", {"id": 22, "ordem": 1, "quem": "qxvend"})
confere(j["marcas"]["22"]["ordem"] == 1 and j["marcas"]["1"]["ordem"] == 2, "ordem única: quem já era 1º troca de lugar")
confere(marcar("tk-dono", {"id": 3, "quem": "qxdono"})[0] == 400, "conta fora das 20 maiores: recusa")
confere(all(marcar("tk-dono", x)[0] == 400 for x in ({"id": 1, "quem": "max"}, {"id": 1, "ordem": 21}, {"id": True, "quem": "qxdono"},
                                                    {"id": "1", "quem": "qxdono"}, {"id": 1, "ordem": 0})),
        "recusa quem fora de Qxdonó e Qxvend, ordem fora de 1 a 20 e conta que não é número")
c, j = marcar("tk-dono", {"id": 1, "quem": None, "ordem": None})
confere("1" not in j["marcas"] and contas_de("tk-dono")[1]["quem"] is None, "limpar quem e ordem tira a marca")
with open(p.CARTEIRA_MARCAS, encoding="utf-8") as f:
    gravado = json.load(f)
confere(set(gravado) == {"22"} and gravado["22"]["por"] == "d@x.com", "gravado no arquivo do portal, com quem marcou")
with open(os.path.join(p.ACESSOS, "registro.jsonl"), encoding="utf-8") as f:
    reg = [json.loads(l) for l in f]
confere(any(r["acao"] == "carteira:quem-liga" and r["alvo"] == "22" for r in reg) and p.eh_acao("carteira:quem-liga")
        and not any("Homônimo" in json.dumps(r) for r in reg), "registro com o id da conta, sem nome; conta como ação de uso")
vendas.clear()
confere(pedir(rota, "tk-ven")[1]["contas"] == [], "não inventa contas sem vendas")
vendas.append(dict(venda(1, 1), cliente=None))
confere(pedir(rota, "tk-ven")[0] == 502, "cadastro indisponível não vira lista parcial")
print(f"\n{ok} conferências passaram")
