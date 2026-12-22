import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Barra, Janela, Motor } from '../types'

// Le ~/.mb-ia-switch/barra.json (gravado pelo mbiaswitch.py a cada delegacao) e o uso real do
// Claude que o app ja mede (% da janela de 5 h e de 7 dias). Nao le chave nem cofre.
const barra = atom({ plugin: 'mb-ia-switch-barra', key: 'barra' } as const, null)
const claude = atom({ plugin: 'mb-ia-switch-barra', key: 'claude' } as const, [])
const isHidden = atom({ plugin: 'mb-ia-switch-barra', key: 'isHidden' } as const, false)

const COR: Record<Motor['estado'], string> = {
  uso: 'success',        // verde: em uso
  proxima: '#3b82f6',    // azul: proxima da fila
  esgotada: 'error',     // vermelho: acabou
  espera: 'subtle',
  off: 'subtle',
}

function fmt(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1).replace('.', ',')}M`
  if (n >= 1_000) return `${Math.round(n / 1_000)}k`
  return String(Math.round(n))
}

async function lerBarra($: EngineInterface): Promise<void> {
  const casa = (await $.env.get('USERPROFILE')) ?? (await $.env.get('HOME'))
  if (!casa) return
  try {
    const dados = JSON.parse(await $.fs.read(`${casa}/.mb-ia-switch/barra.json`)) as Barra
    await update($, barra, () => dados)
  } catch {
    // sem arquivo ainda: a faixa mostra so o Claude
  }
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await lerBarra($)
    const { rateLimits } = await $.session.usage()
    await update($, claude, () => rateLimits.map(r => ({ kind: r.kind, percentUsed: r.percentUsed })))
    $.clock.every(20_000, () => void lerBarra($))
    return next(e)
  })

  on('session.measure', async ($, e, next) => {
    await update($, claude, () => e.rateLimits.map(r => ({ kind: r.kind, percentUsed: r.percentUsed })))
    return next(e)
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (e.props.hasSurvey || (await read($, isHidden))) return next(e)
    const dados = await read($, barra)
    const janelas: Janela[] = await read($, claude)
    const { Box, Text, Button } = $.ui.resolve(e)
    const fino = e.surface === 'terminal' ? 1 : 0.3
    const trilho = e.surface === 'terminal' ? 'userMessageBackground' : 'promptBorder'

    const cinco = janelas.find(j => j.kind === 'five_hour')
    const sete = janelas.find(j => j.kind === 'seven_day')
    const pctClaude = cinco?.percentUsed ?? null

    function Chip(p: { nome: string; texto: string; cor: string; pct: number | null; k: string }) {
      return (
        <Box key={p.k} flexDirection="column" minWidth={120}>
          <Text size="caption" color={p.cor}>
            ● <Text size="caption" color="text">{p.nome}</Text> <Text size="caption" dimColor>{p.texto}</Text>
          </Text>
          {p.pct === null ? null : (
            <Box backgroundColor={trilho} height={fino} width="100%">
              <Box backgroundColor={p.cor} height={fino} width={`${Math.min(100, Math.max(1, Math.round(p.pct)))}%`} />
            </Box>
          )}
        </Box>
      )
    }

    const chips = [
      Chip({
        k: 'claude',
        nome: 'Claude',
        cor: pctClaude !== null && pctClaude >= 100 ? 'error' : 'success',
        texto: cinco ? `5h ${Math.round(cinco.percentUsed)}%${sete ? ` · 7d ${Math.round(sete.percentUsed)}%` : ''}` : 'coordena',
        pct: pctClaude,
      }),
      ...(dados?.motores ?? []).map(m => {
        const total = m.cota ? `/${fmt(m.cota)}` : ''
        const unid = m.unidade === 'tokens' ? '' : ` ${m.unidade}`
        const fim = m.estado === 'off' ? ' sem login' : m.estado === 'esgotada' ? (m.volta ? ` volta ${m.volta}` : ' acabou') : ''
        return Chip({
          k: m.id,
          nome: m.nome,
          cor: COR[m.estado],
          texto: `${m.estimado ? '~' : ''}${fmt(m.usado)}${total}${unid}${fim}`,
          pct: m.cota ? (m.usado / m.cota) * 100 : m.estado === 'esgotada' ? 100 : null,
        })
      }),
    ]

    return (
      <Box flexDirection="row" flexWrap="wrap" gap="sm">
        {chips}
        <Button key="esconder" label="×" onPress={() => update($, isHidden, () => true)} />
      </Box>
    )
  })
}
