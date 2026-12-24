"""Programação de entregas, com o arnês HTTP e a RLS de teste_ligar.py.
Uso: python -X utf8 teste_entregas.python3 portal.py
"""
import io
from contextlib import redirect_stdout
from datetime import timedelta
from urllib.parse import parse_qs

# A suíte original também roda ao importar. As contagens aqui são só de entregas.
with redirect_stdout(io.StringIO()):
    import teste_ligar as h

p = h.p
h.B["entrega"] = []
h.B["marca"] = []
h.B["ingestao"] = []
h.ok = 0
confere = h.confere
registro = []
p.registrar = lambda *args: registro.append(args)
p.nome_de = lambda email: {"v@x.com": "Comercial", "d@x.com": "Direção"}[email]


def ler(schema, consulta, token=None, contar=False):
    tabela, _, query = consulta.partition("?")
    linhas, total = h.falso_rest(schema, consulta, token, contar)
    if tabela not in ("cliente", "entrega") or contar:
        return linhas, total
    assert token in h.U
    q = parse_qs(query)
    for campo in ("id", "data_prevista", "data_aviso", "grupo", "status", "nome"):
        for filtro in q.get(campo, []):
            op, valor = filtro.split(".", 1)
            def aceita(linha):
                v = str(linha.get(campo))
                if op == "eq": return v == valor
                if op == "neq": return v != valor
                if op == "gte": return v >= valor
                if op == "lte": return v <= valor
                if op == "lt": return v < valor
                if op == "ilike": return valor.strip("%").casefold() in v.casefold()
                if op == "in": return v in valor.strip("()").split(",")
                raise AssertionError(op)
            linhas = list(filter(aceita, linhas))
    campos = q["select"][0].split(",")
    return [{k: r.get(k) for k in campos} for r in linhas[:int(q.get("limit", [1000])[0])]], total


def escrever(metodo, schema, consulta, corpo=None):
    if metodo != "PATCH":
        return h.falso_escrever(metodo, schema, consulta, corpo)
    tabela, filtros = h.filtro(consulta)
    assert ("origem", "tela") in filtros
    linhas = [r for r in h.B[tabela] if all(str(r.get(k)) == v for k, v in filtros)]
    for r in linhas:
        r.update(corpo)
    return linhas


p.rest_ler, p.rest_escrever = ler, escrever
api = "/api/entregas"
def get(sufixo="", quem="tk-ven"):
    return h.chamar("GET", api + sufixo, quem=quem)[:2]


def post(sufixo, corpo, quem="tk-ven"):
    return h.chamar("POST", api + sufixo, corpo, quem)[:2]


def data(n):
    return (h.HOJE + timedelta(days=n)).isoformat()


base = dict(cliente_id=1, cliente="Ignorar", cidade="Ignorar", produto="Placa", quantidade=2,
            data_prevista=data(0), veiculo="Caminhão 1", montagem=True)
confere(get(quem=None)[0] == 401, "agenda exige login")
confere(p.coisa_da_tela("/entregas") == "entregas", "permissão da página")
for quem, programar, desfecho in (("tk-ven", True, True), ("tk-log", False, True),
                                  ("tk-fin", False, False), ("tk-venlei", False, False)):
    c, agenda = get(quem=quem)
    confere(c == 200 and agenda["pode"] == dict(programar=programar, desfecho=desfecho), "agenda por papel " + quem)
    if not programar:
        confere(post("", base, quem)[0] == 403, "criação negada " + quem)
confere(len(get()[1]["dias"]) == 14 and len(get("?dias=100")[1]["dias"]) == 31, "padrão e teto de dias")
confere(get("?dias=abc")[0] == 400 and get("?de=2026-02-30")[0] == 400, "período inválido")
confere(get("/clientes?q=C")[1] == [], "busca curta vazia")
clientes = get("/clientes?q=cliente")[1]
confere(len(clientes) == 8 and all(set(c) == {"id", "nome", "cidade"} for c in clientes), "busca limitada sem dados privados")
for campo, valor in (("quantidade", 0), ("quantidade", "NaN"), ("data_prevista", data(-2)),
                     ("data_prevista", data(200)), ("data_prevista", ""), ("observacao", "x"*300),
                     ("produto", ""), ("produto", "x"*121), ("veiculo", "x"*61), ("cliente_id", 999)):
    confere(post("", dict(base, **{campo: valor}))[0] in (400, 404), "validação de " + campo)
