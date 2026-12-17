"""Regressões do leitor de tarefas usando apenas dados sintéticos."""

from contextlib import redirect_stderr, redirect_stdout
from datetime import date
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as Stub
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).with_name("painel-projetos.py")
TAREFA_INVALIDA = "T-2026-12-10-991"
TAREFA_VALIDA = "T-2026-12-10-992"
DIAGNOSTICO = f"fila/{TAREFA_INVALIDA}.md: prioridade inválida (esperado inteiro)"


class TestePainelProjetos(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.fila = self.raiz / "tarefas" / "fila"
        self.fila.mkdir(parents=True)
        self.conta = self.raiz / "conta-sintetica"
        self.conta.mkdir()
        self.json = self.raiz / "painel.json"

        # Isola as abas que têm fontes próprias. O leitor de tasks, a montagem e a CLI são os reais.
        self.enterContext(patch.dict(sys.modules, {
            "onboarding_regras": Stub(calcular=lambda *a: None, resumo=lambda *a: {}),
            "comercial_regras": Stub(montar=lambda *a: {"itens": []}, recontar=lambda *a: None,
                                    receita=lambda *a, **k: {}),
            "contas_da_casa": Stub(pasta_dos_fatos=lambda _, pasta: pasta),
            "texto_tela": Stub(limpar=lambda s, **k: s or "", curto=lambda s: s[:110], tem_codigo=lambda s: False),
            "sem_resposta": Stub(calcular=lambda *a: []),
            "despachante_painel": Stub(montar=lambda: {}),
            "gasto_api": Stub(ler=lambda: [], agregar=lambda _: {}),
            "seguranca": Stub(montar=lambda: {}),
        }))
        spec = importlib.util.spec_from_file_location("painel_projetos_fixture", SCRIPT)
        self.painel = importlib.util.module_from_spec(spec)
        with patch.object(sys, "path", sys.path.copy()):
            spec.loader.exec_module(self.painel)
        importacao = Stub(util=Stub(
            spec_from_file_location=lambda *_: Stub(loader=Stub(exec_module=lambda _: None)),
            module_from_spec=lambda _: Stub(painel=lambda: []),
        ))
        self.enterContext(patch.multiple(
            self.painel, RAIZ=str(self.raiz), TAREFAS=str(self.fila.parent), importlib=importacao,
            hoje=lambda: date(2026, 12, 10),
            contas=lambda: [("Conta sintética", str(self.conta), "conta-sintetica")],
            financeiro=lambda: {"a_receber": [], "entradas": []},
            decisoes=lambda: [], ultimo_toque_openwa=lambda _: None,
        ))
        self.enterContext(patch.object(self.painel, "publicar", side_effect=AssertionError("publicação proibida no teste")))
        self.ficha()

    def ficha(self, fase="prospecto", marco="Próximo marco sintético"):
        (self.conta / "PAINEL.md").write_text(
            f"---\nfase: {fase}\natualizado: 2026-12-10\nproximo_marco: {marco}\n---\n", encoding="utf-8"
        )

    def tarefa(self, ident, prioridade):
        (self.fila / f"{ident}.md").write_text(
            f"---\nid: {ident}\ntitulo: Tarefa sintética\nprioridade: {prioridade}\n---\n", encoding="utf-8"
        )

    def cli(self, *opcoes):
        argv = ["painel-projetos.py", "--json", str(self.json), *opcoes]
        buffer = io.StringIO()
        with patch.object(sys, "argv", argv), redirect_stdout(buffer):
            rc = self.painel.main()
        return rc, buffer.getvalue(), json.loads(self.json.read_text(encoding="utf-8"))

    def test_leitor_pula_so_tarefa_invalida_e_mantem_padrao(self):
        self.tarefa(TAREFA_INVALIDA, "urgente")
        self.tarefa(TAREFA_VALIDA, "2")
        self.tarefa("T-2026-12-10-993", "")
        buffer = io.StringIO()
        with redirect_stderr(buffer):
            encontradas = self.painel.tasks()
        self.assertEqual([(t["id"], t["prioridade"]) for t in encontradas],
                         [(TAREFA_VALIDA, 2), ("T-2026-12-10-993", 3)])
        self.assertIn(DIAGNOSTICO, buffer.getvalue())

    def test_verificar_reprova_prioridade_textual_e_grava_painel_util(self):
        self.tarefa(TAREFA_INVALIDA, "urgente")
        self.tarefa(TAREFA_VALIDA, "2")
        rc, texto, painel = self.cli("--verificar")
        self.assertEqual(rc, 1)
        self.assertIn(f"✗ tarefa {DIAGNOSTICO}", texto)
        self.assertIn("1 tarefa(s) a corrigir", texto)
        self.assertNotIn("painéis íntegros", texto)
        self.assertEqual(painel["erros_tasks"], [DIAGNOSTICO])
        self.assertEqual([t["id"] for t in painel["tasks_casa"]], [TAREFA_VALIDA])
        self.assertEqual([c["conta"] for c in painel["contas"]], ["Conta sintética"])

    def test_montagem_normal_grava_e_informa_o_cartao_invalido(self):
        self.tarefa(TAREFA_INVALIDA, "urgente")
        rc, texto, painel = self.cli()
        self.assertEqual(rc, 0)
        self.assertIn(DIAGNOSTICO, texto)
        self.assertEqual(painel["erros_tasks"], [DIAGNOSTICO])

    def test_verificar_preserva_erro_de_conta_e_aviso_de_marco(self):
        self.tarefa(TAREFA_VALIDA, "2")
        self.ficha(marco="Marco sintético " + "x" * 111)
        rc, texto, painel = self.cli("--verificar")
        self.assertEqual(rc, 0)
        self.assertIn("aviso, não reprova", texto)
        self.assertEqual(painel["erros_tasks"], [])
        self.ficha(fase="fase-inválida")
        rc, texto, _ = self.cli("--verificar")
        self.assertEqual(rc, 1)
        self.assertIn("✗ Conta sintética: fase inválida", texto)


if __name__ == "__main__":
    unittest.main()
