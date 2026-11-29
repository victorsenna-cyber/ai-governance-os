#!/bin/bash
# Instalar ou reverter no host, pelo circuito. Preserva os recibos e o histórico do vigia.
set -euo pipefail
nome=governanca-sync-vps
unidades=/etc/systemd/system
dropin=$unidades/vigia-entregas.service.d/60-sync-vps.conf
origem=$(dirname -- "$(readlink -f -- "$0")")
estado=${VIGIA_ESTADO:-/srv/ordens/vigia-entregas}
if [[ $EUID -ne 0 ]]; then echo "execute como root" >&2; exit 1; fi

aguardar_termino() {
  local i atual
  for ((i=0; i<260; i++)); do
    atual=$(systemctl show --value --property=ActiveState "$1")
    case $atual in inactive|failed) return 0;; esac
    sleep 1
  done
  echo "a unidade $1 ainda está ocupada" >&2
  return 1
}

case ${1:-} in
  instalar)
    systemctl is-active --quiet vigia-entregas.timer
    test -x /usr/bin/flock
    id ordens >/dev/null
    install -m 0644 "$origem/$nome.service" "$origem/$nome.timer" "$unidades/"
    install -D -m 0644 "$origem/vigia-sync-vps.conf" "$dropin"
    # A primeira janela passa a ser cobrada mesmo que o produtor nunca chegue ao primeiro recibo.
    minuto=$(date -u +%Y%m%dT%H%M)
    janela=${minuto:0:11}$(printf '%02d' "$((10#${minuto:11:2}/5*5))")Z
    runuser -u ordens -- mkdir -p -- "$estado/evidencias/$nome/$janela"
    systemctl daemon-reload
    systemctl enable --now "$nome.timer"
    systemctl start "$nome.service"
    ;;
  reverter)
    if [[ -f "$unidades/$nome.timer" ]]; then systemctl disable --now "$nome.timer"; fi
    if [[ -f "$unidades/$nome.service" ]]; then aguardar_termino "$nome.service"; fi
    rm -f -- "$dropin" "$unidades/$nome.timer" "$unidades/$nome.service"
    systemctl daemon-reload
    if [[ -d "$estado/evidencias/$nome" ]]; then
      aguardar_termino vigia-entregas.service
      # A pasta ativa habilita a cobrança no vigia. Arquivá-la preserva todas as janelas.
      arquivo=$(runuser -u ordens -- mktemp -d "$estado/$nome-retirado.XXXXXXXX")
      runuser -u ordens -- mv -T -- "$estado/evidencias/$nome" "$arquivo/evidencias"
    fi
    ;;
  *) echo "uso: bash instalar.sh instalar|reverter" >&2; exit 2;;
esac
