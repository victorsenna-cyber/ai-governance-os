"""Lançamentos do painel com classificação e tabelas sintéticas."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.dont_write_bytecode = True
import acoes_do_painel as acoes


LANCAMENTOS = """# Lançamentos sintéticos

## A receber

| Data | Valor | Cliente | Referência | Gmail id | Unidade |
|---|---|---|---|---|---|
| 06/12/2026 | 200,00 | Conta fictícia | Parcela | — | sem |

## Receitas

| Data | Valor | Cliente | Referência | Gmail id | Unidade |
|---|---|---|---|---|---|
| 01/12/2026 | 100,00 | Cliente antigo | Parcela | gmail-r | sem |

## Despesas

| Data | Valor | Fornecedor | Categoria | Gmail id | Unidade |
|---|---|---|---|---|---|
| 02/12/2026 | 50,00 | Fornecedor antigo | Serviço | gmail-d | sem |
"""

CLASSIFICACAO = """# Classificação sintética

| Padrão | Contraparte | Categoria | Conta |
|---|---|---|---|
| Exemplo | Conta fictícia | Serviço | empresa |

## Unidade por contraparte

| Contraparte (empresa) | O que compra ou o que é | Unidade |
|---|---|---|
| Fulana Alfa (LojaX), inclusive via Asaas do Beltrano | Serviço | `sistemas` |
| Cicrana Beta | Serviço | `assessoria` |
| Meta, mídia (repasse) | Anúncios | a unidade da conta (hoje `assessoria`) |
| ferramentas (Hubla, Google), contabilidade | Custos | `controladora` |
"""


class TesteAcoesUnidade(unittest.TestCase):
    def setUp(self):
        if os.name == "nt":
            # Mesmo padrão de teste_holding.py para herdar a ACL do temporário.
            mkdir = os.mkdir
            with patch("os.mkdir", side_effect=lambda caminho, modo: mkdir(caminho)):
                pasta = tempfile.TemporaryDirectory()
        else:
            pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.fin_original = acoes.FIN.copy()
        acoes.FIN.update(
            empresa=Path(pasta.name) / "LANCAMENTOS-EMPRESA.md",
            classif=Path(pasta.name) / "CLASSIFICACAO.md",
        )
        acoes.FIN["empresa"].write_text(LANCAMENTOS, encoding="utf-8")
        acoes.FIN["classif"].write_text(CLASSIFICACAO, encoding="utf-8")
        self.fp = acoes._fp()

    def tearDown(self):
        acoes.FIN.update(self.fin_original)

    def lancar(self, sentido, contraparte, detalhe="", categoria=""):
        linhas, _ = acoes._ler_fin("empresa")
        acoes._lancar(self.fp, [], linhas, "empresa", sentido, "2026-12-05", None,
                      42.0, contraparte, detalhe, categoria, "gmail-novo")
        titulo = "Receitas" if sentido == "entrada" else "Despesas"
        tabela = self.fp.tabela(self.fp.secao("\n".join(linhas), titulo))
        self.assertEqual(len(tabela), 2)
        self.assertEqual(tabela[-1][4], "gmail-novo")
        return tabela[-1]

    def conferir_unidade(self, linha, unidade):
        self.assertEqual((len(linha), linha[-1]), (6, unidade))

    def test_01_receita_classificada(self):
        self.conferir_unidade(self.lancar("entrada", "Fulana Alfa (LojaX)"), "sistemas")

    def test_02_despesa_classificada(self):
        self.conferir_unidade(self.lancar("saida", "Hubla Tecnologia", categoria="ferramenta"), "controladora")

    def test_03_contraparte_desconhecida(self):
        self.conferir_unidade(self.lancar("entrada", "Empresa desconhecida"), "sem")

    def test_04_regra_condicional(self):
        self.conferir_unidade(self.lancar("saida", "Meta Platforms"), "sem")

    def test_05_duas_unidades(self):
        self.conferir_unidade(self.lancar("entrada", "Fulana Alfa", detalhe="Cicrana Beta"), "sem")

    def test_06_normalizacao(self):
        for nome in ("cicrana beta ltda", "CICRANA BÉTA  LTDA"):
            with self.subTest(nome=nome):
                self.assertEqual(self.fp.unidade_da_contraparte(CLASSIFICACAO, nome), "assessoria")

    def test_07_tabela_antiga(self):
        texto = LANCAMENTOS.replace(" | Unidade |", " |").replace("|---|---|---|---|---|---|", "|---|---|---|---|---|")
        acoes.FIN["empresa"].write_text(texto.replace(" | sem |", " |"), encoding="utf-8")
        self.assertEqual(len(self.lancar("entrada", "Fulana Alfa")), 5)

    def test_08_classificacao_ausente(self):
        acoes.FIN["classif"].unlink()
        self.conferir_unidade(self.lancar("entrada", "Fulana Alfa"), "sem")

    def test_09_so_a_primeira_tabela(self):
        texto = CLASSIFICACAO + """
| Contraparte (empresa) | O que compra ou o que é | Unidade |
|---|---|---|
| Fulana Alfa | Serviço | `assessoria` |
"""
        self.assertEqual(self.fp.unidade_da_contraparte(texto, "Fulana Alfa"), "sistemas")
        self.assertEqual(self.fp.unidade_da_contraparte(texto, "Asaas do Beltrano"), "sem")
        self.assertEqual(self.fp.unidade_da_contraparte(texto, "", "Hubla"), "sem")


if __name__ == "__main__":
    unittest.main()
