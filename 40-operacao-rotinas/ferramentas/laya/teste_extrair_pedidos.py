import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SRC = Path(__file__).with_name("extrair-pedidos.py")
SPEC = importlib.util.spec_from_file_location("extrair_pedidos", SRC)
EXTRATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(EXTRATOR)


def evento(tipo, conteudo, **extra):
    return {"type": tipo, "message": {"role": tipo, "content": conteudo},
            "sessionId": "sintetica", "timestamp": "2026-12-10T02:00:00Z", **extra}


def tool(nome, **argumentos):
    return {"type": "tool_use", "name": nome, "input": argumentos}


class ExtrairPedidos(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.raiz = self.pasta / "repo"
        self.raiz.mkdir()
        self.fonte = self.pasta / "entrada"
        self.fonte.mkdir()
        self.arquivo = self.fonte / "sessao.jsonl"

    def fixture(self, *eventos):
        self.arquivo.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in eventos), encoding="utf8")
        return list(EXTRATOR.pedidos_da_sessao(self.arquivo, self.raiz))

    def test_filtra_artefatos_e_liga_ferramentas_ao_turno(self):
        linhas = self.fixture(
            evento("user", "Examine quatro arquivos desta pasta. <pasted_content>velho literal</pasted_content>"),
            evento("user", [{"type": "tool_result", "content": "eu sou uma mensagem humana"}]),
            evento("assistant", [
                *[tool("Read", file_path=f"arquivo{i}.md") for i in range(6)],
                tool("Read", file_path="00-core/roteador/ARVORE-CASA.md"),
                tool("Agent", model="claude-sonnet-4"),
            ]),
            evento("assistant", [tool("Read", file_path="espurio.md")], isSidechain=True),
            evento("user", "Certo, pode ir"),
            evento("assistant", [tool("Read", file_path="ligado-ao-curto.md")]),
            evento("user", [{"type": "text", "text": "<system-reminder>vazamento</system-reminder> Fixe o teste local agora."}]),
            evento("assistant", [tool("Grep", path="fora")], cwd=str(self.pasta)),
        )
        self.assertEqual(len(linhas), 2)
        self.assertEqual(linhas[0]["pedido"], "Examine quatro arquivos desta pasta.")
        self.assertEqual(linhas[0]["arquivos_lidos"], [f"arquivo{i}.md" for i in range(5)])
        self.assertEqual(linhas[0]["arvore_lida"], "CASA")
        self.assertEqual(linhas[0]["modelo_subagente"], "sonnet")
        self.assertEqual(linhas[1]["turno"], 3)
        self.assertEqual(linhas[1]["pedido"], "Fixe o teste local agora.")
        self.assertEqual(linhas[1]["arquivos_lidos"], [])

    def test_primeiro_agente_sem_modelo_nao_pega_o_modelo_do_segundo(self):
        [pedido] = self.fixture(
            evento("user", "Use o primeiro agente livre."),
            evento("assistant", [tool("Agent"), tool("Agent", model="opus")]),
        )
        self.assertIsNone(pedido["modelo_subagente"])

    def test_cli_isolada_escreve_jsonl_e_amostra_reprodutivel(self):
        self.fixture(*(evento("user", f"Confira os arquivos do item {i}.") for i in range(12)))
        saida = self.pasta / "dados/pedidos-reais.jsonl"
        args = [sys.executable, "-I", "-B", "-X", "utf8", str(SRC.resolve()),
                "--fonte", str(self.fonte), "--raiz", str(self.raiz), "--saida", str(saida)]
        retorno = subprocess.run(args, capture_output=True, check=True, text=True, encoding="utf-8")
        self.assertIn("12 pedido(s)", retorno.stdout)
        self.assertEqual(len(saida.read_text("utf8").splitlines()), 12)
        arq = saida.with_name("pedidos-reais-RESUMO.md")
        antes = arq.read_bytes()
        self.assertEqual(arq.read_text("utf8").count("#### "), 10)
        subprocess.run(args, capture_output=True, check=True)
        self.assertEqual(arq.read_bytes(), antes)


if __name__ == "__main__":
    unittest.main()
