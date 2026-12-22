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
export type Barra = { atualizado: string; motores: Motor[] }
export type Janela = { kind: string; percentUsed: number }

declare module 'claude-code' {
  interface PluginState {
    'mb-ia-switch-barra': { barra: Barra | null; claude: Janela[]; isHidden: boolean }
  }
}