confere(post("", dict(base, cliente_id=None, cliente=""))[0] == 400, "cliente obrigatório")
for valor in ("http://maps.google.com/", "https://example.invalid/maps", "https://www.waze.com/",
              "www.google.com/maps", 123):
    confere(post("", dict(base, localizacao=valor))[0] == 400, "localização inválida recusada")
c, r = post("", dict(base, localizacao="https://maps.app.goo.gl/exemplo"))
ident = r["id"]
rota = "/" + str(ident)
confere(c == 201 and h.B["entrega"][0]["criado_por"] == h.U["tk-ven"]["email"], "vendas programa")
confere(h.B["entrega"][0]["cliente"] == h.CLI[0]["nome"] and h.B["entrega"][0]["cidade"] == h.CLI[0]["cidade"], "cliente e cidade vêm do banco")
painel = h.chamar("GET", "/api/painel", quem="tk-log")[1]["entregas"]
confere(painel["a_entregar"] == painel["hoje_n"] == 1 and painel["aviso"] is None and painel["do_dia"][0]["chave"] == p.chave_entrega(h.B["entrega"][0]), "entrega de hoje no painel sem aviso")
retirada = dict(base, cliente_id=None, cliente="Cliente livre", modo="retirada", quantidade=1)
segundo = post("", retirada, "tk-dono")[1]["id"]
outra = "/" + str(segundo)
confere(not h.B["entrega"][1]["veiculo"] and not h.B["entrega"][1]["montagem"], "retirada limpa veículo e montagem")
confere(len({x["origem_ref"] for x in h.B["entrega"]}) == 2, "referências únicas")
hoje = get()[1]["dias"][0]
confere(hoje["itens"][0]["localizacao"] == "https://maps.app.goo.gl/exemplo" and
        hoje["itens"][1]["localizacao"] is None, "link gravado no portal, sem localização obrigatória para carga anterior")
# 04/12/2026 (call com o Qxdonó, P-JD-02 e P-JD-03): veículo em negrito abrindo o bloco, entrega discriminada, link do mapa.
esperado = (f"Entregas de hoje, {h.HOJE:%d/%m}:\n\n*Caminhão 1*:\n1. Cliente 1 (CIDADE TESTE)\n"
            "Mapa: https://maps.app.goo.gl/exemplo\n2 Placa\nMonta com Munck\n\n"
            "*Cliente retira*:\n2. Cliente livre\n1 Placa\n\nProgramado por Comercial e Direção.")
confere(hoje["mensagem"] == esperado, "mensagem exata com dois programadores")
confere(get()[1]["dias"][1]["mensagem"] == "", "dia vazio sem mensagem")
confere(set(hoje["itens"][0]) == set(p.CAMPOS_ENTREGA) | {"chave"}, "campos públicos do item")
for quem in ("tk-fin", "tk-venlei"):
    for acao in ("remarcar", "cancelar", "desfecho"):
        confere(post(rota + "/" + acao, {}, quem)[0] == 403, "ação negada " + quem + " " + acao)
