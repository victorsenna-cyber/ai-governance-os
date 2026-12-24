import { atom, read, update } from 'claude-code'
import type { Register, EngineInterface } from 'claude-code'

import type { Anterior, Cartao } from '../types'

// Duas peças:
//   Cartões de subagente: sempre ligados, numa faixa acima do prompt. Aparecem
//   quando um subagente começa e somem 20 s depois que ele termina.
//   Rascunho: painel lateral por comando (/painel). Enter guarda a linha;
//   "Enviar ao chat" manda o conjunto para a conversa principal.

const PANE = 'painel'
const SOME_APOS_MS = 20_000

const linhas = atom({ plugin: 'painel-lateral', key: 'linhas' } as const, [] as string[], { shape: 'linhas-1' })
const digitando = atom({ plugin: 'painel-lateral', key: 'digitando' } as const, '', { shape: 'digitando-1' })
const cartoes = atom({ plugin: 'painel-lateral', key: 'cartoes' } as const, [] as Cartao[], { shape: 'cartoes-1' })
const agora = atom({ plugin: 'painel-lateral', key: 'agora' } as const, 0, { shape: 'agora-1' })
const anterior = atom(
  { plugin: 'painel-lateral', key: 'anterior' } as const,
  { linhas: [], motivo: '' } as Anterior,
  { shape: 'anterior-1' },
)
// Modo ditado: a API de mod não alcança o microfone, então o rascunho
// pega carona no ditado da caixa do prompt. Ligado, o que a pessoa envia pela caixa
// (digitado ou ditado por voz) vira linha do rascunho em vez de ir ao chat. Desligado,
// só vai ao rascunho o que começa com "rascunho" ("rascunho, ligar para o fornecedor").
const ditado = atom({ plugin: 'painel-lateral', key: 'ditado' } as const, false, { shape: 'ditado-1' })
const PREFIXO = /^\s*rascunho\s*[,:;.\-–—]?\s+/i
let enviandoDoPainel = 0

// Cores: só chaves do tema (text, subtle, claude…), nunca cor crua. Assim o
// painel segue o tema do Claude Code, e com o tema "auto" segue o terminal.

function plural(n: number, um: string, varios: string): string {
  return `${n} ${n === 1 ? um : varios}`
}

async function limpar($: EngineInterface): Promise<void> {
  const lista = await read($, linhas)
  if (lista.length === 0) return
  await update($, anterior, (): Anterior => ({ linhas: lista, motivo: 'limpo' }))
  await update($, linhas, () => [])
}

async function recuperar($: EngineInterface): Promise<void> {
  const ant = await read($, anterior)
  if (ant.linhas.length === 0) return
  await update($, linhas, l => [...ant.linhas, ...l])
  await update($, anterior, (): Anterior => ({ linhas: [], motivo: '' }))
}

async function editar($: EngineInterface, i: number): Promise<void> {
  const lista = await read($, linhas)
  const alvo = lista[i]
  if (alvo === undefined) return
  const resto = (await read($, digitando)).trim()
  // O que estava sendo digitado não se perde: vira linha no lugar da editada.
  await update($, linhas, l => (resto ? l.map((x, j) => (j === i ? resto : x)) : l.filter((_, j) => j !== i)))
  await update($, digitando, () => alvo)
}

async function mover($: EngineInterface, i: number, d: -1 | 1): Promise<void> {
  await update($, linhas, l => {
    const j = i + d
    if (j < 0 || j >= l.length) return l
    return l.map((x, k) => (k === i ? l[j]! : k === j ? l[i]! : x))
  })
}

const FINAIS = new Set(['completed', 'failed', 'killed'])
const ROTULO: Record<string, string> = {
  pending: 'na fila',
  running: 'rodando',
  waiting: 'esperando',
  idle: 'ocioso',
  completed: 'concluído',
  failed: 'falhou',
  killed: 'parado',
}

function umaLinha(texto: string, max = 200): string {
  const limpo = texto.replace(/\s+/g, ' ').trim()
  return limpo.length > max ? limpo.slice(0, max - 1) + '…' : limpo
}

function resumoDaFerramenta(nome: string, input: unknown): string {
  const i = (input ?? {}) as Record<string, unknown>
  const campo =
    i.command ?? i.file_path ?? i.pattern ?? i.path ?? i.url ?? i.query ?? i.prompt ?? i.description
  const alvo = typeof campo === 'string' ? campo : JSON.stringify(i)
  return umaLinha(`${nome} ${alvo}`)
}

function duracao(ms: number): string {
  const s = Math.max(0, Math.round(ms / 1000))
  if (s < 60) return `${s}s`
  const m = Math.floor(s / 60)
  return `${m}m${String(s % 60).padStart(2, '0')}s`
}

