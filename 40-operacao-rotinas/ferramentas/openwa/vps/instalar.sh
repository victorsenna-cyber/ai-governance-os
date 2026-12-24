#!/bin/bash
# instalar.sh — roda na VPS como root, chamado pelo publicar.py do PC depois de copiar esta pasta para /srv/openwa/.
# Sobe o contêiner, prepara a chave para o usuário `ordens`, o Whisper e o timer diário da rodada (05h BSB).
set -eu
cd /srv/openwa
chmod 755 captura.sh
[ -f .env ] || { echo ".env ausente em /srv/openwa"; exit 1; }
chmod 600 .env

# venv do Whisper para o usuário de serviço (python3.14-venv e ffmpeg pelo apt)
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq ffmpeg python3.14-venv >/dev/null
if [ ! -x /srv/ordens/venv-whisper/bin/python ]; then
  su - ordens -s /bin/bash -c 'python3 -m venv /srv/ordens/venv-whisper && /srv/ordens/venv-whisper/bin/pip install -q faster-whisper numpy'
fi

docker compose up -d
for i in $(seq 1 30); do
  curl -sf http://127.0.0.1:2785/api/health/ready >/dev/null && break; sleep 5
done

# a chave de leitura vai para o usuário ordens, fora do data/ do motor
install -d -o ordens -g ordens -m 700 /srv/ordens/openwa /srv/ordens/openwa/data
install -o ordens -g ordens -m 600 data/.api-key /srv/ordens/openwa/data/.api-key

# o PC chama a captura sob demanda por SSH como root; o captura.sh se reexecuta como ordens (sudo -u)
touch /srv/ordens/openwa/rodada.log && chown ordens:ordens /srv/ordens/openwa/rodada.log

cat > /etc/systemd/system/openwa-rodada.service <<'UNIT'
[Unit]
Description=Continuum: captura diária do WhatsApp pelo OpenWA (rodada.py), publica na main
After=network-online.target docker.service
Wants=network-online.target

[Service]
Type=oneshot
User=ordens
WorkingDirectory=/srv/governanca
ExecStart=/srv/openwa/captura.sh rodada --espaco 30
TimeoutStartSec=3h
StandardOutput=append:/srv/ordens/openwa/rodada.log
StandardError=append:/srv/ordens/openwa/rodada.log
UNIT

cat > /etc/systemd/system/openwa-rodada.timer <<'UNIT'
[Unit]
Description=Continuum: rodada diária do OpenWA às 05h (BSB)

[Timer]
OnCalendar=*-*-* 05:00:00 America/Sao_Paulo
Persistent=true

[Install]
WantedBy=timers.target
UNIT

systemctl daemon-reload
systemctl enable --now openwa-rodada.timer
docker ps --filter name=openwa-api --format '{{.Names}} {{.Status}}'
systemctl list-timers openwa-rodada.timer --no-pager | head -3
