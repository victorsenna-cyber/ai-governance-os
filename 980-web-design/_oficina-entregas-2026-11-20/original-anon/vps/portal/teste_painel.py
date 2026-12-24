"""Teste da rota /api/painel (portal.py) com o banco simulado em memória, inclusive a RLS por papel.
   uso: python3 teste_painel.python3 portal.py      (nenhum dado real: nomes e números fictícios)"""
import importlib.util, io, json, os, sys, tempfile

PORTAL = sys.argv[1] if len(sys.argv) > 1 else "portal.py"
os.environ.update(FABRICAX_BASE=tempfile.mkdtemp(), SUPABASE_URL="https://x.supabase.co", SUPABASE_ANON_KEY="anon",
                  SUPABASE_SERVICE_KEY="servico")
spec = importlib.util.spec_from_file_location("portal", PORTAL)
p = importlib.util.module_from_spec(spec); spec.loader.exec_module(p)

U = {"tk-dono": {"id": "1", "email": "d@x.com", "app_metadata": {"nivel": "dono"}},
     "tk-fin": {"id": "3", "email": "f@x.com", "app_metadata": {"nivel": "operador", "setores": ["financeiro"]}},
     "tk-ven": {"id": "5", "email": "v@x.com", "app_metadata": {"nivel": "operador", "setores": ["vendas"]}},
     "tk-pat": {"id": "6", "email": "p@x.com", "app_metadata": {"nivel": "leitura", "setores": ["producao"]}}}
# RLS da 0001, por papel (nucleo.papel() da 0002)
RLS = {"oportunidade": {"dono", "gestao", "vendas"}, "venda": {"dono", "gestao", "vendas", "financeiro"},
       "cliente": {"dono", "gestao", "vendas", "financeiro"}, "v_receber_aging": {"dono", "gestao", "financeiro"},
       "v_pagar_30d": {"dono", "gestao", "financeiro"}, "lancamento": {"dono", "gestao", "financeiro"},
       "entrega": {"dono", "gestao", "financeiro", "vendas", "operacao"}, "marca": {"dono", "gestao", "financeiro", "vendas", "operacao"}}
B = {"oportunidade": [], "venda": [], "cliente": [], "v_receber_aging": [], "v_pagar_30d": [], "lancamento": [],
     "entrega": [], "ingestao": [], "marca": []}


def falso_rest(schema, consulta, token=None, contar=False):
    tabela = consulta.split("?", 1)[0]
    if token is None:
        assert tabela == "ingestao", "chave de serviço só para a data das leituras"
        return list(reversed(B["ingestao"])), None
    papel = p.papel_banco(p.acesso_de(U[token]))
    linhas = [dict(x) for x in B[tabela]] if papel in RLS[tabela] else []
    if "codigo_erp=not.is.null" in consulta:
        linhas = [x for x in linhas if x.get("codigo_erp")]
    if "conciliado=eq.false" in consulta:
        linhas = [x for x in linhas if not x.get("conciliado")]
    total = len(linhas)
    if "offset=" in consulta:
        o = int(consulta.split("offset=")[1].split("&")[0]); linhas = linhas[o:o + 1000]
    elif "limit=1" in consulta:
        linhas = linhas[:1]
    return linhas, (total if contar else None)


p.rest_ler = falso_rest
p.sb = lambda m, rota, corpo=None, chave="anon", token=None: U[token] if rota == "/auth/v1/user" and token in U else (_ for _ in ()).throw(p.Falha(401, "jwt"))


class Req(p.Porta):
    def __init__(self, caminho, cookie=""):
        self.path = caminho; self.command = "GET"
        self.headers = {"Cookie": cookie, "Content-Length": "0"}
        self.rfile = io.BytesIO(); self.wfile = io.BytesIO(); self._acesso = None; self._cookies_saida = []
    def send_response(self, c): self.codigo = c
    def send_header(self, k, v): pass
    def end_headers(self): pass
    def log_message(self, *a): pass


def painel(quem=None):
    r = Req("/api/painel", ("gs_acesso=" + quem) if quem else "")
    r.do_GET()
    return r.codigo, json.loads(r.wfile.getvalue())


ok = 0
def confere(cond, frase):
    global ok
    assert cond, frase
    ok += 1; print("  ok ·", frase)


c, j = painel(); confere(c == 401, "sem login → 401")
# banco vazio, nenhuma leitura: tudo diz de onde vem e de quem depende
c, j = painel("tk-dono")
confere(c == 200 and j["pedido"]["visivel"] and j["pedido"]["aviso"] == p.AVISOS["crm"], "sem leitura do CRM: aviso de primeira leitura")
confere(j["pedido"]["faturado"]["n"] is None and "ERP" in j["pedido"]["faturado"]["aviso"], "Faturado: vem do ERP, sem número")
confere(j["dinheiro"]["receber"]["aviso"] == p.AVISOS["receber"] and "Importar" in j["dinheiro"]["receber"]["aviso"], "A receber vazio diz de onde vem")
confere(j["dinheiro"]["pagar"]["aviso"] and j["dinheiro"]["sem_baixa"]["aviso"] and j["dinheiro"]["sem_baixa"]["n"] is None, "A pagar e Sem baixa dizem de onde vêm")
confere(j["entregas"]["aviso"] == p.AVISOS["entregas"], "Entregas vazias dizem de quem depende")

