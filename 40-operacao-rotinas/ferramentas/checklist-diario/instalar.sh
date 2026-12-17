#!/bin/bash
# Publica o motor numa cópia própria (/opt/continuum-checklist). O timer nunca roda do clone: edição em andamento que a
# sincronia traga para a VPS não cala a mensagem do dia. Código novo só entra por aqui, e só com os testes passando.
set -euo pipefail
if (( $# > 1 )) || [[ $# == 1 && $1 != --ligar ]]; then
    echo 'Uso: bash instalar.sh [--ligar]' >&2
    exit 2
fi
cd -- "$(dirname -- "$0")"
RAIZ=/opt/continuum-checklist
NOVA=$(mktemp -d /opt/.continuum-checklist.XXXXXX)
trap 'rm -rf -- "$NOVA"' EXIT
install -d -m 0755 "$NOVA/checklist-diario/verificadores"
for arquivo in ./*.py; do
    case "$arquivo" in ./vigia_nuvem.py|./teste_vigia_nuvem.py) continue ;; esac
    install -m 0644 "$arquivo" "$NOVA/checklist-diario/"
done
install -m 0644 verificadores/*.py "$NOVA/checklist-diario/verificadores/"
ln -s "$(readlink -f ../evolution)" "$NOVA/evolution"   # só o _comum.py, a via do mensageiro que os outros serviços já usam
chmod 0755 "$NOVA"
(cd "$NOVA/checklist-diario" && runuser -u ordens -- python3 -B -X utf8 -m unittest discover -b -v -p 'teste*.py')

install -d -m 0700 -o ordens -g "$(id -gn ordens)" /srv/ordens/checklist-diario
setfacl -m u:ordens:rx /srv/ordens/sonda-credenciais
runuser -u ordens -- test -r /srv/ordens/sonda-credenciais/estado.json
if [[ -d $RAIZ ]]; then
    rm -rf -- "$RAIZ.anterior"
    mv -- "$RAIZ" "$RAIZ.anterior"
fi
mv -- "$NOVA" "$RAIZ"
apoio=(checklist-pc.socket checklist-reparo.path checklist-retomar.path)
for unidade in checklist-diario.service checklist-diario.timer checklist-pc@.service \
               leitura-fable.service leitura-fable.timer leitura-fable-extra.path leitura-fable-extra.service \
               ordens-fable.service ordens-fable.timer \
               checklist-reparo.service checklist-retomar.service "${apoio[@]}"; do
    install -m 0644 "systemd/$unidade" "/etc/systemd/system/$unidade"
done
systemctl daemon-reload
if [[ ${1:-} == --ligar ]]; then
    systemctl enable --now "${apoio[@]}" checklist-diario.timer
fi