function visivel(c: Cartao, ts: number): boolean {
  return !FINAIS.has(c.status) || ts - (c.fim ?? ts) < SOME_APOS_MS
}

async function sincronizarAgentes($: EngineInterface): Promise<void> {
  const lista = await $.agent.list()
  const ts = await $.clock.now()
  await update($, cartoes, atuais =>
    atuais.map(c => {
      const info = lista.find(a => a.id === c.id)
      if (!info) return FINAIS.has(c.status) ? c : { ...c, status: 'completed', fim: c.fim ?? ts }
      const fim = FINAIS.has(info.status) ? (c.fim ?? ts) : undefined
      return { ...c, tipo: info.type, descricao: info.description, status: info.status, fim }
    }),
  )
}

async function enviar($: EngineInterface, modo: 'chat' | 'prompt'): Promise<void> {
  const lista = await read($, linhas)
  const resto = (await read($, digitando)).trim()
  const todas = resto ? [...lista, resto] : lista
  if (todas.length === 0) {
    $.ui.toast('Rascunho vazio.')
    return
  }
  const texto = todas.join('\n')
  await update($, anterior, (): Anterior => ({ linhas: todas, motivo: 'enviado' }))
  if (modo === 'chat') {
    enviandoDoPainel++   // o próprio envio do rascunho não pode voltar para o rascunho
    try {
      await $.prompt.submit({ text: texto, asUser: true })
    } finally {
      enviandoDoPainel = Math.max(0, enviandoDoPainel - 1)
    }
    $.ui.toast(`Enviado ao chat (${todas.length} linha${todas.length > 1 ? 's' : ''}).`)
  } else {
    await $.prompt.fill({ text: texto, mode: 'append' })
    $.ui.toast('Rascunho posto no prompt.')
  }
  await update($, linhas, () => [])
  await update($, digitando, () => '')
}

