#!/bin/bash
# captura.sh — roda a captura do OpenWA na VPS, como o usuário `ordens`, no clone /srv/governanca, e publica.
#   captura.sh rodada [--espaco 30]     a rodada diária (rodada.py, uma conversa por vez) — chamada pelo openwa-rodada.timer
#   captura.sh chat <args do capturar>  a captura sob demanda (capturar.py), chamada pelo capturar.bat do PC via SSH
# Trava única (flock): rodada e captura manual nunca correm juntas. Instalado em /srv/openwa/ pelo publicar.py.
set -u
CLONE=/srv/governanca
PY=/srv/ordens/venv-whisper/bin/python      # faster-whisper + numpy; o ffmpeg vem do apt
export OPENWA_DIR=/srv/ordens/openwa        # só a chave (data/.api-key) e a chave MCP; o motor está em /srv/openwa
export OPENWA_URL=http://127.0.0.1:2785
export TRANSCREVER_MODELO=medium            # large-v3 em 2 vCPU estoura o timeout de 30 min por conversa
export TZ=America/Sao_Paulo PYTHONUNBUFFERED=1

if [ "$(id -un)" != "ordens" ]; then exec sudo -u ordens -H "$0" "$@"; fi
cd "$CLONE" || exit 1
exec 9>/srv/ordens/openwa/captura.lock
flock -w 1800 9 || { echo "outra captura em curso há 30 min; desisto"; exit 1; }

modo="${1:-rodada}"; shift || true
/usr/bin/python3 -X utf8 40-operacao-rotinas/ferramentas/sincronizar.py --sem-push >/dev/null 2>&1 || true
case "$modo" in
  rodada) "$PY" -X utf8 40-operacao-rotinas/ferramentas/openwa/rodada.py "$@"; rc=$? ;;
  chat)   "$PY" -X utf8 40-operacao-rotinas/ferramentas/openwa/capturar.py "$@"; rc=$? ;;
  *) echo "uso: captura.sh rodada|chat [args]"; exit 2 ;;
esac
/usr/bin/python3 -X utf8 40-operacao-rotinas/ferramentas/sincronizar.py || /usr/bin/python3 -X utf8 40-operacao-rotinas/ferramentas/sincronizar.py
exit $rc
