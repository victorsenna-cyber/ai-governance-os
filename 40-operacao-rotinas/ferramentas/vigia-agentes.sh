#!/bin/bash
# vigia-agentes.sh — sai 0 (e lista) só quando algum agente do Maestri caiu para o prompt do shell.
# Usado como pre-run da rotina "Vigia de agentes" do Orquestrador: sem queda, a rotina nem dispara (custo zero).
caidos=""
for a in "Fable" "Fable 2" "Opus" "Opus 2" "Opus 3" "Sonnet" "Sonnet 2" "Haiku" "Haiku 2"; do
  fim=$(maestri check "$a" 2>/dev/null | grep -v '^\s*$' | tail -3)
  if echo "$fim" | grep -qE '^PS [A-Z]:' && ! echo "$fim" | grep -qE 'contexto|Opus 5|Fable 5|Sonnet 5|Haiku 5'; then caidos="$caidos $a;"; fi
done
[ -z "$caidos" ] && exit 1
echo "$caidos"