async function alternarDitado($: EngineInterface, ligar?: boolean): Promise<boolean> {
  const atual = await read($, ditado)
  const novo = ligar ?? !atual
  await update($, ditado, () => novo)
  $.ui.status(novo ? '🎙 ditado → rascunho' : undefined)
  return novo
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: 'painel',
      description: 'Abre o rascunho ao lado do chat · /painel ditado liga o ditado por voz no rascunho · /painel fechar',
      argumentHint: '[ditado|fechar]',
      immediate: true,
    })
    if (await read($, ditado)) $.ui.status('🎙 ditado → rascunho')

    // Relógio dos cartões: só trabalha enquanto há cartão na tela.
    $.clock.every(1500, () => {
      void (async () => {
        const lista = await read($, cartoes)
        const ts = await $.clock.now()
        if (!lista.some(c => visivel(c, ts - 2000))) return
        await update($, agora, () => ts)
        if (lista.some(c => !FINAIS.has(c.status))) await sincronizarAgentes($)
      })()
    })

    return next(e)
  })

  on('command.run', { command: 'painel' }, async ($, e) => {
    const arg = e.args.trim().toLowerCase()
    if (arg === 'fechar' || arg === 'off') {
      await $.ui.close({ id: PANE })
      return { text: 'Rascunho fechado. As linhas guardadas continuam lá.' }
    }
    if (arg.startsWith('ditado') || arg === 'voz') {
      const quer = arg.endsWith(' off') || arg.endsWith(' desligar') ? false : arg.endsWith(' on') || arg.endsWith(' ligar') ? true : undefined
      const ligado = await alternarDitado($, quer)
      if (ligado) await $.ui.open({ id: PANE, title: 'Rascunho' })
      return {
        text: ligado
          ? 'Ditado ligado: dite na caixa do prompt (o ditado de voz do Claude Code) e dê Enter; cada envio vira uma linha do rascunho e não vai ao chat. /painel ditado de novo desliga.'
          : 'Ditado desligado: a caixa do prompt volta a falar com o chat. Começar a fala com "rascunho," ainda manda a linha para o rascunho.',
      }
    }
    // Sempre (re)abre e põe à frente, mesmo que esteja aberto atrás de outra aba.
    const aberto = await $.ui.open({ id: PANE, title: 'Rascunho', focus: true })
    return {
      text: aberto.isPlaced
        ? 'Rascunho aberto. ctrl+x tab volta a ele; /painel fechar fecha.'
        : `Rascunho pedido, ainda não desenhado: ${'reason' in aberto ? aberto.reason : 'sem espaço'}.`,
    }
  })

  // Ditado: o envio da caixa do prompt vira linha do rascunho (modo ligado, ou fala começando com "rascunho").
  on('prompt.submit', async ($, e, next) => {
    if (e.command || e.isMeta || e.origin?.kind !== 'composer' || enviandoDoPainel > 0) return next(e)
    const ligado = await read($, ditado)
    const temPrefixo = PREFIXO.test(e.text)
    if (!ligado && !temPrefixo) return next(e)
    const t = e.text.replace(PREFIXO, '').trim()
    if (!t) return next(e)
    if (ligado && /^\s*(desligar|parar)\s+ditado\s*[.!]?\s*$/i.test(t)) {
      await alternarDitado($, false)
      return { drop: 'Ditado desligado.' }
    }
    await update($, linhas, l => [...l, t])
    const n = (await read($, linhas)).length
    return { drop: `→ rascunho, linha ${n}` }
  }).catch(($, e, next) => next(e))

  // Tudo o que um subagente registra abre ou alimenta o cartão dele.
  on('session.append', async ($, e, next) => {
    if (!e.agentId) return next(e)
    const id = e.agentId
    const ts = await $.clock.now()

    const conhecidos = await read($, cartoes)
    if (!conhecidos.some(c => c.id === id)) {
      const info = (await $.agent.list()).find(a => a.id === id)
      const novo: Cartao = {
        id,
        tipo: info?.type ?? 'agente',
        descricao: info?.description ?? '',
        status: info?.status ?? 'running',
        inicio: ts,
        atividade: [],
      }
      await update($, cartoes, l => (l.some(c => c.id === id) ? l : [...l, novo].slice(-30)))
    }

    if (e.door === 'response') {
      const novas: string[] = []
      for (const bloco of e.message.content) {
        const b = bloco as { type: string; text?: string; name?: string; input?: unknown }
        if (b.type === 'text' && b.text?.trim()) novas.push('› ' + umaLinha(b.text))
        if (b.type === 'tool_use' && b.name) novas.push('▸ ' + resumoDaFerramenta(b.name, b.input))
      }
      if (novas.length > 0) {
        await update($, cartoes, l =>
          l.map(c => (c.id === id ? { ...c, atividade: [...c.atividade, ...novas].slice(-6) } : c)),
        )
      }
    }
    await update($, agora, () => ts)

    return next(e)
  }).catch(($, e, next) => next(e))

  // Faixa acima do prompt: os cartões.
  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (e.props.hasSurvey) return next(e)
    const ts = await read($, agora)
    const lista = (await read($, cartoes)).filter(c => visivel(c, ts))
    if (lista.length === 0) return next(e)

    const { Box, Text, Button } = $.ui.resolve(e)
    const colunas = Math.max(30, e.props.bodyColumns)
    const porLinha = Math.max(1, Math.min(4, Math.floor(colunas / 42), lista.length))
    const largura = Math.floor(colunas / porLinha)
    const fileiras = Math.ceil(lista.length / porLinha)
    const linhasDeAtividade = fileiras === 1 ? 2 : 1
    const alturaCartao = 3 + linhasDeAtividade
    const cabem = Math.max(1, Math.floor((e.props.maxRows - 1) / alturaCartao)) * porLinha

    const ordem = [...lista].sort(
      (a, b) => Number(FINAIS.has(a.status)) - Number(FINAIS.has(b.status)) || a.inicio - b.inicio,
    )
    const mostrados = ordem.slice(0, cabem)
    const sobra = ordem.length - mostrados.length

    return (
      <Box flexDirection="column">
        <Box flexDirection="row" flexWrap="wrap">
          {mostrados.map(c => {
            const ativo = !FINAIS.has(c.status)
            const cor = c.status === 'failed' || c.status === 'killed' ? 'error' : ativo ? 'claude' : 'success'
            const tempo = duracao((c.fim ?? (ts || c.inicio)) - c.inicio)
            const ultimas = c.atividade.slice(-linhasDeAtividade)
            return (
              <Box
                key={`c-${c.id}`}
                flexDirection="column"
                borderStyle="round"
                borderColor={cor}
                borderDimColor={!ativo}
                paddingX={1}
                width={largura}
              >
                <Box flexDirection="row">
                  <Box flexGrow={1}>
                    <Text wrap="truncate-end">
                      <Text color={cor}>{ativo ? '●' : c.status === 'completed' ? '✓' : '✕'} </Text>
                      <Text bold>{c.tipo}</Text>
                      <Text dimColor>
                        {c.descricao ? ` · ${c.descricao}` : ''} · {ROTULO[c.status] ?? c.status} · {tempo}
                      </Text>
                    </Text>
                  </Box>
                  <Button key={`v-${c.id}`} plain dimColor label="ver" onPress={() => $.ui.view({ agentId: c.id })} />
                </Box>
                {ultimas.length === 0 && <Text dimColor>aguardando a primeira ação…</Text>}
                {ultimas.map((linha, i) => (
                  <Text key={`a-${c.id}-${i}`} dimColor={!ativo || i < ultimas.length - 1} wrap="truncate-end">
                    {linha}
                  </Text>
                ))}
              </Box>
            )
          })}
        </Box>
        {sobra > 0 && <Text dimColor>+{sobra} agente(s) fora da faixa</Text>}
      </Box>
    )
  }).catch(($, e, next) => next(e))

  // Painel lateral: o rascunho.
  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Button, Input } = $.ui.resolve(e)
    const lista = await read($, linhas)
    const atual = await read($, digitando)

    const ant = await read($, anterior)
    const comDitado = await read($, ditado)
    const vazio = lista.length === 0 && atual.trim() === ''
    const caracteres = lista.reduce((n, l) => n + l.length, 0) + atual.trim().length

    return (
      <Box flexDirection="column" gap={1}>
        <Box flexDirection="row">
          <Box flexGrow={1}>
            <Text bold color="claude">
              Rascunho{' '}
              <Text dimColor>
                · {plural(lista.length, 'linha', 'linhas')}
                {caracteres > 0 ? ` · ${caracteres} car.` : ''}
              </Text>
            </Text>
          </Box>
          {comDitado ? (
            <Button key="ditado-on" variant="primary" label="🎙 ditado ligado" onPress={() => alternarDitado($)} />
          ) : (
            <Button key="ditado-off" plain label="🎙 ditado" onPress={() => alternarDitado($)} />
          )}
        </Box>

        {comDitado && (
          <Text color="claude" wrap="wrap">
            Dite na caixa do prompt e dê Enter: cada envio vira uma linha aqui, sem ir ao chat. "desligar ditado" ou o botão desliga.
          </Text>
        )}

        {lista.length === 0 ? (
          <Box flexDirection="column">
            <Text color="subtle">Junte o contexto aqui enquanto o Claude trabalha.</Text>
            <Text color="subtle">Enter guarda a linha · ✎ edita · ↑↓ reordena · × remove</Text>
          </Box>
        ) : (
          <Box flexDirection="column" borderStyle="round" borderColor="promptBorder" paddingX={1}>
            {lista.map((linha, i) => (
              <Box key={`l-${i}`} flexDirection="row" gap={1}>
                <Text color="subtle">{String(i + 1).padStart(2, ' ')}</Text>
                <Box flexGrow={1}>
                  <Text color="text" wrap="wrap">
                    {linha}
                  </Text>
                </Box>
                {lista.length > 1 && (
                  <Button key={`s-${i}`} plain dimColor label="↑" onPress={() => mover($, i, -1)} />
                )}
                {lista.length > 1 && (
                  <Button key={`d-${i}`} plain dimColor label="↓" onPress={() => mover($, i, 1)} />
                )}
                <Button key={`e-${i}`} plain dimColor label="✎" onPress={() => editar($, i)} />
                <Button
                  key={`x-${i}`}
                  plain
                  dimColor
                  label="×"
                  onPress={() => update($, linhas, l => l.filter((_, j) => j !== i))}
                />
              </Box>
            ))}
          </Box>
        )}

        <Input
          key="nova"
          placeholder="contexto… (Enter adiciona a linha)"
          submitLabel="adicionar"
          rows={3}
          value={atual}
          autoFocus
          onInput={v => void update($, digitando, () => v)}
          onSubmit={v => {
            const t = v.trim()
            void (async () => {
              if (t) await update($, linhas, l => [...l, t])
              await update($, digitando, () => '')
            })()
          }}
        />

        <Box flexDirection="row" gap={1} flexWrap="wrap">
          <Button
            key="enviar"
            variant="primary"
            dimColor={vazio}
            label="Enviar ao chat"
            onPress={() => enviar($, 'chat')}
          />
          <Button key="prompt" dimColor={vazio} label="Pôr no prompt" onPress={() => enviar($, 'prompt')} />
          {lista.length > 0 && <Button key="limpar" label="Limpar" onPress={() => limpar($)} />}
        </Box>

        {ant.linhas.length > 0 && (
          <Box flexDirection="row" gap={1}>
            <Box flexGrow={1}>
              <Text color="subtle" wrap="truncate-end">
                {ant.motivo === 'limpo' ? 'Limpou' : 'Enviou'} {plural(ant.linhas.length, 'linha', 'linhas')}
              </Text>
            </Box>
            <Button
              key="recuperar"
              plain
              label={ant.motivo === 'limpo' ? 'desfazer' : 'recuperar'}
              onPress={() => recuperar($)}
            />
          </Box>
        )}
      </Box>
    )
  })
}
