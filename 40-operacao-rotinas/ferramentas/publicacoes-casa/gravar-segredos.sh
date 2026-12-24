#!/usr/bin/env bash
# Grava os três segredos do publicador da casa (painel de projetos, painel de finanças, agenda de PDFs) na VPS.
# Quem roda é o {{OPERADOR}}, no terminal da VPS: os valores são digitados aqui, não aparecem na tela e não passam por chat.
# São os mesmos que hoje estão nos secrets do GitHub Actions (FINANCAS_SUPABASE_URL, FINANCAS_SUPABASE_KEY,
# FINANCAS_SYNC_TOKEN). A campanha continua desligada (PUBLICACOES_CAMPANHA_ATIVA=0).
#   uso:  sudo bash /srv/governanca/40-operacao-rotinas/ferramentas/publicacoes-casa/gravar-segredos.sh
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "rode com sudo"; exit 1; }
install -d -m 0755 -o root -g root /etc/governanca
read -rp  "FINANCAS_SUPABASE_URL (https://…supabase.co): " URL
read -rsp "FINANCAS_SUPABASE_KEY (não aparece): " KEY; echo
read -rsp "FINANCAS_SYNC_TOKEN (não aparece): " TOK; echo
[[ "$URL" == https://*.supabase.co* ]] || { echo "isso não parece a URL do Supabase"; exit 1; }
[ -n "$KEY" ] && [ -n "$TOK" ] || { echo "chave ou token vazio"; exit 1; }
umask 077
printf 'FINANCAS_SUPABASE_URL=%s\nFINANCAS_SUPABASE_KEY=%s\nFINANCAS_SYNC_TOKEN=%s\nPUBLICACOES_CAMPANHA_ATIVA=0\n' \
  "$URL" "$KEY" "$TOK" > /etc/governanca/publicacoes-casa.env
chown root:root /etc/governanca/publicacoes-casa.env; chmod 0600 /etc/governanca/publicacoes-casa.env
unset URL KEY TOK
systemctl start publicacoes-casa.service || true
for r in projetos-painel financas-painel agenda-pdfs disparo-campanha; do
  printf '%s: ' "$r"; python3 -c "import json;d=json.load(open('/var/lib/publicacoes-casa/$r.json'));print(d['estado'], d.get('motivo',''))"
done
echo "✅ segredos gravados. O timer publica a cada 5 min quando a main muda (e na virada do dia)."
