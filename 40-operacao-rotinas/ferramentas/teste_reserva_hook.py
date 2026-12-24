#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Teste do reserva_hook.py (26/11/2026): duas sessões num checkout git descartável, pelo stdin real do hook.
    python -B -X utf8 teste_reserva_hook.py"""
import json, os, shutil, sqlite3, subprocess, sys, tempfile, unittest
from pathlib import Path

AQUI = Path(__file__).resolve().parent
LIMPAR = ("MAESTRI_TERMINAL_ID", "CODEX_THREAD_ID", "CLAUDE_CODE_SESSION_ID", "OBRA_SESSAO", "OBRA_AGENTE",
          "GIT_INDEX_FILE", "GIT_DIR", "GIT_WORK_TREE")


class Hook(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="hook-obra-")
        self.raiz = Path(self.tmp).resolve()
        self.ferr = self.raiz / "40-operacao-rotinas" / "ferramentas"
        self.ferr.mkdir(parents=True)
        for nome in ("reserva_obra.py", "reserva_hook.py"):
            shutil.copy(AQUI / nome, self.ferr / nome)
        (self.ferr / "app.py").write_text("x = 1\n", encoding="utf-8")
        (self.raiz / "README.md").write_text("fora\n", encoding="utf-8")
        for args in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"],
                     ["add", "-A"], ["commit", "-q", "-m", "base"]):
            subprocess.run(["git", *args], cwd=self.raiz, check=True, capture_output=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def hook(self, sessao, agente, arquivo=None, liberar=False, sem_identidade=False, session_id=None):
        env = {k: v for k, v in os.environ.items() if k not in LIMPAR}
        if not sem_identidade:
            env.update(OBRA_SESSAO=sessao)
        env["OBRA_AGENTE"] = agente
        evento = {"hook_event_name": "Stop" if liberar else "PreToolUse", "cwd": str(self.raiz)}
        if session_id:
            evento["session_id"] = session_id
        if arquivo is not None:
            evento.update(tool_name="Edit", tool_input={"file_path": str(arquivo)})
        cmd = [sys.executable, "-B", "-X", "utf8", str(self.ferr / "reserva_hook.py")] + (["--liberar-limpos"] if liberar else [])
        return subprocess.run(cmd, input=json.dumps(evento), capture_output=True, text=True, encoding="utf-8",
                              env=env, cwd=self.raiz, timeout=60)

    def reservas(self):
        gitdir = subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=self.raiz, capture_output=True,
                                text=True, check=True).stdout.strip()
        banco = Path(gitdir) / "reservas-de-obra.sqlite3"
        if not banco.exists():
            return {}
        with sqlite3.connect(banco) as db:
            return dict(db.execute("SELECT caminho, agente FROM obra"))

    def test_duas_sessoes(self):
        app = self.ferr / "app.py"
        r = self.hook("A", "Opus 3", app)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.reservas(), {"40-operacao-rotinas/ferramentas/app.py": "Opus 3"})
        r = self.hook("B", "Sonnet", app)                                   # outra sessão: barrada, com o dono
        self.assertEqual(r.returncode, 2)
        self.assertIn("reservado por Opus 3", r.stderr)
        r = self.hook("B", "Sonnet", self.ferr / "novo.py")                 # arquivo novo, livre: reserva para B
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.reservas()["40-operacao-rotinas/ferramentas/novo.py"], "Sonnet")
        self.assertEqual(self.hook("A", "Opus 3", app).returncode, 0)       # a dona renova sem barrar

    def test_fora_do_caminho_e_caminho_relativo(self):
        self.assertEqual(self.hook("A", "Opus 3", self.raiz / "README.md").returncode, 0)
        self.assertEqual(self.reservas(), {})
        r = self.hook("A", "Opus 3", "40-operacao-rotinas/ferramentas/app.py")   # relativo ao cwd do evento
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("40-operacao-rotinas/ferramentas/app.py", self.reservas())

    def test_checkout_sem_modulo_nao_faz_nada(self):
        (self.ferr / "reserva_obra.py").unlink()
        r = self.hook("A", "Opus 3", self.ferr / "app.py")
        self.assertEqual((r.returncode, r.stderr.strip()), (0, ""))

    def test_identidade_pelo_session_id_do_evento(self):
        r = self.hook("", "Haiku", self.ferr / "app.py", sem_identidade=True, session_id="sess-123")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.hook("B", "Sonnet", self.ferr / "app.py").returncode, 2)

    def test_stop_libera_so_o_que_esta_limpo(self):
        app, outro = self.ferr / "app.py", self.ferr / "outro.py"
        self.hook("A", "Opus 3", app)
        self.hook("A", "Opus 3", outro)
        outro.write_text("rascunho\n", encoding="utf-8")                     # obra em curso, suja
        self.hook("B", "Sonnet", self.ferr / "dela.py")                       # reserva de outra sessão
        r = self.hook("A", "Opus 3", liberar=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.reservas(), {"40-operacao-rotinas/ferramentas/outro.py": "Opus 3",
                                           "40-operacao-rotinas/ferramentas/dela.py": "Sonnet"})
        self.assertEqual(self.hook("B", "Sonnet", app).returncode, 0)         # app.py voltou a ficar livre


if __name__ == "__main__":
    unittest.main(verbosity=1)
