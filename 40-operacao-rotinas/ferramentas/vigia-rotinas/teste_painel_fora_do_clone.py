"""Aceite offline com o clone consumidor, o bare publicador e o remoto em diretórios separados."""
from datetime import datetime
import os
import random
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import publicar_paineis as pub
import vigia_rotinas as v

FERR = Path("40-operacao-rotinas/ferramentas/vigia-rotinas")


class PainelForaDoClone(unittest.TestCase):
    def setUp(self):
        raiz = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.clone, self.remoto, self.bare, self.estado = [raiz / n for n in ("srv-governanca", "origin.git", "pub.git", "estado")]
        self.caixa = self.estado / "paineis-publicar"
        self.enterContext(patch.dict(os.environ, GIT_AUTHOR_NAME="Vigia teste", GIT_COMMITTER_NAME="Vigia teste",
                                     GIT_AUTHOR_EMAIL="vigia@example.com", GIT_COMMITTER_EMAIL="vigia@example.com",
                                     GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull))
        self.git("init", "--bare", "-b", "main", self.remoto)
        self.git("--git-dir", self.remoto, "config", "uploadpack.allowFilter", "false")
        self.git("clone", self.remoto, self.clone)
        alvo = self.clone / FERR
        alvo.mkdir(parents=True)
        for nome in ("vigia_rotinas.py", "avisar.py", "rotinas.tsv"):
            shutil.copyfile(Path(__file__).with_name(nome), alvo / nome)
        self.git("-C", self.clone, "add", ".")
        self.git("-C", self.clone, "commit", "-m", "base sintética")
        self.git("-C", self.clone, "push", "origin", "main")
        self.git("init", "--bare", self.bare)
        self.git("--git-dir", self.bare, "remote", "add", "origin", self.remoto.as_uri())
        self.objetos = self.bare / "objects"
        (self.objetos / "info/alternates").write_bytes((self.clone / ".git/objects").as_posix().encode("utf-8") + b"\n")
        self.dia = datetime.now(v.BRT).date().isoformat()
        self.nome = "PAINEL-" + self.dia + ".md"

    def git(self, *args):
        return subprocess.check_output(["git", *map(str, args)], stderr=subprocess.PIPE).strip()

    def test_clone_limpo_depois_de_tres_passadas_e_publicacao_por_ff(self):
        scripts = self.clone / FERR
        for i in range(3):
            for script, args, aceitos in (
                ("vigia_rotinas.py", ["--raiz", self.clone, "--evidencias", self.estado / "ev", "--dia", self.dia], (0, 1)),
                ("avisar.py", ["--sem-envio"], (0,)),
            ):
                cmd = [sys.executable, "-B", str(scripts / script), "--saida", self.estado / "estado",
                       "--alertas", self.estado / "caixas", *map(str, args)]
                r = subprocess.run(cmd, cwd=self.clone, capture_output=True)
                self.assertIn(r.returncode, aceitos, r.stderr)
            self.assertEqual(self.git("-C", self.clone, "status", "--porcelain", "--untracked-files=all"), b"", i)
        self.assertTrue((self.estado / "estado" / "vigia.sqlite3").is_file())
        painel = (self.caixa / self.nome).read_bytes()
        (self.caixa / "nao-publicar.txt").write_bytes(b"privado")
        self.assertEqual(pub.publicar(self.caixa, self.bare), 1)
        self.assertEqual(pub.publicar(self.caixa, self.bare), 0)
        self.assertFalse((self.clone / pub.PASTA_REPO / self.nome).exists())
        self.git("-C", self.clone, "pull", "--ff-only", "origin", "main")
        self.assertEqual((self.clone / pub.PASTA_REPO / self.nome).read_bytes().replace(b"\r\n", b"\n"), painel)
        self.assertEqual(self.git("-C", self.clone, "diff", "--name-only", "HEAD^", "HEAD"),
                         f"{pub.PASTA_REPO}/{self.nome}".encode())
        self.assertEqual(self.git("-C", self.clone, "status", "--porcelain"), b"")

    def test_push_concorrente_preserva_outro_commit_e_tenta_de_novo(self):
        self.caixa.mkdir(parents=True)
        (self.caixa / self.nome).write_text("painel\n", encoding="utf8")
        run = subprocess.run
        def corrida(cmd, **kw):
            if cmd[3] == "push":
                (self.clone / "outra.txt").write_text("paralelo", encoding="utf8")
                for args in (["add", "outra.txt"], ["commit", "-m", "mudança concorrente"], ["push", "origin", "main"]):
                    run(["git", "-C", str(self.clone), *args], check=True, capture_output=True)
            return run(cmd, **kw)
        with patch.object(subprocess, "run", side_effect=corrida), self.assertRaises(subprocess.CalledProcessError):
            pub.publicar(self.caixa, self.bare)
        self.assertEqual(pub.publicar(self.caixa, self.bare), 1)
        self.assertEqual(self.git("--git-dir", self.remoto, "show", "main:outra.txt"), b"paralelo")
        self.assertEqual(self.git("--git-dir", self.remoto, "show", f"main:{pub.PASTA_REPO}/{self.nome}"), b"painel")

    def test_ponta_ausente_aguarda_sincronia_sem_fetch(self):
        self.caixa.mkdir(parents=True)
        (self.caixa / self.nome).write_bytes(b"pendente\n")
        ponta = self.git("--git-dir", self.remoto, "commit-tree", "main^{tree}", "-p", "main", "-m", "remoto")
        self.git("--git-dir", self.remoto, "update-ref", "refs/heads/main", ponta.decode())
        trace = self.estado / "git.packet"
        with patch.dict(os.environ, GIT_TRACE_PACKET=str(trace)), self.assertRaises(pub.PontaPendente):
            pub.publicar(self.caixa, self.bare)
        self.assertNotIn(b"command=fetch", trace.read_bytes())
        self.assertFalse((self.bare / "FETCH_HEAD").exists())
        self.assertEqual(self.git("--git-dir", self.remoto, "rev-parse", "main"), ponta)
        self.assertEqual((self.caixa / self.nome).read_bytes(), b"pendente\n")
        self.git("-C", self.clone, "pull", "--ff-only", "origin", "main")
        self.assertEqual(pub.publicar(self.caixa, self.bare), 1)
        self.assertEqual(self.git("--git-dir", self.remoto, "rev-parse", "main^"), ponta)

    def test_publicacao_fria_mede_tempo_bytes_e_preserva_arvores(self):
        # Um binário incompressível é substituído, deixando carga também no histórico.
        mib = 1024 * 1024
        rng = random.Random(42)
        carga = self.clone / "arquivo.bin"
        pasta = self.clone / pub.PASTA_REPO
        pasta.mkdir(parents=True, exist_ok=True)
        vizinho = pasta / "com espaço e acento.txt"
        vizinho.write_bytes(b"preservar\n")
        for megabytes in (16, 24):
            carga.write_bytes(rng.randbytes(megabytes * mib))
            self.git("-C", self.clone, "add", ".")
            self.git("-C", self.clone, "commit", "-m", f"carga sintética {megabytes}")
        self.git("-C", self.clone, "push", "origin", "main")
        self.git("--git-dir", self.remoto, "config", "receive.unpackLimit", "1")
        self.git("--git-dir", self.remoto, "config", "gc.auto", "0")
        base = self.git("-C", self.clone, "rev-parse", "HEAD")
        self.caixa.mkdir(parents=True)
        nomes = ["PAINEL-2026-01-01.md", "PAINEL-2026-01-02.md"]
        for nome in nomes:
            (self.caixa / nome).write_bytes((nome + "\n").encode() + rng.randbytes(8192).hex().encode())

        def tamanho(pasta):
            return sum(p.stat().st_size for p in pasta.rglob("*") if p.is_file())

        def packs():
            return set((self.remoto / "objects/pack").glob("*.pack"))

        origem_bytes = tamanho(self.remoto / "objects")
        self.assertGreater(origem_bytes, 39 * mib)
        antes, anteriores = tamanho(self.bare), packs()
        trace = self.estado / "git.packet"
        inicio = time.perf_counter()
        with patch.dict(os.environ, GIT_TRACE_PACKET=str(trace)):
            self.assertEqual(pub.publicar(self.caixa, self.bare), 2)
        duracao = time.perf_counter() - inicio
        recebidos = packs() - anteriores
        self.assertEqual(len(recebidos), 1, recebidos)
        bytes_push = recebidos.pop().stat().st_size
        bytes_bare = tamanho(self.bare) - antes
        pacotes = trace.read_bytes()
        self.assertIn(b"refs/heads/main", pacotes)
        self.assertNotIn(b"command=fetch", pacotes)
        self.assertNotIn(b"want ", pacotes)
        self.assertFalse((self.bare / "FETCH_HEAD").exists())
        self.assertLess(bytes_bare, 256 * 1024)
        self.assertLess(bytes_push, 128 * 1024)
        self.assertLess(duracao, 30)
        print(f"Publicação fria: remoto={origem_bytes} B; bare adicional={bytes_bare} B; "
              f"pack enviado={bytes_push} B; tempo={duracao:.3f} s", flush=True)
        self.assertEqual(self.git("--git-dir", self.remoto, "rev-parse", "main~2"), base)
        for ref, nome in zip(("main^", "main"), nomes):
            self.assertEqual(self.git("--git-dir", self.remoto, "diff-tree", "--no-commit-id", "--name-only", "-r", ref),
                             f"{pub.PASTA_REPO}/{nome}".encode())
            self.assertEqual(self.git("--git-dir", self.remoto, "show", f"{ref}:{pub.PASTA_REPO}/{nome}"),
                             (self.caixa / nome).read_bytes())
        self.assertEqual(self.git("--git-dir", self.remoto, "rev-parse", f"main:{pub.PASTA_REPO}/{vizinho.name}"),
                         self.git("-C", self.clone, "rev-parse", f"HEAD:{pub.PASTA_REPO}/{vizinho.name}"))
        self.assertEqual(pub.publicar(self.caixa, self.bare), 0)
        novo_texto = b"painel do dia atualizado"
        (self.caixa / nomes[-1]).write_bytes(novo_texto)
        self.assertEqual(pub.publicar(self.caixa, self.bare), 1)
        self.assertEqual(self.git("--git-dir", self.remoto, "diff-tree", "--no-commit-id", "--name-only", "-r", "main"),
                         f"{pub.PASTA_REPO}/{nomes[-1]}".encode())
        self.assertEqual(self.git("--git-dir", self.remoto, "show", f"main:{pub.PASTA_REPO}/{nomes[-1]}"), novo_texto)
        self.git("--git-dir", self.remoto, "fsck", "--full")
        self.assertEqual(self.git("-C", self.clone, "rev-parse", "HEAD"), base)
        self.assertEqual(self.git("-C", self.clone, "status", "--porcelain"), b"")

    def test_recusa_bare_antigo_com_promisor(self):
        self.caixa.mkdir(parents=True)
        (self.caixa / self.nome).write_bytes(b"painel\n")
        self.git("--git-dir", self.bare, "config", "remote.origin.promisor", "true")
        with self.assertRaisesRegex(ValueError, "clone parcial"):
            pub.publicar(self.caixa, self.bare)
        self.assertFalse((self.bare / "FETCH_HEAD").exists())
