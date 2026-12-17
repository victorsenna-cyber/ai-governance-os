"""Regressões dos gates do template, com arquivos e saídas sintéticos."""

from pathlib import Path
from subprocess import CompletedProcess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import template as T


MARCA = "IDENTIDADE-SINTETICA-DO-TESTE"
VERIFICADOR = Path("40-operacao-rotinas/ferramentas/verificar-propagacao.py")


class DicionarioFixture:
    operador = []
    termos = set()

    def achar(self, texto):
        return [(MARCA, "fixture", texto)] if MARCA in texto else []


class TesteTemplate(unittest.TestCase):
    def setUp(self):
        self.destino = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.cx = SimpleNamespace(d=DicionarioFixture())

    def gravar(self, caminho, texto):
        arquivo = self.destino / caminho
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(texto, encoding="utf-8")

    def g3(self, caminhos=(), *, historico=None, codigo_git=0):
        if historico is None:
            historico = CompletedProcess([], 0, "✅ nada de conta, nenhum segredo\n", "")

        def executar(comando, **opcoes):
            if comando[0] == "git":
                self.assertEqual(opcoes["cwd"], self.destino)
                self.assertEqual(comando[1:], ["ls-files", "-z", "--cached", "--others", "--exclude-standard"])
                lista = "".join(f"{nome}\x00" for nome in caminhos)
                return CompletedProcess(comando, codigo_git, lista.encode("utf-8"), b"")
            self.assertEqual(comando[-2:], ["--repo", self.destino])
            self.assertEqual(Path(comando[-3]).name, "varrer-publico.py")
            return historico

        with patch.object(T.subprocess, "run", side_effect=executar):
            return T.g3_varrer(self.cx, self.destino)

    def g5(self, saida, retorno):
        self.gravar(VERIFICADOR, "# fixture: este arquivo não é executado\n")
        resposta = CompletedProcess([], retorno, saida, MARCA)
        with patch.object(T.subprocess, "run", return_value=resposta) as executar:
            ruim = T.g5_verificar(self.cx, self.destino)
        self.assertEqual(Path(executar.call_args.args[0][-1]), VERIFICADOR)
        self.assertEqual(executar.call_args.kwargs["cwd"], self.destino)
        self.assertNotIn(MARCA, "\n".join(ruim))
        return ruim

    def test_g3_historico_limpo_bloqueia_bytes_e_nomes_a_publicar(self):
        novo = f"novo-{MARCA}.md"
        self.gravar("rastreado.md", f"material de teste {MARCA}\n")
        self.gravar(novo, "conteúdo limpo\n")
        self.assertEqual(
            self.g3(("rastreado.md", novo, "removido.md")),
            ["arquivos a publicar: 2 achado(s), 0 não lido(s)"],
        )

    def test_g3_limpo_aceita_remocao(self):
        self.gravar("limpo.md", "material genérico\n")
        self.assertEqual(self.g3(("limpo.md", "removido.md")), [])

    def test_g3_mantem_a_reprovacao_historica_ao_inspecionar_os_bytes_atuais(self):
        self.gravar("novo.md", MARCA)
        saida = f"🔴 4 achado(s), 0 não lido(s). Não publique.\n- {MARCA}\n"
        self.assertEqual(
            self.g3(("novo.md",), historico=CompletedProcess([], 1, saida, MARCA)),
            ["histórico Git: 4 achado(s), 0 não lido(s)",
             "arquivos a publicar: 1 achado(s), 0 não lido(s)"],
        )

    def test_g3_erro_do_git_nao_vira_aprovacao(self):
        self.assertEqual(
            self.g3(codigo_git=128), ["arquivos a publicar: git ls-files saiu com 128"]
        )

    def test_g3_erro_do_varredor_nao_copia_saida_bruta(self):
        falha = CompletedProcess([], 2, MARCA, MARCA)
        self.assertEqual(self.g3(historico=falha), ["varredura do histórico Git saiu com 2"])

    def test_g3_caminho_ilegivel_nao_vira_aprovacao(self):
        (self.destino / "entrada-ficticia").mkdir()
        self.assertEqual(
            self.g3(("entrada-ficticia",)), ["arquivos a publicar: 0 achado(s), 1 não lido(s)"]
        )

    def test_g5_localiza_falhas_sem_copiar_celulas_ou_cabecalhos(self):
        saida = "\n".join([
            f"## {MARCA}",
            f"| {MARCA} | FALTA |",
            "## Outra seção",
            f"- 🔴 {MARCA}",
            f"- ⚠️ {MARCA}",
            "**Resultado:** 🔴 4 pendência(s)",
        ])
        self.assertEqual(self.g5(saida, 1), [
            "verificar-propagacao.py no template: 4 pendência(s) (saída 1)",
            "verificador, seção 1: linha(s) 2 da saída",
            "verificador, seção 2: linha(s) 4 da saída",
        ])

    def test_g5_exige_resumo_e_codigo_consistentes(self):
        verde = "**Resultado:** ✅ nada a propagar"
        self.assertEqual(self.g5(verde, 0), [])
        for saida, retorno in (
            (verde, 1), ("Resultado inconclusivo ✅", 0), ("", 0),
            (verde + "\n**Resultado:** 🔴 1 pendência(s)", 0),
        ):
            with self.subTest(saida=saida, retorno=retorno):
                self.assertTrue(self.g5(saida, retorno))


if __name__ == "__main__":
    unittest.main()
