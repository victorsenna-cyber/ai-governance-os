"""entregaveis_do_painel.conta_caminho: a conta do painel (nome da pasta) vira o caminho que o mensageiro confere (29/11/2026)."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("edp", Path(__file__).with_name("entregaveis_do_painel.py"))
edp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(edp)


class ContaCaminho(unittest.TestCase):
    def test_nome_da_pasta_vira_caminho(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            (raiz / "clientes" / "Conta Fictícia").mkdir(parents=True)
            (raiz / "30-comercial" / "assessoria-prospects" / "Pessoa - prospect").mkdir(parents=True)
            antes, edp.RAIZ = edp.RAIZ, raiz
            try:
                self.assertEqual(edp.conta_caminho("Conta Fictícia"), "clientes/Conta Fictícia")
                self.assertEqual(edp.conta_caminho("Pessoa - prospect"), "30-comercial/assessoria-prospects/Pessoa - prospect")
                self.assertEqual(edp.conta_caminho("clientes/Conta Fictícia/"), "clientes/Conta Fictícia")
                self.assertEqual(edp.conta_caminho("Sem Pasta"), "Sem Pasta")
                self.assertIsNone(edp.conta_caminho(None))
            finally:
                edp.RAIZ = antes


if __name__ == "__main__":
    unittest.main()
