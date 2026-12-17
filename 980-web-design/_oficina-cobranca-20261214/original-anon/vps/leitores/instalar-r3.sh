#!/usr/bin/env bash
# Instala a R3 do lado da Qxfaby (28/11/2026): o rascunho das 5h30 e a ponte da fila para a Qxconsu.
# NÃO instala crm_twenty.py nem nada da onda 0009–0014 (isso é do instalar-leitores.sh). Não envia mensagem.
#   sudo bash instalar-r3.sh                       copia, testa, deixa o timer DESLIGADO
#   sudo bash instalar-r3.sh --ponte <chave.pub>   e cria a ponte SSH (usuário qxfabe-r3, comando forçado)
#   sudo bash instalar-r3.sh --ligar               e liga o qxfabe-resumo.timer (5h30 MT, só rascunho)
#   sudo bash instalar-r3.sh --reverter <pasta>    volta os arquivos da cópia e desliga o timer
set -euo pipefail
cd "$(dirname "$0")"
[[ $EUID == 0 ]] || { echo "rodar com sudo"; exit 2; }
B=/opt/qxfabe
arquivos=(resumo_papel.python3 fila_r3.python3 teste_resumo_papel.python3 teste_fila_r3.py)
unidades=(systemd/qxfabe-resumo.service systemd/qxfabe-resumo.timer)
if [[ "${1:-}" == --reverter ]]; then
  d=${2:?pasta da cópia}; for f in "${arquivos[@]}"; do if [ -f "$d/$f" ]; then install -m 0644 "$d/$f" "$B/leitores/$f"; fi; done
  systemctl disable --now qxfabe-resumo.timer 2>/dev/null || true; echo "revertido de $d"; exit 0
fi
id qxfabe >/dev/null 2>&1 || { echo "falta o usuário qxfabe"; exit 2; }
[ -f /etc/qxfabe/login.env ] || { echo "falta /etc/qxfabe/login.env"; exit 2; }
for f in "${arquivos[@]}" "${unidades[@]}"; do test -s "$f" || { echo "pacote incompleto: $f"; exit 2; }; done
python3 -B teste_fila_r3.py
python3 -B teste_resumo_papel.py "$PWD/resumo_papel.py" "$PWD/../portal/portal.py" 2>/dev/null \
  || echo "aviso: teste_resumo_papel contra o portal do pacote não rodou (o pacote não trouxe ../portal)"
systemd-analyze verify "${unidades[@]}"
install -d -m 700 /var/backups/qxfabe-sistema
copia=$(mktemp -d /var/backups/qxfabe-sistema/r3-XXXXXXXX)
for f in "${arquivos[@]}"; do if [ -f "$B/leitores/$f" ]; then cp -p "$B/leitores/$f" "$copia/"; fi; done
for f in "${arquivos[@]}"; do install -o root -g root -m 0644 "$f" "$B/leitores/$f"; done
for u in "${unidades[@]}"; do install -m 0644 "$u" /etc/systemd/system/; done
systemctl daemon-reload
# o resumo roda contra o portal QUE ESTÁ NO AR: confere que ele carrega e monta (imprime só a contagem)
sudo -u qxfabe python3 -B -c "
import sys; sys.path.insert(0,'$B/leitores'); import resumo_papel as r
r.carregar_env(); p=r.carregar_portal(); print('portal carregado; pessoas no resumo:', len(r.montar(p, {})))"
echo "cópia anterior: $copia (reverter: sudo bash instalar-r3.sh --reverter $copia)"
shift_args=("$@")
for ((i=0; i<${#shift_args[@]}; i++)); do
  case "${shift_args[$i]}" in
    --ponte)
      pub=${shift_args[$((i+1))]:?chave pública da casa}
      grep -q '^ssh-ed25519 ' "$pub" || { echo "chave pública inválida"; exit 2; }
      id qxfabe-r3 >/dev/null 2>&1 || useradd --system --create-home --home-dir /var/lib/qxfabe-r3 --shell /bin/sh qxfabe-r3
      passwd -l qxfabe-r3 >/dev/null
      install -d -o qxfabe-r3 -g qxfabe-r3 -m 0700 /var/lib/qxfabe-r3/.ssh
      { printf '%s' 'restrict,command="sudo -n -u qxfabe /usr/bin/python3 -I /opt/qxfabe/leitores/fila_r3.py ponte" '; cat "$pub"; } \
        > /var/lib/qxfabe-r3/.ssh/authorized_keys
      chown qxfabe-r3:qxfabe-r3 /var/lib/qxfabe-r3/.ssh/authorized_keys; chmod 0600 /var/lib/qxfabe-r3/.ssh/authorized_keys
      echo 'qxfabe-r3 ALL=(qxfabe) NOPASSWD: /usr/bin/python3 -I /opt/qxfabe/leitores/fila_r3.py ponte' > /etc/sudoers.d/qxfabe-r3
      chmod 0440 /etc/sudoers.d/qxfabe-r3; visudo -cf /etc/sudoers.d/qxfabe-r3
      cf=$(grep -rl '^AllowUsers' /etc/ssh/sshd_config /etc/ssh/sshd_config.d/ 2>/dev/null | head -1)
      if [ -n "$cf" ] && ! grep -q 'qxfabe-r3' "$cf"; then
        cp -p "$cf" "$copia/sshd-allowusers.conf"; sed -i '/^AllowUsers/ s/$/ qxfabe-r3/' "$cf"; sshd -t && systemctl reload ssh
      fi
      echo "ponte criada: usuário qxfabe-r3, comando forçado fila_r3.py ponte" ;;
    --ligar) systemctl enable --now qxfabe-resumo.timer; systemctl list-timers qxfabe-resumo.timer --no-pager ;;
  esac
done
