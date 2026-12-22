export type Motor = {
  id: string
  nome: string
  tipo: string
  usado: number
  cota: number | null
  unidade: string
  periodo: string
  estimado: boolean
  esgotada: boolean
  volta?: string | null
  estado: 'uso' | 'proxima' | 'esgotada' | 'espera' | 'off'
}
export type Hoje = {
  pedidos: number
  tokens: number
  imagens: number
  trocas: number
  custo_usd: number
  estimado: boolean
}
export type Barra = { atualizado: string; motores: Motor[]; hoje?: Hoje }
export type Janela = { kind: string; percentUsed: number }
export type Modo = 'off' | 'leve' | 'auto' | 'max'
export type Detalhe = { titulo: string; texto: string }

declare module 'claude-code' {
  interface PluginState {
    'mb-ia-switch-barra': {
      barra: Barra | null
      claude: Janela[]
      isHidden: boolean
      modo: Modo
      detalhe: Detalhe | null
      isRodando: boolean
    }
  }
}
