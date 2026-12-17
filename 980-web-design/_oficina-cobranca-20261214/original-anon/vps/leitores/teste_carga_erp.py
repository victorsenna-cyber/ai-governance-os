#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Teste da carga do ERP no banco (26/11/2026), com leituras sintéticas e banco falso.  python3 -X utf8 teste_carga_erp.py"""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carga_erp as C

REC = {"tipo": "receber", "conferencia": {"fecha_com_o_total_do_erp": True}, "linhas": [
    {"cliente_codigo": "00001", "cliente": "CLIENTE TES", "tipo_documento": "NP", "documento": "000001/001", "emissao": "2026-10-01",
     "vencimento": "2026-11-01", "valor_capital": 1000.0, "capital_recebido": 200.0},
    {"cliente_codigo": "00002", "cliente": "OUTRO CLIEN", "tipo_documento": "DOC", "documento": "0000002/001", "emissao": "2026-11-01",
     "vencimento": "2026-11-30", "valor_capital": 500.0, "capital_recebido": 0.0}]}
PAG = {"tipo": "pagar", "conferencia": {"fecha_com_o_total_do_erp": True}, "linhas": [
    {"empresa": "01", "fornecedor_codigo": "00010", "fornecedor": "12.345.678 FORNECEDOR TESTE", "tipo": "FT", "documento": "000123/001",
     "emissao": "2026-11-01", "vencimento": "2026-11-10", "valor_documento": 1200.0, "valor_pago": 0.0},
    {"empresa": "01", "fornecedor_codigo": "00011", "fornecedor": "OUTRO", "tipo": "NF", "documento": "9/001",
     "emissao": "2026-11-01", "vencimento": "2026-11-30", "valor_documento": 0.0, "valor_pago": 0.0}]}
VEN = {"tipo": "vendas", "conferencia": {"fecha_com_o_total_do_erp": True}, "linhas": [
    {"data": "2026-11-23", "pedido": "0000001", "nota": "11", "cliente_codigo": "00001", "total": 2100.0},
    {"data": "2026-11-23", "pedido": "0000002", "nota": "", "cliente_codigo": "00002", "total": 900.0},
    {"data": "2026-11-23", "pedido": "0000003", "nota": "12", "cliente_codigo": "00009", "total": 0.0}]}


class BancoFalso:
    def __init__(self, abertos=(), clientes=(), carregadas=()):
        self.abertos, self.clientes, self.carregadas = list(abertos), list(clientes), set(carregadas)
        self.gravado, self.mudado, self.ingestoes = {}, [], []

    def get(self, schema, consulta):
        return self.clientes if consulta.startswith("cliente") else self.abertos

    def upsert(self, schema, tabela, linhas):
        self.gravado.setdefault(f"{schema}.{tabela}", []).extend(linhas)

    def patch(self, schema, tabela, ids, corpo):
        self.mudado.append((ids, corpo))

    def ja_carregada(self, fonte, ident):
        return (fonte, ident) in self.carregadas

    def ingestao(self, fonte, ident, lidas, novas, erro=None):
        self.ingestoes.append((fonte, ident, lidas, novas, erro))


ok = 0
linhas, ign = C.titulos(REC)
assert ign == 0 and [x["status"] for x in linhas] == ["parcial", "aberto"] and linhas[0]["valor_pago"] == "200.00"
assert linhas[0]["origem_ref"] == "receber:NP:000001/001:00001" and linhas[0]["entidade_id"] == 1; ok += 1
# O crédito segue no retrato bruto da carga mesmo quando sai do painel.
credito = dict(REC["linhas"][0], cliente_codigo="00105", tipo_documento="CAR", tipo_exclusao="credito_bancario")
b = BancoFalso(abertos=[{"id": 5, "origem_ref": "receber:CAR:000001/001:00105"}])
C.carregar(b, "receber", "id-credito", dict(REC, linhas=[credito]))
assert not b.mudado and b.gravado["fin.titulo"][0]["status"] == "parcial"; ok += 1
linhas, ign = C.titulos(PAG)
assert ign == 1 and len(linhas) == 1 and linhas[0]["contraparte"] == "00010-*** FORNECEDOR TESTE"; ok += 1   # documento mascarado
dup = {**REC, "linhas": REC["linhas"] + [REC["linhas"][0]]}
try:
    C.titulos(dup); raise AssertionError("chave repetida devia parar")
except ValueError:
    ok += 1
