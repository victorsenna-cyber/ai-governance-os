#!/usr/bin/env bash
# Instala os leitores do R6 que rodam pelo systemd (a ponte do CRM, o Ligar e, desde 26/11/2026, a carga do ERP). Rodar como o administrador,
# de dentro da pasta enviada:  sudo bash instalar-leitores.sh   (pode rodar de novo: atualiza)
set -euo pipefail
cd "$(dirname "$0")"
B=/opt/qxfabe
id qxfabe >/dev/null 2>&1 || { echo "falta o usuário qxfabe (instalar o portal antes)"; exit 2; }
[ -f /etc/qxfabe/login.env ] || { echo "falta /etc/qxfabe/login.env"; exit 2; }
[ -f /home/qxconsu/.twenty-trava-key ] || { echo "falta a chave do CRM em /home/qxconsu/.twenty-trava-key"; exit 2; }
for arquivo in crm_twenty.python3 teste_crm_twenty.python3 endereco_twenty.python3 teste_endereco_twenty.python3 resumo_papel.python3 teste_resumo_papel.python3 ligar_twenty.python3 teste_ligar_twenty.python3 carga_erp.python3 teste_carga_erp.py systemd/qxfabe-{crm,ligar,carga-erp}.{service,timer} systemd/qxfabe-ligar.path systemd/qxfabe-carga-erp.path; do
  test -s "$arquivo" || { echo "Pacote incompleto: $arquivo"; exit 2; }
done
# Valide a nova versão antes de substituir arquivos. Guarde scripts e unidades para reversão local.
exec 9>/run/lock/qxfabe-instalar-leitores.lock
flock -x 9
aqui=$PWD
arquivos=(crm_twenty.python3 teste_crm_twenty.python3 endereco_twenty.python3 teste_endereco_twenty.python3 resumo_papel.python3 teste_resumo_papel.python3 ligar_twenty.python3 teste_ligar_twenty.python3 carga_erp.python3 teste_carga_erp.py)
unidades=(systemd/qxfabe-{crm,ligar,carga-erp}.{service,timer} systemd/qxfabe-ligar.path systemd/qxfabe-carga-erp.path)
python3 -B teste_crm_twenty.py "$aqui/crm_twenty.py"
python3 -B teste_ligar_twenty.py
python3 -B teste_endereco_twenty.py
python3 -B teste_carga_erp.py
if test -f "$B/portal/portal.py"; then
  QXFABE_0009=1 python3 -B teste_resumo_papel.py "$aqui/resumo_papel.py" "$B/portal/portal.py"
fi
systemd-analyze verify "${unidades[@]}"
install -d -m 700 /var/backups/qxfabe-sistema
anterior=$(mktemp -d /var/backups/qxfabe-sistema/leitores-XXXXXXXX)
destinos=()
for f in "${arquivos[@]}"; do destinos+=("$B/leitores/$f"); done
for f in "${unidades[@]}"; do destinos+=("/etc/systemd/system/${f##*/}"); done
for destino in "${destinos[@]}"; do
  if test -e "$destino"; then cp -a --parents "$destino" "$anterior"; fi
done
habilitadas=()
ativas=()
for unidade in qxfabe-crm.timer qxfabe-ligar.timer qxfabe-ligar.path qxfabe-carga-erp.path qxfabe-carga-erp.timer; do
  if systemctl is-enabled --quiet "$unidade"; then habilitadas+=("$unidade"); fi
  if systemctl is-active --quiet "$unidade"; then ativas+=("$unidade"); fi
done
reverter() {
  trap - ERR
  set +e
  systemctl stop qxfabe-crm.timer qxfabe-ligar.path qxfabe-ligar.timer qxfabe-carga-erp.path qxfabe-carga-erp.timer
  for unidade in qxfabe-crm.timer qxfabe-ligar.path qxfabe-ligar.timer qxfabe-carga-erp.path qxfabe-carga-erp.timer; do
    systemctl disable "$unidade"
  done
  for destino in "${destinos[@]}"; do
    if test -e "$anterior$destino"; then cp -a "$anterior$destino" "$destino"
    elif test -f "$destino"; then mv "$destino" "$anterior/${destino##*/}.novo"; fi
  done
  systemctl daemon-reload
  if (( ${#habilitadas[@]} )); then systemctl enable "${habilitadas[@]}"; fi
  if (( ${#ativas[@]} )); then systemctl start "${ativas[@]}"; fi
  exit 1
}
trap reverter ERR
if (( ${#ativas[@]} )); then systemctl stop "${ativas[@]}"; fi
for unidade in qxfabe-crm.service qxfabe-ligar.service qxfabe-carga-erp.service; do
  while [[ $(systemctl show -p ActiveState --value "$unidade") =~ ^(active|activating|deactivating)$ ]]; do sleep 1; done
done
install -d -m 755 -o root -g root "$B/leitores"
install -d -m 750 -o qxfabe -g qxfabe "$B/ligar" "$B/fila-carga-erp"
install -m 644 -o root -g root "${arquivos[@]}" "$B/leitores/"
install -m 644 -o root -g root "${unidades[@]}" /etc/systemd/system/
systemctl daemon-reload
if [ "${QXFABE_APENAS_INSTALAR:-0}" != 1 ]; then
  systemctl enable --now qxfabe-crm.timer qxfabe-ligar.path qxfabe-ligar.timer qxfabe-carga-erp.path qxfabe-carga-erp.timer
  for unidade in qxfabe-crm.timer qxfabe-ligar.timer qxfabe-ligar.path qxfabe-carga-erp.path qxfabe-carga-erp.timer; do
    systemctl is-active "$unidade"
  done
fi
trap - ERR