confere(post(rota + "/remarcar", dict(data_prevista=data(-1), veiculo="Caminhão 2"))[0] == 200, "remarca para ontem")
confere(get()[1]["atrasadas"][0]["id"] == ident and len(get()[1]["dias"][0]["itens"]) == 1, "atrasadas e semana separadas")
confere(post(rota + "/desfecho", dict(desfecho="retirado"), "tk-log")[0] == 400, "retirado exige retirada")
confere(post(rota + "/desfecho", dict(desfecho="entregue_montado", observacao="Concluído"), "tk-log")[0] == 200, "logística registra desfecho")
confere(not get()[1]["atrasadas"] and h.B["entrega"][0]["status"] == "entregue", "desfecho encerra atraso")
confere(post(outra + "/cancelar", {})[0] == 200 and not get()[1]["dias"][0]["itens"], "canceladas fora da agenda")
confere(registro == [(h.U[t]["email"], a, str(i)) for t, a, i in (
    ("tk-ven", "programou-entrega", ident), ("tk-dono", "programou-entrega", segundo),
    ("tk-ven", "remarcou-entrega", ident), ("tk-log", "desfecho-entrega", ident),
    ("tk-ven", "cancelou-entrega", segundo))], "registro de cada ação guarda somente o id como alvo")

# Espelho do delete por origem e do insert de ops.substituir_entregas.
def substituir_planilha(ident_planilha):
    h.B["entrega"][:] = [r for r in h.B["entrega"] if r["origem"] != "planilha"]
    h.B["entrega"].append(dict(id=ident_planilha, cliente="Cliente importado", produto="Placa",
                               quantidade=1, data_prevista=data(1), origem="planilha", status="a_entregar"))


substituir_planilha(900)
substituir_planilha(901)
confere([e["id"] for e in h.B["entrega"]] == [ident, segundo, 901], "troca de planilha preserva linhas da tela")
for acao in ("remarcar", "cancelar", "desfecho"):
    c, erro = post("/901/" + acao, {})
    confere(c == 409 and erro["erro"] == "essa entrega veio da planilha; altere lá", "planilha protegida em " + acao)
confere(get()[1]["dias"][1]["mensagem"].endswith("*Veículo a definir*:\n1. Cliente importado\n1 Placa"), "só planilha omite assinatura")
itens = [dict(cliente="Cliente", primeiro_nome=n) for n in ("Comercial", "Direção", "Comercial", "", "Gestão")]
confere(p.mensagem_do_dia(itens, data(0), data(0)).endswith("Programado por Comercial, Direção e Gestão."), "assinatura distinta em ordem")

# 12/12/2026 (P-JD-05): aviso de sexta com as entregas da semana seguinte.
from datetime import date as _date
seg = _date(2026, 12, 14)
msg = p.mensagem_da_semana({"2026-12-14": [dict(cliente="Fazenda Boa Vista", cidade="Vilhena", modo="retirada",
                                                 itens=[dict(quantidade=10, produto="Mourão 2,20")])],
                            "2026-12-16": [dict(cliente="Sítio Ipê", veiculo="Munck 1", quantidade=5, produto="Palanque")]},
                           seg)
confere(msg.startswith("Entregas programadas para a semana que vem, de 14/12 a 20/12:"), "aviso da semana: cabeçalho")
confere("*Segunda, 14/12*\n- Fazenda Boa Vista (Vilhena) · cliente retira · 10 Mourão 2,20" in msg, "aviso da semana: retirada")
confere("*Quarta, 16/12*\n- Sítio Ipê · Munck 1 · 5 Palanque" in msg, "aviso da semana: veículo e itens")
confere("Terça" not in msg, "aviso da semana: dia vazio fica fora")
confere(p.mensagem_da_semana({}, seg) == "", "aviso da semana: semana vazia não gera aviso")
alvo = h.HOJE + timedelta(days=1)
segunda = alvo - timedelta(days=alvo.weekday())
_original = p.dia_ligar
try:
    p.dia_ligar = lambda *a, **k: (segunda - timedelta(days=3)).isoformat()
    c, corpo = get()
    confere(c == 200 and corpo["semana_que_vem"] and corpo["semana_que_vem"]["de"] == segunda.isoformat(),
            "sexta: a agenda traz o aviso da semana que vem")
    p.dia_ligar = lambda *a, **k: segunda.isoformat()
    confere(get()[1]["semana_que_vem"] is None, "fora de sexta a domingo, sem aviso da semana")
finally:
    p.dia_ligar = _original
print(f"\n{h.ok} conferências passaram")
