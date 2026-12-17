from datetime import date
from contextlib import redirect_stderr, redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

SPEC = spec_from_file_location("avisar_prazos", Path(__file__).with_name("avisar-prazos.py"))
AVISO = module_from_spec(SPEC)
SPEC.loader.exec_module(AVISO)


class AvisarPrazos(unittest.TestCase):
    def setUp(self):
        pasta = Path(self.enterContext(TemporaryDirectory()))
        self.saida = pasta / "notificacoes.txt"
        self.estado = pasta / "estado.json"
        self.hoje = date(2026, 12, 10)
        self.cartoes = []
        self.filas = []
        self.erros = []
        self.enterContext(patch.object(AVISO.painel, "hoje", side_effect=lambda: self.hoje))
        self.enterContext(patch.object(AVISO.painel, "montar", side_effect=lambda: {
            "contas": [], "decisoes": self.cartoes,
        }))
        self.enterContext(patch.object(AVISO.painel, "tasks", side_effect=lambda: self.filas))
        self.enterContext(patch.object(AVISO.painel, "financeiro", return_value={"a_receber": []}))
        self.enterContext(patch.object(AVISO, "ilegiveis", side_effect=lambda _: self.erros))
        self.enterContext(patch.dict(AVISO.CANAIS, clear=True))

    def executar(self):
        args = ["avisar-prazos.py", "--enviar", "--canal", "arquivo",
                "--saida", str(self.saida), "--estado", str(self.estado)]
        with patch.object(sys, "argv", args), redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            return AVISO.main()

    def cartao(self, ident, prazo="2026-12-30"):
        return {
            "id": ident, "conta": "Conta fictícia", "titulo": "Qual opção usar?",
            "prazo": prazo, "prazo_texto": "30/12/2026" if prazo else "sem prazo",
            "em_jogo": "Abrir uma atividade interna.",
            "opcoes": [{"letra": "A", "rotulo": "Confirmar"}, {"letra": "B", "rotulo": "Adiar"}],
            "recomendado": "A",
        }

    def test_cartao_fora_da_janela_com_face_e_sem_repeticao(self):
        self.cartoes += [self.cartao("D-2026-12-10-001"), self.cartao("D-2026-12-10-002")]
        self.assertEqual(self.executar(), 0)
        texto = self.saida.read_text("utf-8")
        self.assertEqual(texto.count("Recomendo A: Confirmar"), 2)
        self.assertIn("Qual opção usar?", texto)
        self.assertIn("Conta fictícia · prazo 30/12/2026", texto)
        self.assertIn("B) Adiar", texto)
        self.assertEqual(self.executar(), 0)
        self.hoje = date(2026, 12, 11)
        self.assertEqual(self.executar(), 0)
        self.assertEqual(self.saida.read_text("utf-8"), texto)
        estado = json.loads(self.estado.read_text("utf-8"))
        self.assertEqual(estado[AVISO.NASCIMENTOS_DECISAO], ["D-2026-12-10-001", "D-2026-12-10-002"])

    def test_sem_prazo_nao_avisa(self):
        self.cartoes.append(self.cartao("D-2026-12-10-001", prazo=None))
        self.assertEqual(self.executar(), 0)
        self.assertFalse(self.saida.exists())
        self.assertFalse(self.estado.exists())

    def test_prazos_vencido_vencendo_e_ilegivel(self):
        self.erros.append("D-2026-12-10-001: data incompleta")
        self.assertEqual(self.executar(), 0)
        self.assertIn("PRAZO ILEGÍVEL", self.saida.read_text("utf-8"))
        self.filas += [
            dict(id="T-1", titulo="Prazo vencido", conta="casa", prazo="2026-12-09", duro=True),
            dict(id="T-2", titulo="Prazo vencendo", conta="casa", prazo="2026-12-12", duro=False),
        ]
        self.assertEqual(self.executar(), 0)
        texto = self.saida.read_text("utf-8")
        self.assertIn("VENCIDOS", texto)
        self.assertIn("VENCENDO", texto)
        self.assertEqual(texto.count("PRAZO ILEGÍVEL"), 1)
        self.assertEqual(self.executar(), 0)
        self.assertEqual(self.saida.read_text("utf-8"), texto)

    def test_falha_no_canal_permite_tentativa(self):
        self.cartoes.append(self.cartao("D-2026-12-10-001"))
        with patch.object(AVISO, "canal_arquivo", side_effect=OSError("falha sintética")):
            self.assertEqual(self.executar(), 1)
        self.assertFalse(self.estado.exists())
        self.assertEqual(self.executar(), 0)
        self.assertTrue(self.estado.is_file())


if __name__ == "__main__":
    unittest.main()
