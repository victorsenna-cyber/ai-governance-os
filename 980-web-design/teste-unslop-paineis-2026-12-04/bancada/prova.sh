#!/usr/bin/env bash
# Prova de cada commit da fase 2: remonta as duas saídas (dado fictício), roda as duas réguas, o montar.py e confere git status.
set -u
PY=/c/Users/usuario/AppData/Local/Python/bin/python.exe
C=/c/Users/usuario/testes-unslop/paineis-casa/copia
B=/c/Users/usuario/testes-unslop/paineis-casa/bancada
cd "$C" || exit 9
(cd 980-web-design/painel-financeiro && $PY -X utf8 montar.py >/dev/null) || echo "montar.py: FALHOU"
$PY -X utf8 980-web-design/teste-local/montar_teste.py --payload "$B/payload-ficticio.json" --saida "$B/saida" >/dev/null 2>&1 || echo "montar_teste payload: FALHOU"
$PY -X utf8 980-web-design/teste-local/montar_teste.py --trafego --saida "$B/saida-trafego" >/dev/null 2>&1 || echo "montar_teste trafego: FALHOU"
(cd "$B" && $PY -X utf8 juntar-trafego.py saida saida-trafego >/dev/null) || echo "juntar: FALHOU"
node 60-planos/sistema-ui-2026-11-11/conferir-contraste.js > "$B/tmp/prova-contraste.log" 2>&1; echo "contraste: saída $? · $(tail -n 1 "$B/tmp/prova-contraste.log")"
node 980-web-design/painel-projetos/teste-trafego/conferir-trafego.cjs "$B/saida-trafego/stub-supabase.js" > "$B/tmp/prova-trafego.log" 2>&1; echo "tráfego: saída $? · $(tail -n 1 "$B/tmp/prova-trafego.log" | cut -c1-60)"
s=$(git status --short); [ -z "$s" ] && echo "git status: limpo" || { echo "git status: SUJO"; echo "$s"; }
