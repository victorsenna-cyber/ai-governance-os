"""Duas pontas Git locais e o mesmo flock do ExecStart. Nenhum endereço de rede."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

if sys.platform == "linux":
    import fcntl

import observar_sync_vps as obs
from observar import publicar
from vigia_rotinas import catalogo, comparar, conferir


AQUI = Path(__file__).resolve().parent
UNIDADES = AQUI / "systemd/sync-vps"
NOME = obs.ROTINA
ROTINA = next(r for r in catalogo(AQUI / "rotinas.tsv") if r["id"] == NOME)


@unittest.skipUnless(sys.platform == "linux", "requer o flock do ExecStart da VPS Linux")
class Prova(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.pc, self.vps, self.origin = [self.base / s for s in ("pc", "vps", "origin.git")]
        self.recibos = self.base / "recibos"
        self.recibos.mkdir()
        self.recibo = self.recibos / "ultima.json"
        self.lock = self.base / ".repo.lock"
        self.env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                        GIT_ALLOW_PROTOCOL="file", GIT_TERMINAL_PROMPT="0", STATE_DIRECTORY=str(self.recibos),
                        GIT_AUTHOR_NAME="Teste", GIT_COMMITTER_NAME="Teste",
                        GIT_AUTHOR_EMAIL="teste@example.com", GIT_COMMITTER_EMAIL="teste@example.com")
        self.git(self.base, "init", "--bare", "-b", "main", str(self.origin))
        self.git(self.base, "clone", str(self.origin), str(self.pc))
        self.atualizar_pc("primeira")
        self.git(self.base, "clone", str(self.origin), str(self.vps))
        self.script = self.vps / "40-operacao-rotinas/ferramentas/sincronizar.py"
        self.script.parent.mkdir(parents=True)
        for nome in ("sincronizar.py", "reserva_obra.py"):
            shutil.copyfile(AQUI.parent / nome, self.script.with_name(nome))
        self.agora = datetime.now(timezone.utc)

    def git(self, repo, *args):
        return subprocess.run(["git", "-C", str(repo), *args], env=self.env, capture_output=True,
                              check=True, text=True).stdout.strip()

    def atualizar_pc(self, texto):
        (self.pc / "prova-pc").write_text(texto)
        self.git(self.pc, "add", "prova-pc")
        self.git(self.pc, "commit", "-m", texto)
        self.git(self.pc, "push", "origin", "main")
        return self.git(self.pc, "rev-parse", "HEAD")

    def rodar(self, codigo=0):
        linhas = (UNIDADES / (NOME + ".service")).read_text().splitlines()
        argumentos = shlex.split(next(l.removeprefix("ExecStart=") for l in linhas if l.startswith("ExecStart=")))
        argumentos[argumentos.index("/srv/ordens/.repo.lock")] = str(self.lock)
        argumentos[-2] = str(self.script)
        r = subprocess.run(argumentos, cwd=self.vps, env=self.env, capture_output=True, text=True, timeout=25)
        self.assertEqual(r.returncode, codigo, r.stderr)
        return r

    def test_pc_chega_ao_clone_somente_por_avanco_direto(self):
        self.git(self.vps, "config", "pull.rebase", "true")
        (self.vps / "pendente").write_text("só na VPS")
        oid = self.atualizar_pc("nova")
        self.rodar()
        self.assertEqual((self.vps / "prova-pc").read_text(), "nova")
        self.assertEqual(json.loads(self.recibo.read_bytes())["main"], oid)
        self.assertEqual(self.git(self.vps, "rev-parse", "HEAD"), oid)
        self.assertEqual(self.git(self.origin, "rev-parse", "main"), oid)
        self.assertIn("?? pendente", self.git(self.vps, "status", "--porcelain"))
        self.rodar()
        self.assertEqual(self.git(self.vps, "rev-list", "--count", "HEAD"), "2")

    def test_sessao_ocupada_cede_sem_tocar_clone_nem_renovar_recibo(self):
        self.rodar()
        anterior = self.recibo.read_bytes()
        self.atualizar_pc("aguarda")
        with self.lock.open("a+") as sessao:
            fcntl.flock(sessao, fcntl.LOCK_EX)
            self.rodar(75)
            self.assertEqual((self.vps / "prova-pc").read_text(), "primeira")
            self.assertEqual(self.recibo.read_bytes(), anterior)
        self.rodar()
        self.assertEqual((self.vps / "prova-pc").read_text(), "aguarda")

    def test_timer_mantem_trava_ate_o_fim_e_libera_quando_termina(self):
        # O hook de upload-pack bloqueia o fetch de um remoto exclusivamente local.
        from threading import Event, Thread
        pronto, liberar = self.base / "pronto", self.base / "liberar"
        shim = self.base / "upload"
        shim.write_text('#!/bin/sh\ntouch "$PROVA_PRONTO"\nwhile [ ! -f "$PROVA_LIBERAR" ]; do sleep .05; done\nexec git-upload-pack "$@"\n')
        shim.chmod(0o755)
        self.env.update(PROVA_PRONTO=str(pronto), PROVA_LIBERAR=str(liberar))
        self.git(self.vps, "config", "remote.origin.uploadpack", shlex.quote(str(shim)))
        erros = []
        def executar():
            try:
                self.rodar()
            except Exception as exc:
                erros.append(exc)
        t = Thread(target=executar)
        t.start()
        try:
            for _ in range(200):
                if pronto.exists():
                    break
                Event().wait(.025)
            self.assertTrue(pronto.exists())
            with self.lock.open("a+") as sessao, self.assertRaises(BlockingIOError):
                fcntl.flock(sessao, fcntl.LOCK_EX | fcntl.LOCK_NB)
        finally:
            liberar.touch()
            t.join(30)
        self.assertFalse(t.is_alive())
        self.assertEqual(erros, [])
        with self.lock.open("a+") as sessao:
            fcntl.flock(sessao, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def test_commit_proprio_e_divergencia_preservados(self):
        (self.vps / "prova-pc").write_text("local")
        self.git(self.vps, "commit", "-am", "local")
        local = self.git(self.vps, "rev-parse", "HEAD")
        self.rodar(1)
        remoto = self.atualizar_pc("remota")
        self.rodar(1)
        self.assertEqual(self.git(self.origin, "rev-parse", "main"), remoto)
        self.assertEqual(self.git(self.vps, "rev-parse", "HEAD"), local)
        self.assertFalse(self.recibo.exists())

    def test_rede_ausente_nao_aceita_fetch_head_antigo(self):
        self.rodar()
        antigo = self.recibo.read_bytes()
        self.git(self.vps, "remote", "set-url", "origin", str(self.base / "inexistente"))
        self.rodar(1)
        self.assertEqual(self.recibo.read_bytes(), antigo)

    def test_conflito_com_edicao_local_preserva_bytes_e_indice(self):
        (self.vps / "prova-pc").write_text("em edição")
        self.git(self.vps, "add", "prova-pc")
        self.atualizar_pc("remota")
        self.rodar(1)
        self.assertEqual(self.git(self.vps, "show", ":prova-pc"), "em edição")
        self.assertEqual((self.vps / "prova-pc").read_text(), "em edição")
        self.assertFalse(self.recibo.exists())

    def test_ramo_errado_e_mescla_aberta_sao_preservados(self):
        self.git(self.vps, "switch", "-c", "outra")
        self.rodar(1)
        self.git(self.vps, "switch", "main")
        merge = self.vps / ".git/MERGE_HEAD"
        merge.write_text(self.git(self.vps, "rev-parse", "HEAD") + "\n")
        self.rodar(1)
        self.assertTrue(merge.exists())
        self.assertFalse(self.recibo.exists())

    def test_modo_receber_recusa_opcoes_de_publicacao_e_hook(self):
        for extra in ("--hook", "--sem-push", "--publicar-servicos"):
            r = subprocess.run([sys.executable, str(self.script), "--receber-main", extra],
                               env=self.env, capture_output=True, cwd=self.vps)
            self.assertEqual(r.returncode, 2)
        self.assertFalse(self.recibo.exists())

    def test_vigia_adia_escrita_do_painel_com_trava_da_sessao(self):
        import avisar
        sys.path.insert(0, str(AQUI.parent / "evolution"))
        import _comum
        self.assertEqual(_comum.TRAVA_REPO, Path("/srv/ordens/.repo.lock"))
        opcoes = ["avisar.py", "--saida", str(self.base), "--alertas", str(self.base)]
        with patch.object(_comum, "NA_VPS", True), patch.object(_comum, "TRAVA_REPO", self.lock), \
             patch.object(sys, "argv", opcoes), patch.object(avisar, "publicar_painel", return_value=[]) as painel, \
             patch.object(avisar, "enviar_pelo_mensageiro"), patch.object(avisar, "avisar", return_value=0) as avisos:
            with self.lock.open("a+") as sessao:
                fcntl.flock(sessao, fcntl.LOCK_EX)
                self.assertEqual(avisar.main(), 0)
                painel.assert_not_called()
                avisos.assert_called_once()
            self.assertEqual(avisar.main(), 0)
            painel.assert_called_once()

    @contextmanager
    def unidades(self, *, ativo="active", habilitado="enabled", resultado="success"):
        def mostrar(nome, campos):
            self.assertIn(nome, (NOME + ".timer", NOME + ".service"))
            estados = dict(LoadState="loaded", ActiveState=ativo, UnitFileState=habilitado, Result=resultado)
            return {k: estados[k] for k in campos}
        with patch.object(obs, "propriedades", mostrar):
            yield

    def avaliar(self, agora=None):
        return obs.conferir(agora or datetime.now(timezone.utc), self.vps, self.recibo)

    def test_vigia_confere_revisao_e_tolerancia_mesmo_com_timer_ativo(self):
        self.rodar()
        em = datetime.fromtimestamp(json.loads(self.recibo.read_bytes())["em"], timezone.utc)
        with self.unidades():
            self.assertFalse(self.avaliar(em + timedelta(seconds=180)))
            self.assertTrue(self.avaliar(em + timedelta(seconds=181)))
            with self.assertRaises(ValueError):
                self.avaliar(em - timedelta(seconds=1))
            anterior = self.git(self.vps, "rev-parse", "HEAD")
            self.atualizar_pc("nova")
            self.rodar()
            self.git(self.vps, "switch", "-C", "main", anterior)
            self.assertIn("main recebida ausente no clone", self.avaliar())

    def test_vigia_detecta_timer_desabilitado_inativo_e_servico_falho(self):
        self.rodar()
        for falha in (dict(ativo="inactive"), dict(habilitado="disabled"), dict(resultado="timeout")):
            with self.subTest(falha=falha), self.unidades(**falha):
                self.assertTrue(self.avaliar())

    def test_vigia_painel_e_incidente_a_partir_da_observacao_real(self):
        self.rodar()
        agora = datetime.now(timezone.utc)
        janela = agora.replace(minute=agora.minute // 5 * 5, second=0, microsecond=0)
        ev, saida, caixas = (self.base / n for n in ("ev", "estado", "caixas"))
        with self.unidades():
            publicar(NOME, ev, agora, lambda: self.avaliar(agora))
            self.assertEqual(comparar(ROTINA, janela, agora, ev)[0], "ENTREGUE")
            self.recibo.unlink()
            with self.assertRaises(FileNotFoundError):
                publicar(NOME, ev, agora, lambda: self.avaliar(agora))
            self.assertEqual(comparar(ROTINA, janela, agora, ev)[0], "SEM PROVA")
        with self.unidades(ativo="inactive"):
            publicar(NOME, ev, agora, self.avaliar)
        from vigia_rotinas import BRT
        self.assertEqual(conferir([ROTINA], janela.astimezone(BRT).date(), agora,
                                  self.vps, ev, saida, caixas), 1)
        self.assertIn("FALTOU", next(saida.glob("PAINEL-*.md")).read_text())
        self.assertEqual(len(list(caixas.rglob("*.md"))), 1)


if __name__ == "__main__":
    unittest.main()
