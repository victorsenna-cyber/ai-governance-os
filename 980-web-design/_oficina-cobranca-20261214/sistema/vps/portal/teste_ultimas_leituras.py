import unittest
from unittest.mock import patch
from urllib.parse import parse_qs

import portal


class UltimasLeituras(unittest.TestCase):
    def test_visao_disponivel_preserva_ultimo_ok_e_erro_recente(self):
        fonte = portal.FONTES["receber"]
        ultimo_ok = "2026-11-25T09:00:00+00:00"
        erro = "2026-11-26T09:00:00+00:00"
        linhas = [
            dict(fonte=fonte, iniciada_em=erro, status="erro"),
            dict(fonte=fonte, iniciada_em=ultimo_ok, status="ok"),
        ]
        with patch.object(portal, "BANCO_0009", True), patch.object(
                portal, "rest_todas", return_value=linhas) as visao, patch.object(portal, "rest_ler") as legado:
            leituras = portal.ultimas_leituras()
        self.assertEqual(portal.fonte_de(leituras, "receber"), {"quando": ultimo_ok, "status": "erro"})
        self.assertEqual(leituras[fonte]["quando"], erro)
        self.assertTrue(visao.call_args.args[1].startswith("ultimas_ingestoes?"))
        legado.assert_not_called()

    def test_erp_ausente_das_200_linhas_de_crm_e_busca_individual(self):
        fonte = portal.FONTES["receber"]
        crm = portal.FONTES["crm_clientes"]
        ultimo_ok = "2026-11-25T09:00:00+00:00"
        recentes = [dict(fonte=crm, iniciada_em="2026-11-26T10:00:00+00:00", status="ok")] * 200

        def ler(schema, consulta):
            self.assertEqual(schema, "ops")
            tabela, _, query = consulta.partition("?")
            self.assertEqual(tabela, "ingestao")
            filtros = parse_qs(query)
            self.assertEqual(filtros["select"], ["fonte,iniciada_em,status"])
            self.assertEqual(filtros["order"], ["id.desc"])
            if "fonte" not in filtros:
                self.assertEqual(filtros["limit"], ["200"])
                return recentes.copy(), None
            self.assertEqual(filtros["limit"], ["20"])
            if filtros["fonte"] == ["eq." + fonte]:
                return [dict(fonte=fonte, iniciada_em=ultimo_ok, status="ok")], None
            raise portal.Falha(502, "fonte temporariamente indisponível")

        for habilitada in (False, True):
            with self.subTest(visao_habilitada=habilitada):
                with patch.object(portal, "BANCO_0009", habilitada, create=True), patch.object(
                        portal, "rest_todas", side_effect=portal.Falha(404, "visão fora do cache")) as visao, patch.object(
                        portal, "rest_ler", side_effect=ler):
                    leituras = portal.ultimas_leituras()
                self.assertEqual(visao.call_count, int(habilitada))
                self.assertEqual(portal.fonte_de(leituras, "receber"), {"quando": ultimo_ok, "status": "ok"})
                self.assertEqual(leituras[crm]["status"], "ok")

    def test_sem_leitura_disponivel_nao_inventa_marca(self):
        falha = portal.Falha(502, "indisponível")
        with patch.object(portal, "BANCO_0009", False), patch.object(
                portal, "rest_todas", side_effect=falha) as visao, patch.object(portal, "rest_ler", side_effect=falha):
            self.assertEqual(portal.ultimas_leituras(), {})
        visao.assert_not_called()


if __name__ == "__main__":
    unittest.main()
