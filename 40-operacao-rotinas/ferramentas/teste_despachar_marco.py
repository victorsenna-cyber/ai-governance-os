"""Marco do vigia no despachante: só as rotinas com leitor de revisão, janela seguinte do catálogo, falha nunca segura a task."""
import datetime
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(AQUI, "vigia-rotinas"))
import despachar as D  # noqa: E402
import resolver_revisao as RR  # noqa: E402


class MarcoVigia(unittest.TestCase):
    agora = datetime.datetime(2026, 11, 27, 8, 0, tzinfo=datetime.timezone.utc)   # 05h BRT: a rodada da janela das 06h

    def test_task_fora_do_vigia_nao_marca(self):
        with patch.object(RR, "registrar", side_effect=AssertionError("não deveria marcar")):
            self.assertIsNone(D.marcar_vigia(SimpleNamespace(id="T-2026-11-26-099"), self.agora))

    def test_rotina_do_lote_11_marca_a_proxima_janela(self):
        chamadas = []
        def registrar(pasta, repo, linha, janela, agora, recibo_sync=None):
            chamadas.append((str(pasta), linha["id"], janela, agora))
            return "a" * 40
        with patch.object(RR, "registrar", side_effect=registrar):
            msg = D.marcar_vigia(SimpleNamespace(id="T-2026-11-09-001"), self.agora)
        [(pasta, rotina, janela, agora)] = chamadas
        self.assertEqual((pasta, rotina), (D.VIGIA_MARCOS, "t-2026-11-09-001"))
        self.assertEqual(janela, datetime.datetime(2026, 11, 27, 6, 0, tzinfo=RR.BRT))
        self.assertIn("aaaaaaaaa", msg)

    def test_alias_da_amostra_de_revisao(self):
        with patch.object(RR, "registrar", return_value="b" * 40) as r:
            D.marcar_vigia(SimpleNamespace(id="T-2026-10-27-010"), self.agora)
        self.assertEqual(r.call_args.args[2]["id"], "amostra-revisao")

    def test_falha_vira_mensagem_sem_excecao(self):
        with patch.object(RR, "registrar", side_effect=RR.SemRevisao("checkout do produtor diverge da main sincronizada")):
            msg = D.marcar_vigia(SimpleNamespace(id="T-2026-11-09-020"), self.agora)
        self.assertIn("SemRevisao", msg)


if __name__ == "__main__":
    unittest.main()