# a ponte do CRM rodou: clientes e orçamentos
B["ingestao"] += [{"fonte": "crm_twenty:clientes", "iniciada_em": "2026-11-16T20:00:00+00:00", "status": "ok"},
                  {"fonte": "crm_twenty:orcamentos", "iniciada_em": "2026-11-16T20:00:00+00:00", "status": "ok"}]
B["cliente"] = [{"id": i, "codigo_erp": str(i) if i < 1239 else None} for i in range(1241)]
c, j = painel("tk-dono")
confere(j["pedido"]["aviso"] == p.AVISOS["crm_vazio"] and j["pedido"]["total"] == 0, "CRM lido e sem orçamento: aviso de funil vazio")
confere(j["clientes"]["n_erp"] == 1239 and j["clientes"]["n_total"] == 1241 and j["clientes"]["fonte"]["status"] == "ok", "clientes da base do ERP contados")
B["oportunidade"] = [{"estagio": e} for e in ["orcamento", "enviado", "negociacao", "pedido", "pedido", "producao", "entregue", "perdido"]]
c, j = painel("tk-dono")
confere(j["pedido"]["etapas"] == {"orcamento": 3, "fechado": 2, "producao": 1, "saiu": 1, "perdido": 1} and j["pedido"]["aviso"] is None,
        "Pedido por bloco: Orçamento 3 · Fechado 2 · Em produção 1 · Saiu 1 · Perdido 1")

# dinheiro e entregas com dado
B["ingestao"] += [{"fonte": "erp:receber", "iniciada_em": "2026-11-16T20:00:00+00:00", "status": "ok"}]
B["v_receber_aging"] = [{"em_aberto": "100.50", "vencimento": "2026-11-10"}, {"em_aberto": "200", "vencimento": "2026-11-18"},
                        {"em_aberto": "50", "vencimento": "2026-12-30"}]
B["v_pagar_30d"] = [{"em_aberto": "80", "vencimento": "2026-11-17", "vencido": False}]
B["entrega"] = [{"cliente": "Cliente A", "produto": "Peça", "quantidade": 2, "data_prevista": p.time.strftime("%Y-%m-%d"), "status": "a_entregar"},
                {"cliente": "Cliente B", "produto": None, "quantidade": None, "data_prevista": "2020-01-01", "status": "a_entregar"},
                {"cliente": "Cliente C", "produto": None, "quantidade": None, "data_prevista": "2020-01-01", "status": "entregue"}]
j = p.painel(p.acesso_de(U["tk-dono"]), "tk-dono", hoje="2026-11-16")
r = j["dinheiro"]["receber"]
confere(r["total"] == 350.5 and r["vencido"] == 100.5 and r["em7"] == 200 and r["n_vencido"] == 1 and r["aviso"] is None,
        "A receber: total, vencido e 7 dias somados do banco")
confere(j["dinheiro"]["pagar"]["em7"] == 80 and j["dinheiro"]["pagar"]["aviso"] is None, "A pagar com título no banco: sem aviso")
j = p.painel(p.acesso_de(U["tk-dono"]), "tk-dono")
confere(j["entregas"]["a_entregar"] == 2 and j["entregas"]["hoje_n"] == 1 and j["entregas"]["atrasadas"] == 1
        and j["entregas"]["do_dia"][0]["cliente"] == "Cliente A", "Entregas: a entregar, do dia e atrasadas")

# quem vê o quê (o banco filtra; a tela diz "não é do seu acesso" em vez de "vazio")
c, j = painel("tk-ven")
confere(j["pedido"]["visivel"] and j["pedido"]["total"] == 8 and not j["dinheiro"]["visivel"] and "receber" not in j["dinheiro"],
        "vendas vê o funil e não vê dinheiro")
c, j = painel("tk-fin")
confere(not j["pedido"]["visivel"] and j["dinheiro"]["visivel"] and j["clientes"]["visivel"], "financeiro vê dinheiro e clientes, não o funil")
c, j = painel("tk-pat")
confere(not j["pedido"]["visivel"] and not j["dinheiro"]["visivel"] and not j["clientes"]["visivel"] and j["entregas"]["visivel"],
        "pátio (só leitura, produção) vê só entregas")
B["ingestao"].append({"fonte": "crm_twenty:orcamentos", "iniciada_em": "2026-11-16T21:00:00+00:00", "status": "erro"})
c, j = painel("tk-dono")
confere(j["pedido"]["aviso"] == p.AVISOS["crm_erro"] and j["pedido"]["fonte"]["quando"].startswith("2026-11-16T20"),
        "leitura do CRM com erro: avisa e mostra a data da última que deu certo")
print(f"\n{ok} conferências passaram")
