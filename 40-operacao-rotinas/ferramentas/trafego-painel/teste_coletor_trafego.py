"""Verificação local do cartão 047, sem credenciais ou serviços externos."""
import contextlib
import datetime as dt
import io
import json
import re
import sqlite3
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import coletar_trafego as ct

PASTA = Path(__file__).resolve().parent
FIXTURE = PASTA / "fixture_trafego.json"
CONTA = {"id": "777739433738233", "nome": "Continuum"}
INICIO, FIM = "2026-11-20", "2026-11-21"


def seca():
    return ct.rodada(CONTA, INICIO, FIM, FIXTURE, False)


class Teste(unittest.TestCase):
    def setUp(self):
        for metodo in ("http", "token"):
            bloqueio = patch.object(ct, metodo, side_effect=AssertionError(metodo))
            bloqueio.start()
            self.addCleanup(bloqueio.stop)

    def test_diario_e_entidades(self):
        corpo = seca()
        dias, entidades = corpo["p_diario"], corpo["p_entidades"]
        self.assertTrue(corpo["p_conta"]["ok"])
        self.assertEqual(corpo["p_conta"]["linhas"], 12)
        self.assertEqual({r["nivel"] for r in dias}, {"anuncio", "campanha", "conjunto"})
        self.assertEqual({r["dia"] for r in dias}, {INICIO, FIM})
        self.assertEqual(set(dias[0]), set("""conta_id conta_nome nivel entidade_id entidade_nome campanha_id
            campanha_nome conjunto_id dia gasto impressoes alcance cliques_link ctr cpm resultado_tipo
            resultados custo_resultado conversas seguidores visitas_perfil atualizado_em""".split()))
        self.assertEqual(set(entidades[0]), set("""conta_id nivel entidade_id entidade_nome campanha_id
            conjunto_id status_efetivo objetivo otimizacao orcamento_diario criado_em miniatura_url atualizado_em""".split()))
        self.assertEqual([dias[0][k] for k in ("ctr", "gasto", "cpm", "conversas", "seguidores", "custo_resultado")],
                         [0.016, 8.10, 16.20, 2, 1, 4.05])
        self.assertIsNone(dias[0]["conjunto_id"])
        vazio, visitas = [r for r in dias if r["entidade_id"] == "302"]
        self.assertEqual((vazio["resultados"], vazio["custo_resultado"]), (0, None))
        self.assertEqual([visitas[k] for k in ("resultado_tipo", "resultados", "visitas_perfil", "conversas",
                                               "custo_resultado")], ["profile_visit_view", 3, 3, 0, 2.70])
        self.assertEqual(entidades[0]["orcamento_diario"], 31)
        self.assertEqual(entidades[-1]["otimizacao"], "CONVERSATIONS")
        self.assertIsNone(entidades[-1]["miniatura_url"])
        self.assertTrue(entidades[-2]["miniatura_url"])

    def test_resultados_de_visita_por_dia(self):
        corpo = ct.rodada(CONTA, "2026-11-21", "2026-11-23", FIXTURE, False)
        self.assertTrue(corpo["p_conta"]["ok"])
        perfil = [(r["dia"], r["visitas_perfil"], r["resultado_tipo"], r["resultados"], r["custo_resultado"])
                  for r in corpo["p_diario"] if r["campanha_id"] == "120253601254100334"]
        self.assertEqual(sorted(perfil), [
            ("2026-11-21", 14, "profile_visit_view", 14, 0.75),
            ("2026-11-22", 38, "profile_visit_view", 38, 0.50),
            ("2026-11-23", 9, "profile_visit_view", 9, 1.25),
        ])
        conversa = next(r for r in corpo["p_diario"] if r["campanha_id"] == "101")
        self.assertEqual((conversa["resultado_tipo"], conversa["visitas_perfil"]),
                         ("onsite_conversion.messaging_conversation_started_7d", 0))

    def test_visita_so_em_actions(self):
        itens = ct.ler_json(FIXTURE)[CONTA["id"]]["campaign"]["inicio"]["data"]
        item = next(r for r in itens if r["campaign_id"] == "120253601254100334")
        linha = ct.diario(CONTA, "campanha", "campaign", {**item, "results": []})
        self.assertEqual((linha["visitas_perfil"], linha["resultado_tipo"], linha["custo_resultado"]),
                         (14, None, None))

    def test_upserts_da_migration_em_memoria(self):
        # Exercita as PKs e as cláusulas ON CONFLICT da 030. O transporte JSONB,
        # o PL/pgSQL e as policies ficam para a aplicação real no PostgreSQL.
        sql = (PASTA / "030-trafego.sql").read_text(encoding="utf-8-sig").replace("public.", "")
        banco = sqlite3.connect(":memory:")
        self.addCleanup(banco.close)
        primeiro, segundo = seca(), seca()
        segundo["p_diario"][0]["gasto"] = 9
        for tabela, chave in (("trafego_diario", "p_diario"), ("trafego_entidades", "p_entidades")):
            ddl = re.search(rf"create table if not exists {tabela} .*?;", sql, re.S)[0]
            banco.execute(ddl.replace("default now()", "default current_timestamp"))
            conflito = re.search(rf"insert into {tabela} \(.*?\n    (on conflict .*?);", sql, re.S)[1]
            campos = list(primeiro[chave][0])
            gravar = (f"insert into {tabela} ({', '.join(campos)}) values "
                      f"({', '.join(':' + c for c in campos)}) {conflito}")
            for corpo in (primeiro, segundo, primeiro):
                banco.executemany(gravar, corpo[chave])
            self.assertEqual(banco.execute(f"select count(*) from {tabela}").fetchone()[0], len(primeiro[chave]))
        self.assertEqual(banco.execute("select gasto from trafego_diario where nivel='campanha' and dia=?",
                                      (INICIO,)).fetchone()[0], 9)

    def test_falha_na_segunda_pagina_publica_so_recibo(self):
        dados = ct.ler_json(FIXTURE)
        del dados[CONTA["id"]]["ad"]["pagina2"]
        with patch.object(ct, "ler_json", return_value=dados), patch.object(ct, "publicar") as rpc:
            rpc.return_value = {"ok": False, "linhas": 0}
            recibo = ct.rodada(CONTA, INICIO, FIM, FIXTURE, True)
        corpo, = rpc.call_args.args
        self.assertEqual((corpo["p_diario"], corpo["p_entidades"]), ([], []))
        self.assertFalse(recibo["ok"])
        self.assertIn("pagina2", recibo["erro"])

    def test_token_e_rede(self):
        with patch.object(ct, "token", return_value=""):
            recibo = ct.rodada(CONTA, INICIO, FIM, None, True)
        self.assertFalse(recibo["ok"])
        self.assertIn("META_API_TOKEN", recibo["erro"])
        self.assertIn("TRAFEGO_TOKEN", recibo["erro"])
        with patch.object(ct, "publicar", side_effect=RuntimeError("Supabase: falha de conexão")):
            recibo = ct.rodada(CONTA, INICIO, FIM, FIXTURE, True)
        self.assertEqual((recibo["ok"], recibo["linhas"]), (False, 0))
        self.assertIn("conexão", recibo["erro"])

    def test_confirmacao_perdida(self):
        with patch.object(ct, "publicar", side_effect=[RuntimeError("resposta perdida"),
                          {"ok": True, "linhas": 11}]) as rpc:
            recibo = ct.rodada(CONTA, INICIO, FIM, FIXTURE, True)
        original, consulta = [chamada.args[0] for chamada in rpc.call_args_list]
        self.assertEqual(original["p_conta"]["inicio"], consulta["p_conta"]["inicio"])
        self.assertEqual((consulta["p_diario"], consulta["p_entidades"]), ([], []))
        self.assertEqual((recibo["ok"], recibo["linhas"], recibo["erro"]), (True, 11, None))

    def test_cli_selecao_e_periodos(self):
        class Data(dt.date):
            @classmethod
            def today(cls):
                return cls(2026, 11, 22)

        for selecao in (["--todas"], ["--conta", CONTA["id"], "--conta", CONTA["id"]]):
            for periodo, esperado in (([], 9), (["--dias", "2"], 5), (["--desde", INICIO], 9)):
                saida = io.StringIO()
                with patch.object(ct.dt, "date", Data), contextlib.redirect_stdout(saida), patch.object(
                        sys, "argv", ["coletar", "--fixture", str(FIXTURE), *selecao, *periodo]):
                    self.assertEqual(ct.main(), 0)
                corpo, = json.loads(saida.getvalue())
                self.assertEqual(len(corpo["p_diario"]), esperado)
                self.assertNotIn("p_token", corpo)


if __name__ == "__main__":
    unittest.main()
