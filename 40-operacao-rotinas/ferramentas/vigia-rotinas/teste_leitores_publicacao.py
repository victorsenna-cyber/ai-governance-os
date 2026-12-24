from datetime import datetime, timezone
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from leitores_publicacao import chave_pdf, manual, pdfs

REV = "a" * 40
ANTES = "b" * 40
BLOB = "c" * 40
AGORA = datetime(2026, 11, 26, 15, tzinfo=timezone.utc)
CHAVE = b"p" * 32


class Publicacao(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)

    def git_manual(self, repo, *args):
        if args[0] == "rev-parse":
            return REV.encode()
        if args[0] == "--literal-pathspecs":
            return f"100644 blob {BLOB}\tmanual/guia.md\0".encode()
        if args == ("cat-file", "blob", BLOB):
            return b"manual novo"
        raise AssertionError(args)

    def test_manual_compara_arvore_esperada_com_bytes_disponiveis(self):
        with patch("leitores_publicacao.git", side_effect=self.git_manual):
            esperado, = manual(self.raiz, REV, "manual", None, "origem", AGORA, AGORA, CHAVE)
            args = (self.raiz, REV, "manual", self.raiz, "destino", AGORA, AGORA, CHAVE)
            self.assertEqual(list(manual(*args)), [])
            guia = self.raiz / "guia.md"
            guia.write_bytes(b"manual antigo")
            anterior, = manual(*args)
            self.assertNotEqual(esperado["versao"], anterior["versao"])
            guia.write_bytes(b"manual novo")
            atual, = manual(*args)
            self.assertEqual(esperado["versao"], atual["versao"])
            self.assertNotIn("guia.md", str(atual))

    def test_pdfs_usam_objeto_privado_e_revisoes_fixadas(self):
        alvo = "clientes/ficha-sintetica/00 - roteiros calls/call.pdf"
        conteudo = b"%PDF-1.7\n%synthetic\n%%EOF"
        def git_pdf(repo, *args):
            if args[0] == "rev-parse":
                return args[1].removesuffix("^{commit}").encode()
            if args[0] == "diff":
                return (alvo + "\0clientes/ficha-sintetica/proposta.pdf\0").encode()
            if args[0] == "show":
                self.assertEqual(args[1], REV + ":" + alvo)
                return conteudo
            raise AssertionError(args)
        esperado_sha = hashlib.sha256(conteudo).hexdigest()
        with patch("leitores_publicacao.git", side_effect=git_pdf):
            esperado, = pdfs(self.raiz, ANTES, REV, None, "origem", AGORA, AGORA, CHAVE)
            with patch("leitores_publicacao.baixar_pdf", return_value=esperado_sha) as baixar:
                atual, = pdfs(self.raiz, ANTES, REV, object(), "destino", AGORA, AGORA, CHAVE)
        self.assertEqual(baixar.call_args.args[1], chave_pdf(alvo))
        self.assertEqual(esperado["versao"], atual["versao"])
        self.assertNotIn("ficha-sintetica", str(esperado))

    def test_revisao_invalida_rejeitada_antes_de_git(self):
        with patch("leitores_publicacao.git") as git:
            with self.assertRaisesRegex(ValueError, "hash completo"):
                list(manual(self.raiz, "--help", "manual", None, "origem", AGORA, AGORA, CHAVE))
            git.assert_not_called()


if __name__ == "__main__":
    unittest.main()
