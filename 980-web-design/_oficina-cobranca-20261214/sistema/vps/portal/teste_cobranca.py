import importlib.util, io, json, os, sys, uuid, shutil, atexit
from datetime import datetime
from datetime import timedelta
from pathlib import Path

base = Path(__file__).resolve().parent / ("tmp-" + uuid.uuid4().hex)
base.mkdir()
atexit.register(shutil.rmtree, base)

PORTAL = sys.argv[1] if len(sys.argv) > 1 else "portal.py"
os.environ.update(QXFABE_BASE=str(base), SUPABASE_URL="https://x.supabase.co", SUPABASE_ANON_KEY="anon",
                  SUPABASE_SERVICE_KEY="servico")
spec = importlib.util.spec_from_file_location("portal", PORTAL)
p = importlib.util.module_from_spec(spec); spec.loader.exec_module(p)
U = {"tk-dono": {"id": "1", "email": "d@x.com", "app_metadata": {"nivel": "dono"}},
     "tk-adm": {"id": "2", "email": "a@x.com", "app_metadata": {"nivel": "administrador"}},
     "tk-ven": {"id": "5", "email": "v@x.com", "app_metadata": {"nivel": "leitura", "setores": ["vendas"]}},
     "tk-fin": {"id": "3", "email": "f@x.com", "app_metadata": {"nivel": "operador", "setores": ["financeiro"]}}}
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


class ReqPost(Req):
    def __init__(self, caminho, cookie, corpo):
        Req.__init__(self, caminho, cookie)
        dado = json.dumps(corpo).encode()
        self.command = "POST"; self.headers = {"Cookie": cookie, "Content-Length": str(len(dado))}
        self.rfile = io.BytesIO(dado)

rota = "/api/cobranca"
agora = datetime.now(p.FUSO)
def dia(n):
    return (agora.date() - timedelta(days=n)).isoformat()


def titulo(i, doc, dias, cliente="Loja Á", valor=100, pago=0):
    return dict(id=i, documento=doc, contraparte=cliente, vencimento=dia(dias), valor=valor, valor_pago=pago,
                status="parcial" if pago else "aberto", atualizado_em=(agora - timedelta(days=9)).isoformat())


titulos = [titulo(1, "0004696/006", 91, pago=30), titulo(2, "4696/007", -1, "LOJA A"),
           titulo(3, "2/1", 91), titulo(4, "3/1", 91, valor=100.01),
           titulo(5, "4696/1", 2, "Loja B"), titulo(6, "5", -2, "Loja C"),
           titulo(7, "6", 10), titulo(8, "7", 15, pago=20), titulo(9, "8", 5, "Loja D")]
view = [dict(id=t["id"], vencimento=t["vencimento"], em_aberto=t["valor"] - t["valor_pago"],
             credito_bancario=t["id"] == 7) for t in titulos if t["id"] != 8]
dados = {"fin": {"titulo": titulos, "v_receber_operacional": view, "acerto": [{"id": 10}],
                 "v_acerto_titulo": [{"titulo_id": 8}]},
         "com": {"cliente": [dict(nome="Loja A", telefone="123"), dict(nome="Loja B", telefone=" "),
                             dict(nome="Loja D", telefone="123"), dict(nome="Loja D", telefone=None)]}}


def ler(schema, consulta, token):
    assert token in ("tk-dono", "tk-adm")
    return dados[schema][consulta.split("?")[0]]


p.rest_todas = ler
def postar(decisao, motivo=None, obs=None, chave=None, token="tk-dono"):
    r = ReqPost(rota, "gs_acesso=" + token, dict(chave=chave or alvo, decisao=decisao, motivo=motivo, obs=obs))
    r.do_POST()
    return r.codigo


def lista():
    codigo, j = pedir(rota, "tk-dono")
    assert codigo == 200, j
    return j


for token in U:
    autorizado = token in ("tk-dono", "tk-adm")
    assert pedir("/api/eu", token)[1]["pode"]["cobranca"] is autorizado
    assert pedir(rota, token)[0] == (200 if autorizado else 403)
    pagina = Req("/cobranca", "gs_acesso=" + token)
    pagina.do_GET()
    assert pagina.codigo == (200 if autorizado else 403)
    assert (b"cobranca.js" in pagina.wfile.getvalue()) == autorizado
    if not autorizado:
        assert postar("cobrar", chave="x", token=token) == 403
assert p.coisa_da_tela("/cobranca") == p.coisa_da_tela("/cobranca.html") == "cobranca"
j = lista()
assert j["fora"] == {"credito_bancario": {"n": 1, "total": 100}, "troca": {"n": 1, "total": 80}}
assert j["fonte"]["dias"] == 9 and dia(9)[5:].split("-")[::-1] == j["aviso"].split()[4].strip(".").split("/")
titulos[0]["atualizado_em"] = (agora - timedelta(days=7)).isoformat()
assert lista()["aviso"] is None
notas = j["notas"]
assert [n["dias_vencida"] for n in notas] == [91, 91, 91, 5, 2, 0]
a, b, c, d, e, f = notas
assert a["documento"] == e["documento"] == "4696" and a["chave"] != e["chave"]
assert [x["parcela"] for x in a["parcelas"]] == ["006", "007"] and a["total_em_aberto"] == 170
assert a["tem_telefone"] and e["tem_telefone"] is False and d["tem_telefone"] is f["tem_telefone"] is None
def sinais(n):
    return {s["tipo"] for s in n["sinais"]}
assert sinais(a) == {"parcial", "antiga", "outra_nota"} and sinais(b) == {"antiga", "outra_nota"}
assert sinais(c) == {"antiga"} and sinais(e) == {"sem_telefone"} and sinais(f) == {"sem_cadastro"}
alvo = a["chave"]
assert postar("cobrar", chave="ausente") == postar("inválida") == 400
assert postar("segurar") == postar("segurar", "inválido") == postar("segurar", "outro", "a"*201) == 400
assert postar("cobrar") == 200
arquivo = Path(p.DECISOES_COBRANCA)
assert json.loads(arquivo.read_text(encoding="utf-8"))[alvo]["por"] == U["tk-dono"]["email"]
def marca():
    return lista()["notas"][0]["decisao"]
assert marca()["decisao"] == "cobrar" and not marca()["a_rever"] and "assinatura" not in marca()
view[0]["em_aberto"] -= 1
assert marca()["a_rever"]
assert postar("segurar", "nota cancelada") == 200 and marca()["motivo"] == "nota cancelada" and not marca()["a_rever"]
assert postar("segurar", "outro", "a"*200) == 200 and marca()["obs"] == "a"*200
assert postar(None) == 200 and marca() is None and alvo not in json.loads(arquivo.read_text(encoding="utf-8"))
log = (Path(p.ACESSOS) / "registro.jsonl").read_text(encoding="utf-8")
assert "Loja" not in log and len(log.splitlines()) == 4 and p.eh_acao("cobranca:decisao")
for linha in log.splitlines():
    entrada = json.loads(linha)
    assert entrada["acao"] == "cobranca:decisao" and entrada["alvo"] == alvo
print("Cobrança: acesso, conciliação, fonte, decisões, revisão e registro OK")
