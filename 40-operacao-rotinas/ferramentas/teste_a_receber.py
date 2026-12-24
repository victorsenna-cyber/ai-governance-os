"""Testes de integração de a_receber.py em raiz inteiramente fictícia."""

import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
import a_receber as ar

HOJE = date(2026, 12, 13)
CABECALHO = """# Livro sintético
## A receber

| Quando | Valor | Cliente | Referência | Certeza | Próximo ato |
|---|---|---|---|---|---|
"""


def moeda(valor):
    return ar.reais(Decimal(valor))


class TesteAReceber(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name)
        (self.raiz / "clientes").mkdir()
        self.livro = self.raiz / ar.LIVRO
        self.livro.parent.mkdir()
        self.quadro()

    def quadro(self, *linhas):
        texto = CABECALHO + "\n".join(linhas) + "\n## Receitas\n| 01/10 | 90 | Alfa |\n"
        self.livro.write_text(texto, encoding="utf-8")

    def conta(self, nome, campos):
        pasta = self.raiz / "clientes" / nome
        pasta.mkdir(exist_ok=True)
        painel = pasta / "PAINEL.md"
        painel.write_text(f"---\n{campos}\n---\n# Corpo\nrecebido: 9999\n", encoding="utf-8")
        return painel

    def cli(self, *args, codigo=0):
        saida, erro = io.StringIO(), io.StringIO()
        original = self.livro.read_bytes() if self.livro.exists() else None
        with redirect_stdout(saida), redirect_stderr(erro):
            retorno = ar.main(["--raiz", str(self.raiz), "--hoje", HOJE.isoformat(), *args])
        self.assertEqual(retorno, codigo, saida.getvalue() + erro.getvalue())
        self.assertEqual(self.livro.read_bytes() if self.livro.exists() else None, original)
        return saida.getvalue() + erro.getvalue()

    def test_saldo_sem_linha(self):
        self.assertTrue(moeda("1234.5").endswith(" 1.234,50"))
        self.conta("Alfa", "contrato: 1000\nrecebido: 100.50")
        self.assertIn(f"Alfa · combinado sem linha · saldo {moeda('899.50')}", self.cli("--listar"))
        self.assertIn("combinado sem linha", self.cli("--verificar", codigo=1))
        self.quadro("| 27/12 | 899,50 | Alfa | Parcela | firme | — |")
        self.assertEqual(self.cli("--listar"), "Nada hoje.\n")
        self.cli("--verificar")

    def test_quitado(self):
        self.conta("Beta", f'contrato: "{moeda(1000)}"\nrecebido: 1000.00')
        self.assertEqual(ar.listar(self.raiz, HOJE), [])
        self.assertEqual(ar.verificar(self.raiz, HOJE), (True, []))

    def test_sem_campo(self):
        self.conta("Gama", "contrato: 100")
        self.conta("Delta", "contrato: a confirmar\nrecebido: 0")
        (self.raiz / "clientes" / "Épsilon").mkdir()
        saida = self.cli("--verificar")
        for nome in ("Gama", "Delta", "Épsilon"):
            self.assertIn(f"{nome} · sem dado", saida)
        self.assertNotIn("Nada hoje", self.cli("--listar"))

    def test_riscada_e_recebida_nao_cobrem_saldo(self):
        self.quadro("| ~~12/12~~ | 400 | Alfa | Parcela | firme | — |",
                    "| 11/12 | 200 | Beta | Parcela | ✅ recebido | — |")
        self.assertEqual(self.cli("--listar"), "Nada hoje.\n")
        self.cli("--verificar")
        self.conta("Alfa", "contrato: 400\nrecebido: 0")
        self.assertIn("combinado sem linha", self.cli("--verificar", codigo=1))
        self.cli("--rascunho", "6", codigo=2)
        self.assertFalse((self.raiz / ar.ROTINAS).exists())

    def test_ilegivel_nao_interrompe_outras_contas(self):
        self.conta("Alfa", "").write_bytes(b"\xff\xfe\x80")
        self.conta("Beta", "contrato: 10,01\nrecebido: 10")
        saida = self.cli("--verificar", codigo=1)
        self.assertIn("Alfa · sem dado", saida)
        self.assertIn(f"Beta · combinado sem linha · saldo {moeda('0.01')}", saida)

    def test_vencido_com_e_sem_ato(self):
        com_ato = "| 12/12 | 250,00 | Alfa | Parcela | firme | Conferir extrato |"
        self.quadro(com_ato)
        self.assertIn("vencido em 12/12/2026", self.cli("--listar"))
        self.cli("--verificar")
        self.quadro(com_ato, "| 2026-12-11 | 25 | Beta | Parcela | firme | — |")
        saida = self.cli("--verificar", codigo=1)
        self.assertIn("Linha 7 · Beta", saida)
        self.assertIn("sem próximo ato", saida)
        self.assertNotIn("Alfa", saida)

    def test_janelas(self):
        self.quadro("| 13/12 | 1 | Hoje | A | firme | — |",
                    "| 20/12 | 1 | Sete | B | firme | — |",
                    "| 21/12 | 1 | Oito | C | firme | — |",
                    "| Sem data | 1 | Quinze | desde 28/11 | — | — |",
                    "| A definir | 1 | Dezesseis | desde 27/11 | — | — |",
                    "| Sem data desde 29/10/2026 | 1 | Alfa | D | — | — |",
                    "| A definir | 1 | Beta | Parcela 1/2 | — | Conferir em 20/12 |")
        saida = self.cli("--listar")
        self.assertIn("Hoje ·", saida)
        self.assertIn("Sete ·", saida)
        self.assertNotIn("Oito", saida)
        self.assertNotIn("Quinze", saida)
        self.assertIn("sem data há 16 dias", saida)
        self.assertIn(f"Alfa · {moeda(1)} · sem data há 45 dias", saida)
        self.assertIn("sem dado de origem", saida)
        self.cli("--verificar")

    def test_quadro_com_cinco_colunas_e_ato_na_nota(self):
        self.livro.write_text(f"""## A receber (em aberto)
| Previsão | Valor (R$) | Contraparte | Referência | Certeza |
|---|---|---|---|---|
| A combinar | **{moeda(1000)}** | Alfa | Entrada em 29/10 | Próximo ato: conferir 16/12 |
| 11/12/2026 | 125,00 | Beta | Parcela | Próximo ato: conferir 16/12 |
""", encoding="utf-8")
        saida = self.cli("--listar")
        self.assertIn(f"Alfa · {moeda(1000)} · sem data há 45 dias", saida)
        self.assertIn("próximo ato conferir 16/12", saida)
        self.cli("--verificar")

    def test_data_invalida_nao_passar_em_silencio(self):
        self.quadro("| 31/11 | 10 | Alfa | Parcela | firme | — |")
        self.assertIn("vencimento inválido", self.cli("--verificar", codigo=2))

    def test_nome_curto_so_quando_unico(self):
        self.conta("Água Azul", "contrato: 101\nrecebido: 1")
        self.quadro("| 25/12 | 100 | agua | Parcela | firme | — |")
        self.cli("--verificar")
        self.conta("Água Verde", "contrato: 100\nrecebido: 0")
        self.assertEqual(self.cli("--verificar", codigo=1).count("combinado sem linha"), 2)

    def test_sem_data_historico_na_linha_e_nome_exato(self):
        self.conta("Alfa Azul", "contrato: 500\nrecebido: 0")
        self.conta("Alfa Azul Norte", "contrato: 100\nrecebido: 100")
        for nota in ("✅ confirmado", "~~prazo anterior~~", "Em aberto"):
            with self.subTest(nota=nota):
                self.livro.write_text(f"""## A receber
| Vencimento | Valor | Cliente | Histórico | Certeza |
|---|---|---|---|---|
| sem data | 500,00 | **Alfa Azul** | {nota} 15/11, registro 29/10 | em aberto |
""", encoding="utf-8")
                saida = self.cli("--listar")
                self.assertIn(f"Alfa Azul · {moeda(500)} · sem data há 45 dias", saida)
                self.assertNotIn("combinado sem linha", saida)
                self.cli("--verificar")

    def test_prospects_so_na_contagem_final(self):
        self.conta("Alfa", "contrato: 500\nrecebido: 0")
        self.conta("Alfa - prospect", "")
        (self.raiz / "clientes" / "Beta - prospect").mkdir()
        self.conta("Gama", "contrato: 100")
        self.quadro("| sem data | 500 | Alfa | desde 29/10 | aberto | — |",
                    "| sem data | 100 | Delta | — | aberto | — |")
        for modo in ("--listar", "--verificar"):
            saida = self.cli(modo)
            self.assertIn("Gama · sem dado", saida)
            self.assertNotIn(" - prospect", saida)
            self.assertNotIn("combinado sem linha", saida)
            self.assertEqual(saida.count("prospects"), 1)
            self.assertEqual(saida.splitlines()[-1], "2 prospects sem contrato, ignorados")

    def test_quitado_passa_a_saldo_sem_linha(self):
        self.conta("Alfa", "contrato: 1000\nrecebido: 1000")
        self.cli("--verificar")
        self.conta("Alfa", "contrato: 1000\nrecebido: 999.99")
        self.assertIn(f"Alfa · combinado sem linha · saldo {moeda('0.01')}", self.cli("--verificar", codigo=1))

    def test_encerrada_sem_recebimento_fora_das_falhas(self):
        self.conta("Alfa", "fase: encerrada\ncontrato: 1000\nrecebido: 0")
        for modo in ("--listar", "--verificar"):
            saida = self.cli(modo)
            self.assertIn("Alfa · encerrada sem recebimento", saida)
            self.assertNotIn("combinado sem linha", saida)
            self.assertNotIn("1.000", saida)
        self.quadro("| 10/09 | 1000 | Alfa | anterior | — | — |")
        self.cli("--verificar")
        self.cli("--rascunho", "6", codigo=2)
        self.assertFalse((self.raiz / ar.ROTINAS).exists())
        self.conta("Beta", "fase: operar\ncontrato: 100\nrecebido: 0")
        itens, falhas, avisos = ar.apurar(self.raiz, HOJE)
        self.assertEqual(itens, [f"Beta · combinado sem linha · saldo {moeda(100)}"])
        self.assertEqual(falhas, itens)
        self.assertEqual(avisos, ["Alfa · encerrada sem recebimento"])

    def test_fechamento_do_valor_prevalece_sobre_outra_data(self):
        for trecho in ("valor fechado em 29/10", "fechamento do valor em 29/10/2026",
                       "fechado 29/10", "fechamento: 2026-10-29",
                       "destino fechado em 10/10, valor fechado em 29/10"):
            with self.subTest(trecho=trecho):
                self.quadro(f"| sem data | 500 | Alfa | destino em 10/10 | {trecho} | — |")
                saida = self.cli("--listar")
                self.assertIn("sem data há 45 dias", saida)
                self.assertNotIn("64 dias", saida)

    def test_sem_fechamento_usa_data_da_linha_ou_avisa(self):
        self.livro.write_text("""## A receber
| Vencimento | Valor | Cliente | Data da linha | Histórico |
|---|---|---|---|---|
| sem data | 500 | Alfa | 29/10 | destino em 10/10 |
| sem data | 100 | Beta | — | sem registro |
""", encoding="utf-8")
        saida = self.cli("--listar")
        self.assertIn(f"Alfa · {moeda(500)} · sem data há 45 dias", saida)
        self.assertIn(f"Beta · {moeda(100)} · sem data · sem dado de origem", saida)

    def test_rascunho_so_em_rotinas(self):
        self.quadro("| 10/12 | 130,50 | Alfa | Parcela | firme | — |")
        self.cli("--listar")
        self.cli("--verificar", codigo=1)
        self.assertFalse((self.raiz / ar.ROTINAS).exists())
        caminho = Path(self.cli("--rascunho", "6").strip())
        self.assertEqual(caminho.parent, self.raiz / ar.ROTINAS)
        self.assertIn(f"Alfa · {moeda('130.50')}", caminho.read_text(encoding="utf-8"))
        caminho.write_text("Revisado", encoding="utf-8")
        self.cli("--rascunho", "6", codigo=2)
        self.assertEqual(caminho.read_text(encoding="utf-8"), "Revisado")
        self.assertEqual(set(p for p in self.raiz.rglob("*") if p.is_file()), {caminho, self.livro})

    def test_fonte_ausente_ou_invalida(self):
        self.livro.write_text("# Outro quadro\n", encoding="utf-8")
        self.assertIn("sem quadro", self.cli("--verificar", codigo=2))
        self.livro.unlink()
        self.assertIn(self.livro.name, self.cli("--listar", codigo=2))


if __name__ == "__main__":
    unittest.main()
