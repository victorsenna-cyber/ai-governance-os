#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""R6 · leitura do ERP → banco (fin.titulo e com.venda). Sem IA. 26/11/2026.

A tela Importar já mostra o relatório lido (portal/leitor_erp.py → /opt/qxfabe/leituras/<id>.json). Esta carga leva a
leitura para o banco, que é de onde a tela Hoje tira A receber, A pagar, Vencido e Faturado (falta 4 da DEC-JD-35):

  * a receber e a pagar → fin.titulo (entidade 1, a Qxfaby PJ), por (origem, origem_ref): valor = capital do título,
    valor_pago = o que o ERP já baixou dele; em aberto = valor − valor_pago, a mesma conta dos rodapés do ERP;
  * o relatório do ERP é o retrato inteiro do que está em aberto: título do ERP que estava aberto no banco e sumiu do
    retrato novo saiu do ERP (baixado), e passa a 'pago';
  * pedidos de venda com nota emitida → com.venda (faturado), por pedido; sem nota, ou de valor zero, não é faturado;
  * cada carga grava uma linha em ops.ingestao (rotina R6, fonte erp:receber · erp:pagar · erp:vendas, arquivo = id da
    leitura). Leitura já carregada com status ok não se carrega de novo.

Só carrega a leitura mais nova de cada tipo, e só a que o leitor do ERP fechou com o total impresso (leitor=leitor_erp).
CPF e CNPJ que o ERP imprime junto do nome saem mascarados.

    python3 carga_erp.py              (o timer roda: qxfabe-carga-erp.timer)
    python3 carga_erp.py --ensaio     só monta e conta, não grava
