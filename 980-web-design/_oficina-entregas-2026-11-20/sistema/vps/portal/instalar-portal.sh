#!/usr/bin/env bash
# Instala o portal de importação e o leitor. Rodar como o administrador, de dentro da pasta enviada.
#   uso: sudo bash instalar-portal.sh      (pode rodar de novo: atualiza sem perder nada)
set -euo pipefail
cd "$(dirname "$0")"
B=/opt/fabricax

id fabricax >/dev/null 2>&1 || useradd --system --home-dir "$B" --shell /usr/sbin/nologin fabricax
install -d -m 750 -o fabricax -g fabricax "$B" "$B/entrada" "$B/fila" "$B/importacoes" "$B/leituras" "$B/ia" "$B/acessos"
install -d -m 755 -o root -g root "$B/portal"
install -d -m 750 -o root -g fabricax /etc/fabricax
install -m 644 -o root -g root portal.python3 processar.py prompt-leitura.md teste_acessos.python3 teste_folha.python3 teste_painel.python3 teste_ligar.py "$B/portal/"
install -m 750 -o root -g root novo-acesso.sh ligar-ia.sh "$B/portal/"

for u in fabricax-portal.service fabricax-processar.service fabricax-processar.path fabricax-processar.timer; do
  install -m 644 -o root -g root "systemd/$u" /etc/systemd/system/
done
systemctl daemon-reload
systemctl enable --now fabricax-portal.service fabricax-processar.path fabricax-processar.timer
systemctl restart fabricax-portal.service

# login do sistema (D-025): Supabase Auth, liberado pelo administrador na tela /acessos.
#   chaves em /etc/fabricax/login.env (SUPABASE_URL, SUPABASE_ANON_KEY, SUPABASE_SERVICE_KEY), coladas no servidor;
#   sem elas o portal responde "o login ainda não foi ligado" e toda tela fica fechada.
#   primeiro acesso, uma vez: sudo -u fabricax env $(cat /etc/fabricax/login.env | xargs) python3 $B/portal/portal.py --dono <e-mail do Donox>
[ -f /etc/fabricax/login.env ] || { install -m 640 -o root -g fabricax /dev/null /etc/fabricax/login.env; echo "falta preencher /etc/fabricax/login.env"; }
# o novo-acesso.sh segue só para a porta do CRM (crm.caddy); o sistema não usa mais
[ -f /etc/caddy/acessos/sistema.caddy ] || bash "$B/portal/novo-acesso.sh" --montar
install -m 644 sistema.caddy /etc/caddy/sites/sistema.caddy
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null
chown -R caddy:caddy /var/log/caddy
systemctl reload caddy

sleep 1
[ "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8081/api/eu)" = "401" ] && echo "PORTAL_OK (sem login, fechado)"
systemctl is-active fabricax-portal.service fabricax-processar.path fabricax-processar.timer
