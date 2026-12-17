"""A folha só fornece contexto pelo caminho de folha vigente."""

from contextlib import nullcontext, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import io
import json
import sys
import tempfile
import unittest

import atendimento as at


CONTA = "clientes/Conta Sintetica"
FOLHA = "atendimento/VISAO-DO-CLIENTE.md"
FICHA = "atendimento/ficha.json"
REGISTRO = "registro-sintetico.md"
TEXTO_FOLHA = "FATO SINTÉTICO DA FOLHA"
TEXTO_REGISTRO = "FATO SINTÉTICO DO REGISTRO"


class TesteFonteDeContexto(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.conta = self.raiz / CONTA
        (self.conta / "atendimento").mkdir(parents=True)
        self.cfg_path = self.raiz / "atendente-sintetico.json"
        self.cfg = {
            "carteira": {"dono": "dono sintético", "folha": FOLHA, "ficha": FICHA,
                         "regua_desde": "2026-11-14"},
            "conversas": [],
        }
        self.leituras_limpas = []

        def leitor(conta):
            assert conta == CONTA

            def ler(arquivo):
                alvo = (self.conta / arquivo).resolve()
                if not alvo.is_relative_to(self.conta.resolve()):
                    raise AssertionError("leitura fora da fixture")
                self.leituras_limpas.append(arquivo)
                return alvo.read_text(encoding="utf-8") if alvo.is_file() else ""

            return SimpleNamespace(ler=ler)

        nucleo = SimpleNamespace(LeitorConta=leitor, recortar=lambda t, _: t, TravaRepo=nullcontext)
        self.enterContext(patch.multiple(
            at, GOV=self.raiz, CFG=self.cfg_path, outros_nomes=lambda _: [],
            _atd=lambda: nucleo,
        ))
        self.enterContext(patch.dict(sys.modules, {
            "perfil_linguistico": SimpleNamespace(bloco_perfil_linguistico=lambda _: ""),
        }))
        (self.conta / REGISTRO).write_text(TEXTO_REGISTRO, encoding="utf-8")

    def folha(self, aprovada="pendente", gerada="2026-12-10", secoes=10):
        texto = (f"---\nconta: Conta Sintetica\ngerada_em: {gerada}\n"
                 f"fontes: fixture\naprovada: {aprovada}\n---\n# Folha Sintetica\n")
        texto += "".join(f"\n## {n}. Teste\n{TEXTO_FOLHA}\n" for n in range(1, secoes + 1))
        (self.conta / FOLHA).write_text(texto, encoding="utf-8")

    def contexto(self, *arquivos):
        conv = {"conta": CONTA, "perfil": "cliente",
                "arquivos_de_contexto": [{"arquivo": a} for a in arquivos]}
        return at.conteudo_da_conta(conv, c=self.cfg)

    def test_folha_pendente_nunca_aprovada_nao_e_reaberta(self):
        self.folha()
        self.assertEqual(self.contexto(FOLHA), ("", "nada"))
        self.assertEqual(self.leituras_limpas, [])

    def test_legado_antes_do_ok_e_outros_arquivos_sao_preservados(self):
        self.folha()
        texto, fonte = self.contexto("atendimento/./VISAO-DO-CLIENTE.md", REGISTRO)
        self.assertEqual(fonte, "limpo")
        self.assertIn(TEXTO_REGISTRO, texto)
        self.assertNotIn(TEXTO_FOLHA, texto)
        self.assertEqual(self.leituras_limpas, [REGISTRO])

    def test_ok_troca_para_folha_e_pendente_depois_do_ok_interrompe_leitura(self):
        self.folha()
        entrada = {
            "conta": CONTA, "perfil": "cliente",
            "entrada": {"estado": "aguardando_ok"},
            "arquivos_de_contexto": [{"arquivo": REGISTRO}],
            "arquivos_de_contexto_apos_ok": [{"arquivo": FOLHA}],
        }
        self.cfg["conversas"] = [entrada]
        self.cfg_path.write_text(json.dumps(self.cfg), encoding="utf-8")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(at.aprovar(CONTA, self.cfg, "ok sintético"), 0)
        entrada_ok = json.loads(self.cfg_path.read_text(encoding="utf-8"))["conversas"][0]
        self.assertEqual(entrada_ok["entrada"]["estado"], "ok")
        self.assertEqual(entrada_ok["arquivos_de_contexto"], [{"arquivo": FOLHA}])
        texto, fonte = at.conteudo_da_conta(entrada_ok, c=self.cfg)
        self.assertEqual(fonte, "folha")
        self.assertIn(TEXTO_FOLHA, texto)
        self.assertNotIn(TEXTO_REGISTRO, texto)
        self.folha()
        self.assertEqual(at.conteudo_da_conta(entrada_ok, c=self.cfg), ("", "nada"))
        self.assertEqual(self.leituras_limpas, [])

    def test_folha_ausente_sem_outros_arquivos_nao_abre_fallback(self):
        self.assertEqual(self.contexto(FOLHA), ("", "nada"))
        self.assertEqual(self.leituras_limpas, [])

    def test_folha_ausente_mantem_registro_autorizado(self):
        texto, fonte = self.contexto(FOLHA, REGISTRO)
        self.assertEqual(fonte, "limpo")
        self.assertIn(TEXTO_REGISTRO, texto)
        self.assertEqual(self.leituras_limpas, [REGISTRO])

    def test_folha_aprovada_antes_da_regua_mantem_excecao_do_gate(self):
        self.folha(aprovada="ok sintético", gerada="2026-11-13", secoes=1)
        self.assertTrue(at.lint_visao(CONTA, self.cfg))
        self.assertIsNone(at.folha_vigente(CONTA, self.cfg, estrita=True))
        texto, fonte = self.contexto(FOLHA, REGISTRO)
        self.assertEqual(fonte, "folha")
        self.assertIn(TEXTO_FOLHA, texto)
        self.assertEqual(self.leituras_limpas, [])


if __name__ == "__main__":
    unittest.main()
