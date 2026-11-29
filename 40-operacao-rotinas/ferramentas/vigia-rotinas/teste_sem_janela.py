import subprocess
import sys
import unittest

import sem_janela

FILHO = "import ctypes; print(ctypes.windll.kernel32.GetConsoleWindow())"


@unittest.skipUnless(sem_janela.ATIVO, "só no Windows")
class SemJanela(unittest.TestCase):
    def test_filho_de_console_nasce_sem_janela(self):
        r = subprocess.run([sys.executable, "-c", FILHO], capture_output=True, text=True, timeout=30, check=True)
        self.assertEqual(r.stdout.strip(), "0")

    def test_preserva_flags_e_startupinfo_do_chamador(self):
        info = subprocess.STARTUPINFO()
        p = subprocess.Popen([sys.executable, "-c", "pass"], startupinfo=info,
                             creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
        p.wait(timeout=30)
        self.assertEqual(p.returncode, 0)

    def test_importar_duas_vezes_nao_empilha(self):
        import importlib
        antes = subprocess.Popen.__init__
        importlib.reload(sem_janela)
        self.assertIs(subprocess.Popen.__init__, antes)


if __name__ == "__main__":
    unittest.main()