vs, ign = C.vendas(VEN, {"00001": 7})
assert len(vs) == 1 and ign == 2 and vs[0]["cliente_id"] == 7 and vs[0]["origem_ref"] == "pedido:0000001"; ok += 1
assert C.baixados([{"id": 1, "origem_ref": "receber:NP:000001/001:00001"}, {"id": 9, "origem_ref": "receber:X:velho:1"}],
                  C.titulos(REC)[0]) == [9]; ok += 1                                      # sumiu do retrato → baixado
b = BancoFalso(abertos=[{"id": 9, "origem_ref": "receber:X:velho:1"}])
frase, n = C.carregar(b, "receber", "id-r", REC)
assert n == 2 and len(b.gravado["fin.titulo"]) == 2 and b.mudado == [([9], {"status": "pago"})] and "1 saíram" in frase; ok += 1
b = BancoFalso(abertos=[{"id": 9, "origem_ref": "receber:X:velho:1"}])
C.carregar(b, "receber", "id-r", REC, ensaio=True)
assert not b.gravado and not b.mudado; ok += 1                                             # ensaio não grava
b = BancoFalso(clientes=[{"id": 7, "codigo_erp": "00001"}])
frase, n = C.carregar(b, "vendas", "id-v", VEN)
assert n == 1 and b.gravado["com.venda"][0]["cliente_id"] == 7; ok += 1
with tempfile.TemporaryDirectory() as base:                                                # só a mais nova, só do leitor do ERP
    os.makedirs(os.path.join(base, "importacoes")); os.makedirs(os.path.join(base, "leituras"))
    def poe(ident, leitura, **reg):
        with open(os.path.join(base, "importacoes", ident + ".json"), "w", encoding="utf-8") as f:
            json.dump({"id": ident, "estado": "lido", "leitor": "leitor_erp", **reg}, f)
        with open(os.path.join(base, "leituras", ident + ".json"), "w", encoding="utf-8") as f:
            json.dump(leitura, f)
    poe("20261120-000000-aaaaaa", REC)
    poe("20261123-000000-bbbbbb", REC)
    poe("20261124-000000-cccccc", PAG, leitor=None)                                        # lido pela IA: fica fora
    poe("20261125-000000-dddddd", {**VEN, "conferencia": {}})                              # não fechou: fica fora
    m = C.mais_novas(base)
    assert list(m) == ["receber"] and m["receber"][0] == "20261123-000000-bbbbbb", m
    ok += 1

    # No mesmo segundo, o sufixo aleatório não pode escolher o relatório mais antigo.
    poe("20261126-000000-ffffff", REC, recebido_ns=1)
    poe("20261126-000000-aaaaaa", REC, recebido_ns=2)
    m = C.mais_novas(base)
    assert m["receber"][0] == "20261126-000000-aaaaaa"
    ok += 1

from unittest.mock import patch
b = BancoFalso()
ident = "20261126-000000-aaaaaa"
with patch.object(C, "mais_novas", return_value={"receber": (ident, REC)}):
    with patch.object(b, "upsert", side_effect=RuntimeError("falha transitória")):
        assert C.carregar_pendentes(b) == 1 and b.ingestoes[-1][-1] == "falha transitória"
    assert C.carregar_pendentes(b) == 0 and b.ingestoes[-1][-1] is None
    b.carregadas.add(("erp:receber", ident))
    with patch.object(b, "upsert", side_effect=AssertionError("duplicou carga")):
        assert C.carregar_pendentes(b) == 0 and len(b.ingestoes) == 2
    ok += 1

if os.name == "posix":
    from pathlib import Path
    import fcntl

    with tempfile.TemporaryDirectory() as pasta:
        fila = Path(pasta) / "fila-carga-erp"
        fila.mkdir()
        aviso = fila / "pendente"
        aviso.touch()

        def durante_carga(banco):
            assert not aviso.exists()
            with (fila / "carga.lock").open("a") as outra_trava:
                try:
                    fcntl.flock(outra_trava, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    pass
                else:
                    raise AssertionError("duas cargas puderam adquirir a mesma trava")
            aviso.touch()
            return 0

        with patch.object(C, "BASE", pasta), patch.object(C, "Banco", return_value=b), patch.object(
                C, "carregar_pendentes", side_effect=durante_carga):
            assert C.main() == 0 and aviso.exists()
        ok += 1
print(f"{ok} casos OK")
