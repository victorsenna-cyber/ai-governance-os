from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from leitores_calls import ler, selecionar
from vigia_rotinas import BRT

JANELA = datetime(2026, 11, 26, 9, tzinfo=timezone.utc)
AGORA = JANELA + timedelta(minutes=1)
CHAVE = b"k" * 32
VINCULO = "evento-sintetico"


class Calls(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)
        self.ev = dict(id=VINCULO, titulo="Call sintética", dia="2026-11-26", inicio="08:30",
                       fim="09:30", pdfs=[], dia_todo=False)

    def origem(self):
        return list(ler([self.ev], "origem", JANELA, AGORA, CHAVE))

    def destino(self):
        return list(ler([self.ev], "destino", JANELA, AGORA, CHAVE, tarefas=self.raiz, storage=object()))

    def test_agenda_exige_cobertura_e_exclui_call_fora_da_janela(self):
        de = JANELA.astimezone(BRT)
        ate = de + timedelta(hours=48)
        escopo = dict(de="2026-11-26", ate="2026-11-28")
        doc = dict(escopo, truncado=False, eventos=[self.ev, dict(self.ev, id="outra", dia="2026-11-29")])
        self.assertEqual(selecionar(doc, escopo, de, ate), [self.ev])
        doc["truncado"] = True
        with self.assertRaisesRegex(ValueError, "truncada"):
            selecionar(doc, escopo, de, ate)

    def test_task_de_outra_call_nao_confirma(self):
        fila = self.raiz / "fila"
        fila.mkdir()
        task = fila / "T-sintetica.md"
        texto = (
            "---\ntitulo: Folha da call em PDF (modelo 11): Call sintética\n---\n\n"
            "Evento `{id}` · 2026-11-26 08:30–09:30 · Call sintética\n"
        )
        task.write_text(texto.format(id="outra"), encoding="utf-8")
        self.assertEqual(self.destino(), [])
        task.write_text(texto.format(id=VINCULO), encoding="utf-8")
        esperado, = self.origem()
        recebido, = self.destino()
        self.assertEqual((esperado["id"], esperado["versao"]), (recebido["id"], recebido["versao"]))
        self.assertEqual(set(recebido["provas"]), {"task_de_preparo"})
        self.assertNotIn(VINCULO, str(recebido))

    def test_confirmacao_por_pdf_precisa_do_objeto_privado(self):
        self.ev["pdfs"] = [{"caminho": "clientes/sintetico/00 - roteiros calls/folha.pdf"}]
        with patch("leitores_calls.baixar_pdf", side_effect=[None, "a" * 64]) as baixar:
            self.assertEqual(self.destino(), [])
            recebido, = self.destino()
        self.assertEqual(baixar.call_args.kwargs, {"validar_pdf": True})
        self.assertEqual(recebido["provas"], {"pdf_validado": "a" * 64})


if __name__ == "__main__":
    unittest.main()
