export type Cartao = {
  id: string
  tipo: string
  descricao: string
  status: string
  inicio: number
  fim?: number
  atividade: string[]
}

/** O que saiu do rascunho por último, para voltar com um clique. */
export type Anterior = {
  linhas: string[]
  motivo: 'enviado' | 'limpo' | ''
}

declare module 'claude-code' {
  interface PluginState {
    'painel-lateral': {
      linhas: Shaped<string[]>
      digitando: Shaped<string>
      cartoes: Shaped<Cartao[]>
      agora: Shaped<number>
      anterior: Shaped<Anterior>
      /** Modo ditado: o envio da caixa do prompt (digitado ou ditado por voz) vira linha do rascunho. */
      ditado: Shaped<boolean>
    }
  }
}
