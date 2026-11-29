"""No PC, todo subprocess do vigia nasce sem janela. Importar é o bastante; fora do Windows não faz nada.

27/11/2026 (Opus). As tarefas do Agendador rodam em pythonw, que não tem console: cada filho de console
(git, ssh, gh, pdfinfo, python.exe) ganhava um console próprio e abria uma janela preta na frente de tudo,
a cada 5 minutos. Este módulo envolve o subprocess.Popen.__init__ (que run, check_output e call usam) para
pôr CREATE_NO_WINDOW nas flags e um STARTUPINFO com SW_HIDE, salvo quando o chamador já trouxe o seu.
Regra da casa: no PC, todo subprocess vai com CREATE_NO_WINDOW (OPERACAO.md, "Sem janela no PC").
"""
import subprocess
import sys

ATIVO = sys.platform == "win32"

if ATIVO and not getattr(subprocess.Popen, "_sem_janela", False):
    _original = subprocess.Popen.__init__

    def _init_sem_janela(self, *args, **kwargs):
        kwargs["creationflags"] = (kwargs.get("creationflags") or 0) | subprocess.CREATE_NO_WINDOW
        if kwargs.get("startupinfo") is None:
            info = subprocess.STARTUPINFO()
            info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            info.wShowWindow = 0  # SW_HIDE
            kwargs["startupinfo"] = info
        _original(self, *args, **kwargs)

    subprocess.Popen.__init__ = _init_sem_janela
    subprocess.Popen._sem_janela = True
