"""Uma passada do vigia no PC: marcos, leitores, conciliação e envio das observações à VPS (a cada 5 min, Agendador).

Tudo o que é do host fica em %LOCALAPPDATA%\\continuum-vigia\\ (fora do repo):
  leitores.json   {rotina: {revisoes, origem, destino}}: os IDs ligados no PC; tirar a rotina desliga
  credenciais\\    vigia-chave-opaca (32 bytes; ACL só do usuário), exposto como CREDENTIALS_DIRECTORY
  marcos\\ projecoes\\ evidencias\\   estado local (a projeção nunca sai do PC; só a observacao.json viaja)
Chave SSH: ~/.ssh/vigia_pc_observacoes, com o known_hosts_vigia_pc (comando forçado do coletor na VPS).
Cada fase roda mesmo se a anterior falhar, para a conciliação registrar completa=false e a janela aparecer SEM PROVA.
"""
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

AQUI = Path(__file__).resolve().parent
GOV = AQUI.parents[2]
BASE = Path(os.environ.get("VIGIA_PC") or Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "continuum-vigia")
SSH = Path.home() / ".ssh"
DESTINO = os.environ.get("VIGIA_PC_DESTINO", "coletor@{{VPS_IP}}")
PY = Path(sys.executable).with_name("python.exe") if sys.executable.lower().endswith("pythonw.exe") else Path(sys.executable)


def fases(cfg_path):
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    ids = [r for r in cfg if not r.startswith("_")]
    if not ids:
        return []
    perfis = [a for p in sorted(AQUI.glob("perfis-coleta-lote-*.json")) for a in ("--perfis", str(p))]
    py = [str(PY), "-B", "-X", "utf8"]
    return [
        py + [str(AQUI / "marcar_revisoes.py"), "--config", str(cfg_path), "--repo", str(GOV)],
        py + [str(AQUI / "rodar_leitores.py"), "--config", str(cfg_path), "--raiz", str(BASE / "projecoes")],
        py + [str(AQUI / "rodar_coletores.py"), *perfis, *[a for i in ids for a in ("--habilitar", i)],
              "--origem", str(BASE / "projecoes" / "origem"), "--destino", str(BASE / "projecoes" / "destino"),
              "--evidencias", str(BASE / "evidencias")],
        py + [str(AQUI / "transportar_observacao_pc.py"), "enviar", *[a for i in ids for a in ("--rotina", i)],
              "--evidencias", str(BASE / "evidencias"), "--destino", DESTINO,
              "--identidade", str(SSH / "vigia_pc_observacoes"), "--known-hosts", str(SSH / "known_hosts_vigia_pc")],
    ]


def vigiar_checklist():
    try:
        subprocess.run([str(PY), "-B", "-X", "utf8", str(AQUI.parent / "checklist-diario/vigia_computador.py"),
                        str(BASE), DESTINO], capture_output=True, timeout=60, check=True)
    except (OSError, subprocess.SubprocessError):
        with (BASE / "vigia-pc.log").open("a", encoding="utf-8") as log:
            log.write("Passada independente do checklist falhou.\n")


def main():
    # O receptor precisa estar instalado antes da primeira chamada. Não atrasa os leitores.
    if (BASE / "checklist-ligado").is_file():
        threading.Thread(target=vigiar_checklist, daemon=False).start()
    cfg = BASE / "leitores.json"
    if not cfg.is_file():
        return 0
    env = dict(os.environ, CREDENTIALS_DIRECTORY=str(BASE / "credenciais"))
    log = BASE / "vigia-pc.log"
    rc = 0
    with log.open("a", encoding="utf-8") as f:
        for argv in fases(cfg):
            r = subprocess.run(argv, cwd=AQUI, env=env, capture_output=True, text=True, timeout=600,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if r.returncode:
                rc = 1
                f.write(f"{Path(argv[4]).name} rc={r.returncode}: {(r.stdout + r.stderr).strip()[-400:]}\n")
    return rc


if __name__ == "__main__":
    sys.exit(main())
