# Barra de consumo e painel de agentes do Claude Code

> Vem da Continuum, igual à que usamos. **Não editar aqui:** a fonte é a Governança (`90-templates/repo-cliente/ferramentas/cli/`) e a sincronia traz a versão nova.

## O que aparece na tela

- **Embaixo, a barra de consumo, em duas linhas:**
  - **Linha 1:** o modelo da conversa (ex.: Opus, Sonnet), quanto do plano já foi usado na janela de **5 horas** e na **semana**, o limite de cada modelo que tem limite próprio (ex.: **Fable**), e a hora em que cada um zera (↻).
  - **Linha 2:** os **tokens gastos por modelo** (Fable, Opus, Sonnet, Haiku) nas últimas 5 horas e na semana.
  - **Cores:** azul até 70%, laranja até 90%, magenta acima de 90%.
- **Acima do prompt, os agentes em cartões:** cada subagente que a conversa aciona (o coordenador, os especialistas, o varredor) aparece num cartão enquanto trabalha e some 20 segundos depois de terminar.
- **`/painel`** abre um rascunho ao lado. Enter guarda a linha, e "Enviar ao chat" manda o conjunto para a conversa.
- **Ditado no rascunho:** `/painel ditado` (ou o botão 🎙 do painel) liga o modo ditado. Com ele ligado, o que se envia pela caixa do prompt, digitado ou ditado por voz, vira uma linha do rascunho e não vai ao chat. Dizer "desligar ditado" ou repetir o comando desliga. Com o ditado desligado, uma fala que começa com "rascunho," também vai para o rascunho.

## Como instalar

**O jeito fácil:** abrir o Claude Code nesta pasta e pedir *"instala a barra de consumo e o painel de agentes"*. O Claude roda o instalador e confere.

**À mão, no PowerShell ou no terminal:**

```
python3 "<pasta deste repositório>/<pasta das ferramentas>/cli/instalar-cli.py"
```

Depois, fechar e abrir o Claude Code.

- **Ver antes o que muda:** `--ver`
- **Voltar ao que era:** `--desfazer`

O instalador guarda uma cópia de tudo o que troca, e só mexe na pasta `~/.claude` do usuário. **Nada vai para o GitHub.**

## Privacidade

- **O % do plano:** a barra usa o login do próprio Claude Code para perguntar esse número à Anthropic. Ela não grava, não mostra e não envia o login para nenhum outro lugar.
- **Os tokens:** são contados nos históricos do próprio computador e não saem dele.
- **Pasta por usuário:** cada pessoa que usa o computador instala na própria pasta.

## Quando não funciona

| Sintoma | O que é |
|---|---|
| A barra mostra `--` | o Claude Code ainda não mandou os limites; aparece depois da primeira resposta |
| Mostra "(há N min)" | a consulta do plano falhou e ficou o último valor; volta sozinha |
| Os cartões não aparecem | versão do Claude Code sem suporte a mod: atualizar o Claude Code e rodar o instalador de novo |
| Aviso do Python da Microsoft Store | funciona, mas é lento; instalar o Python de python.org e rodar de novo |