Chaves: SUPABASE_URL e SUPABASE_SERVICE_KEY (/etc/qxfabe/login.env, pelo systemd).
"""
import glob, json, os, re, sys
from pathlib import Path
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crm_twenty import http                                   # o mesmo cliente HTTP com novas tentativas da ponte do CRM

BASE = os.environ.get("QXFABE_BASE", "/opt/qxfabe")
ENTIDADE = int(os.environ.get("QXFABE_ENTIDADE_PJ", "1"))   # nucleo.entidade 1 = Qxfaby PJ (conferido 26/11/2026)
ORIGEM = "erp_pdf"
FONTES = {"receber": "erp:receber", "pagar": "erp:pagar", "vendas": "erp:vendas"}   # as mesmas do portal (FONTES)
LOTE = 500
DOC = re.compile(r"\d{2,3}\.\d{3}\.\d{3}(?:[/-]\d{2,4})*(?:-\d{2})?|\d{3}\.\d{3}\.\d{3}-\d{2}")


def mascarar(texto):
    return DOC.sub("***", texto or "").strip()


def d(v):
    return Decimal(str(v)).quantize(Decimal(".01"))


def titulos(leitura):
    """Linhas de fin.titulo a partir de uma leitura de receber ou pagar. Devolve (linhas, ignoradas)."""
    tipo, saida, ignoradas = leitura["tipo"], [], 0
    for r in leitura["linhas"]:
        if tipo == "receber":
            valor, pago = d(r["valor_capital"]), d(r["capital_recebido"])
            contraparte = f'{r["cliente_codigo"]}-{mascarar(r["cliente"])}'
            ref = f'receber:{r["tipo_documento"]}:{r["documento"]}:{r["cliente_codigo"]}'
        else:
            valor, pago = d(r["valor_documento"]), d(r["valor_pago"])
            contraparte = f'{r["fornecedor_codigo"]}-{mascarar(r["fornecedor"])}'
            ref = f'pagar:{r["empresa"]}:{r["fornecedor_codigo"]}:{r["tipo"]}:{r["documento"]}'
        if valor <= 0:
            ignoradas += 1
            continue
        status = "pago" if pago >= valor else "parcial" if pago > 0 else "aberto"
        saida.append({"entidade_id": ENTIDADE, "sentido": tipo, "contraparte": contraparte, "documento": r["documento"],
                      "emissao": r["emissao"], "vencimento": r["vencimento"], "valor": str(valor), "valor_pago": str(pago),
                      "status": status, "origem": ORIGEM, "origem_ref": ref})
    refs = [x["origem_ref"] for x in saida]
    if len(refs) != len(set(refs)):
        raise ValueError(f"{tipo}: chave repetida no relatório; a carga não grava para não somar duas vezes")
    return saida, ignoradas


def vendas(leitura, clientes_por_codigo):
    """Linhas de com.venda: pedido com nota emitida e valor > 0. Devolve (linhas, ignoradas)."""
    saida, ignoradas = [], 0
    for r in leitura["linhas"]:
        if not r["nota"] or Decimal(str(r["total"])) <= 0:
            ignoradas += 1
            continue
        saida.append({"cliente_id": clientes_por_codigo.get(r["cliente_codigo"]), "data": r["data"],
                      "valor": str(d(r["total"])), "documento": r["nota"], "produto": None, "quantidade": None,
                      "origem": ORIGEM, "origem_ref": f'pedido:{r["pedido"]}'})
    return saida, ignoradas


def baixados(abertos_no_banco, retrato):
    """ids de títulos do ERP abertos no banco que não estão no retrato novo (saíram do ERP)."""
    refs = {x["origem_ref"] for x in retrato}
    return [x["id"] for x in abertos_no_banco if x["origem_ref"] not in refs]


def mais_novas(base=BASE):
    """{tipo: (id, leitura)} da leitura mais nova de cada tipo, lida pelo leitor do ERP."""
    escolha = {}
    ordem = {}
    for caminho in sorted(glob.glob(os.path.join(base, "importacoes", "*.json"))):
        try:
            with open(caminho, encoding="utf-8") as f:
                reg = json.load(f)
        except (OSError, ValueError):
            continue
        if reg.get("estado") != "lido" or reg.get("leitor") != "leitor_erp":
            continue
        arq = os.path.join(base, "leituras", reg["id"] + ".json")
        try:
            with open(arq, encoding="utf-8") as f:
                leitura = json.load(f)
        except (OSError, ValueError):
            continue
        if leitura.get("tipo") in FONTES and (leitura.get("conferencia") or {}).get("fecha_com_o_total_do_erp"):
            tipo = leitura["tipo"]
            ident = reg["id"]
            chegada = (ident[:15], reg.get("recebido_ns") or 0, ident)
            if tipo not in ordem or chegada > ordem[tipo]:
                ordem[tipo] = chegada
                escolha[tipo] = (ident, leitura)
    return escolha


class Banco:
    def __init__(self):
        self.url = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1/"
        k = os.environ.get("SUPABASE_SERVICE_KEY") or os.environ["SUPABASE_SERVICE_ROLE_KEY"]
        self.cab = {"apikey": k, "Authorization": "Bearer " + k, "Content-Type": "application/json"}

    def get(self, schema, consulta):
        saida, desde = [], 0
        while True:
            j, _ = http("GET", f"{self.url}{consulta}&offset={desde}&limit=1000", {**self.cab, "Accept-Profile": schema})
            saida += j
            if len(j) < 1000:
                return saida
            desde += 1000

    def upsert(self, schema, tabela, linhas):
        for i in range(0, len(linhas), LOTE):
            http("POST", f"{self.url}{tabela}?on_conflict=origem,origem_ref",
                 {**self.cab, "Content-Profile": schema, "Prefer": "resolution=merge-duplicates,return=minimal"},
                 linhas[i:i + LOTE])

    def patch(self, schema, tabela, ids, corpo):
        for i in range(0, len(ids), 100):
            http("PATCH", f"{self.url}{tabela}?id=in.(" + ",".join(map(str, ids[i:i + 100])) + ")",
                 {**self.cab, "Content-Profile": schema, "Prefer": "return=minimal"}, corpo)

    def ja_carregada(self, fonte, ident):
        return bool(self.get("ops", f"ingestao?select=id&fonte=eq.{fonte}&arquivo=eq.{ident}&status=eq.ok"))

    def ingestao(self, fonte, ident, lidas, novas, erro=None):
        http("POST", self.url + "ingestao", {**self.cab, "Content-Profile": "ops", "Prefer": "return=minimal"},
             {"rotina": "R6", "fonte": fonte, "arquivo": ident, "lidas": lidas, "novas": novas,
              "status": "erro" if erro else "ok", "erro": (erro or None) and erro[:500], "cursor": ident})


def carregar(banco, tipo, ident, leitura, ensaio=False):
    fonte = FONTES[tipo]
    if tipo == "vendas":
        mapa = {c["codigo_erp"]: c["id"] for c in banco.get("com", "cliente?select=id,codigo_erp&codigo_erp=not.is.null&order=id")}
        linhas, ign = vendas(leitura, mapa)
        sem_cliente = sum(1 for x in linhas if x["cliente_id"] is None)
        if not ensaio:
            banco.upsert("com", "venda", linhas)
        return f"{fonte}: {len(linhas)} vendas faturadas ({ign} sem nota ou de valor zero; {sem_cliente} sem cliente no banco)", len(linhas)
    linhas, ign = titulos(leitura)
    abertos = banco.get("fin", f"titulo?select=id,origem_ref&origem=eq.{ORIGEM}&sentido=eq.{tipo}&status=in.(aberto,parcial)&order=id")
    saiu = baixados(abertos, linhas)
    if not ensaio:
        banco.upsert("fin", "titulo", linhas)
        if saiu:
            banco.patch("fin", "titulo", saiu, {"status": "pago"})
    return f"{fonte}: {len(linhas)} títulos ({ign} de valor zero), {len(saiu)} saíram do ERP", len(linhas)


def carregar_pendentes(banco, ensaio=False):
    falhou = False
    for tipo, (ident, leitura) in sorted(mais_novas().items()):
        fonte = FONTES[tipo]
        try:
            if not ensaio and banco.ja_carregada(fonte, ident):
                continue
            frase, n = carregar(banco, tipo, ident, leitura, ensaio)
            print(("ensaio · " if ensaio else "") + frase)
            if not ensaio:
                banco.ingestao(fonte, ident, len(leitura["linhas"]), n)
        except (RuntimeError, ValueError, KeyError) as e:
            falhou = True
            print(f"{fonte}: {e}", file=sys.stderr)
            if not ensaio:
                try:
                    banco.ingestao(fonte, ident, len(leitura.get("linhas") or []), None, str(e))
                except RuntimeError:
                    pass
    return 1 if falhou else 0


def main():
    if "--ensaio" in sys.argv[1:]:
        return carregar_pendentes(Banco(), ensaio=True)

    import fcntl
    fila = Path(BASE) / "fila-carga-erp"
    with (fila / "carga.lock").open("a") as trava:
        fcntl.flock(trava, fcntl.LOCK_EX)
        # Um aviso que chegar depois deste ponto pede outra rodada.
        # Em caso de falha, o timer repassa leituras sem ingestão OK.
        (fila / "pendente").unlink(missing_ok=True)
        return carregar_pendentes(Banco())


if __name__ == "__main__":
    sys.exit(main())
