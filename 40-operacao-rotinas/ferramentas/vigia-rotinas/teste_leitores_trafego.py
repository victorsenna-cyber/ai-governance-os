from datetime import datetime, timedelta, timezone
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from leitores_trafego import confirmar, destino, origem, periodo, recibos_do_log

JANELA = datetime(2026, 11, 26, 11, tzinfo=timezone.utc)
AGORA = JANELA + timedelta(minutes=5)
CHAVE = b"t" * 32


class Trafego(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)
        self.log = self.raiz / "trafego.log"
        self.r = dict(conta_id="123", inicio=JANELA.isoformat(), fim=(JANELA+timedelta(minutes=1)).isoformat(),
                      periodo_desde="2026-11-24", periodo_ate="2026-11-26", linhas_diario=2,
                      linhas_entidades=1, ok=True)
        self.remoto = dict(id=1, inicio=self.r["inicio"], fim=self.r["fim"], linhas=3, ok=True)

    def publicar_recibo(self, r):
        self.log.write_text("log do agendador\n" + json.dumps([r], indent=2) + "\n", encoding="utf-8")

    def test_periodo_e_versao_exigem_contagem_na_visao(self):
        self.publicar_recibo(self.r)
        c = self.raiz / "contas.json"
        c.write_text(json.dumps([dict(id="123", ativa=True), dict(id="456", ativa=False)]))
        esperado, = origem(c, JANELA, CHAVE)
        with patch("leitores_trafego.linhas_db", return_value=[self.remoto]), patch(
                "leitores_trafego.visiveis", side_effect=[2, 1, 1]):
            publicado, = destino(self.log, object(), JANELA, AGORA, CHAVE)
            self.assertEqual((esperado["id"], esperado["versao"]), (publicado["id"], publicado["versao"]))
            self.assertEqual(list(destino(self.log, object(), JANELA, AGORA, CHAVE)), [])

    def test_recibo_sem_toda_a_janela_nao_basta(self):
        com_erro = dict(self.r, periodo_desde="2026-11-25")
        self.assertIsNone(confirmar(com_erro, object(), periodo(JANELA), CHAVE))
        self.publicar_recibo(self.r)
        self.log.write_text(self.log.read_text()[:-2], encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "aberto"):
            list(recibos_do_log(self.log))

    def test_coleta_completa_sem_linhas_prova_o_periodo(self):
        r = dict(self.r, linhas_diario=0, linhas_entidades=0)
        with patch("leitores_trafego.linhas_db", return_value=[dict(self.remoto, linhas=0)]), patch(
                "leitores_trafego.visiveis", return_value=0):
            prova = confirmar(r, object(), periodo(JANELA), CHAVE)
        self.assertEqual(set(prova[2]), {"periodo_servido", "versao_servida"})

    def test_produtor_publica_campos_de_periodo_sem_dependencia_externa(self):
        path = Path(__file__).resolve().parents[1] / "trafego-painel" / "coletar_trafego.py"
        spec = importlib.util.spec_from_file_location("coletar_trafego_vigia_teste", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        fixture = self.raiz / "fixture.json"
        fixture.write_text('{"123": {}}', encoding="utf-8")
        with patch.object(mod, "coletar", return_value=([{}], [{}])), patch.object(mod, "agora", return_value=self.r["inicio"]):
            corpo = mod.rodada({"id": "123"}, *periodo(JANELA), fixture, False)
        recibo = corpo["p_conta"]
        self.assertEqual((recibo["periodo_desde"], recibo["periodo_ate"]), periodo(JANELA))
        self.assertEqual((recibo["linhas_diario"], recibo["linhas_entidades"]), (1, 1))


if __name__ == "__main__":
    unittest.main()
