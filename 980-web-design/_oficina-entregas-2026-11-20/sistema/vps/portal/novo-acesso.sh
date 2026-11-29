#!/usr/bin/env bash
# Dá (ou troca) o acesso de uma pessoa ao sistema. A senha é digitada aqui, duas vezes, e não aparece;
# no servidor fica só o resumo dela (bcrypt). Nunca por argumento, nunca no chat, nunca em arquivo do repositório.
#   uso: sudo bash novo-acesso.sh donox          (nome curto, minúsculas: donox, max, pessoadx, pessoavx)
#        sudo bash novo-acesso.sh --remover max
#        sudo bash novo-acesso.sh --lista
set -euo pipefail
DIR=/etc/caddy/acessos
LISTA=$DIR/sistema.usuarios
install -d -m 750 -o root -g caddy "$DIR"
[ -f "$LISTA" ] || install -m 640 -o root -g caddy /dev/null "$LISTA"

montar() {
  local tmp; tmp=$(mktemp)
  { echo "basic_auth {"
    if [ -s "$LISTA" ]; then
      while read -r n h; do [ -n "$n" ] && printf '\t%s %s\n' "$n" "$h"; done < "$LISTA"
    else  # ninguém cadastrado: porta fechada para todos (senha aleatória, jogada fora)
      printf '\tninguem %s\n' "$(caddy hash-password --plaintext "$(openssl rand -hex 24)")"
    fi
    echo "}"; } > "$tmp"
  install -m 640 -o root -g caddy "$tmp" "$DIR/sistema.caddy"; rm -f "$tmp"
  caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null
  chown -R caddy:caddy /var/log/caddy
  systemctl reload caddy
}

case "${1:-}" in
  --lista)   cut -d' ' -f1 "$LISTA"; exit 0 ;;
  --montar)  montar; echo "acessos remontados"; exit 0 ;;
  --remover) N=${2:?"uso: --remover <nome>"}; grep -v "^$N " "$LISTA" > "$LISTA.tmp" || true
             install -m 640 -o root -g caddy "$LISTA.tmp" "$LISTA"; rm -f "$LISTA.tmp"; montar; echo "acesso de $N removido"; exit 0 ;;
esac

NOME=${1:?"uso: sudo bash novo-acesso.sh <nome>"}
[[ "$NOME" =~ ^[a-z0-9._-]{2,32}$ ]] || { echo "nome: só minúsculas, números, ponto e hífen (ex.: donox)"; exit 1; }
echo "Senha de $NOME (mínimo 12 caracteres; digite duas vezes, ela não aparece):"
HASH=$(caddy hash-password)
grep -v "^$NOME " "$LISTA" > "$LISTA.tmp" || true
echo "$NOME $HASH" >> "$LISTA.tmp"
install -m 640 -o root -g caddy "$LISTA.tmp" "$LISTA"; rm -f "$LISTA.tmp"
montar
echo "✅ $NOME entra em https://sistema.fabricaxdominio.example/importar"
