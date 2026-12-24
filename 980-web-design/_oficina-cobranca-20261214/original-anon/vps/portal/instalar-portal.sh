#!/usr/bin/env bash
# Instala o portal de importação e o leitor. Rodar como o administrador, de dentro da pasta enviada.
#   uso: sudo bash instalar-portal.sh      (pode rodar de novo: atualiza sem perder nada)
set -euo pipefail
cd "$(dirname "$0")"
B=/opt/qxfabe
exec 9>/run/lock/qxfabe-instalar-portal.lock
flock -x 9

test -x "$B/venv/bin/python"
"$B/venv/bin/python" -B -c 'from pypdf import PdfReader'
# 26/11/2026: o leitor do ERP (leitor_erp.py) roda no processar, que usa o python3 do sistema
# 06/12/2026: o leitor do orçamento (leitor_orcamento.py) também; orcamentos/ é a fila do gravador (vps/leitores/PUBLICAR-ORCAMENTO.md)
/usr/bin/python3 -B -c 'import pypdf' 2>/dev/null || apt-get install -y python3-pypdf
id qxfabe >/dev/null 2>&1 || useradd --system --home-dir "$B" --shell /usr/sbin/nologin qxfabe
install -d -m 750 -o qxfabe -g qxfabe "$B" "$B/entrada" "$B/fila" "$B/fila-ia" "$B/fila-carga-erp" "$B/importacoes" "$B/leituras" "$B/ia" "$B/acessos" "$B/orcamentos"
install -d -o root -g root -m 755 /usr/local/lib/qxfabe-ia
install -o root -g root -m 644 processar.py /usr/local/lib/qxfabe-ia/
if test -x "$B/ia/.local/bin/claude"; then
  install -o root -g root -m 755 "$B/ia/.local/bin/claude" /usr/local/lib/qxfabe-ia/claude
fi
install -d -m 700 -o qxfabe -g qxfabe "$B/documentos"
install -d -m 755 -o root -g root "$B/portal"
install -m 644 -o root -g root gerar_juridico.py "$B/portal/"
install -d -m 750 -o root -g qxfabe /etc/qxfabe
install -m 644 -o root -g root portal.py areas.json documentos_carga.python3 evolution_qxfabe.python3 reconciliar_marcas.python3 processar.python3 leitor_erp.python3 leitor_orcamento.py prompt-leitura.md teste_acessos.python3 teste_folha.python3 teste_painel.python3 teste_ligar.py "$B/portal/"
# 28/11/2026 (mapa de clientes, 0014): módulos que o portal.py importa; sem eles o portal não sobe
install -m 644 -o root -g root clientes_mapa.python3 mapa_tile.python3 geo_link.py "$B/portal/"
if [ ! -f "$B/portal/painel-config.json" ]; then
  install -m 640 -o root -g qxfabe painel-config.json "$B/portal/"
fi
install -m 750 -o root -g root novo-acesso.sh ligar-ia.sh "$B/portal/"

for u in qxfabe-ia.socket qxfabe-ia@.service qxfabe-portal.service qxfabe-processar.service qxfabe-processar.path qxfabe-processar.timer qxfabe-processar-ia.path qxfabe-processar-ia.timer qxfabe-processar-ia.service; do
  install -m 644 -o root -g root "systemd/$u" /etc/systemd/system/
done
systemctl daemon-reload
if [ "${QXFABE_APENAS_INSTALAR:-0}" != 1 ]; then
  systemctl enable --now qxfabe-ia.socket qxfabe-portal.service qxfabe-processar.path qxfabe-processar.timer qxfabe-processar-ia.path qxfabe-processar-ia.timer
  systemctl restart qxfabe-portal.service
fi

# login do sistema (D-025): Supabase Auth, liberado pelo administrador na tela /acessos.
#   chaves em /etc/qxfabe/login.env (SUPABASE_URL, SUPABASE_ANON_KEY, SUPABASE_SERVICE_KEY), coladas no servidor;
#   sem elas o portal responde "o login ainda não foi ligado" e toda tela fica fechada.
#   primeiro acesso, uma vez: sudo -u qxfabe env $(cat /etc/qxfabe/login.env | xargs) python3 $B/portal/portal.py --dono <e-mail do Qxdonó>
[ -f /etc/qxfabe/login.env ] || { install -m 640 -o root -g qxfabe /dev/null /etc/qxfabe/login.env; echo "falta preencher /etc/qxfabe/login.env"; }
# o novo-acesso.sh segue só para a porta do CRM (crm.caddy); o sistema não usa mais
[ -f /etc/caddy/acessos/sistema.caddy ] || bash "$B/portal/novo-acesso.sh" --montar
install -m 644 sistema.caddy /etc/caddy/sites/sistema.caddy
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null
chown -R caddy:caddy /var/log/caddy
systemctl reload caddy

[ "${QXFABE_APENAS_INSTALAR:-0}" != 1 ] || exit 0
sleep 1
test "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8081/api/eu)" = "401"
echo "PORTAL_OK (sem login, fechado)"
for unidade in qxfabe-portal.service qxfabe-processar.path qxfabe-processar.timer qxfabe-processar-ia.path qxfabe-processar-ia.timer; do
  systemctl is-active "$unidade"
done
