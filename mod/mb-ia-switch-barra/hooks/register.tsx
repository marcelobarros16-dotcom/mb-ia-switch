import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Barra, Detalhe, Janela, Modo, Motor } from '../types'

// Painel da MB IA Switch acima da caixa de texto. Inspirado no painel do ponytail (MIT),
// escrito do zero. Le ~/.mb-ia-switch/barra.json (gravado pelo mbiaswitch.py) e o uso real
// do Claude que o app ja mede. Nao le chave nem conteudo do cofre.
const P = 'mb-ia-switch-barra'
const barra = atom({ plugin: 'mb-ia-switch-barra', key: 'barra' } as const, null)
const claude = atom({ plugin: 'mb-ia-switch-barra', key: 'claude' } as const, [])
const isHidden = atom({ plugin: 'mb-ia-switch-barra', key: 'isHidden' } as const, false)
const modo = atom({ plugin: 'mb-ia-switch-barra', key: 'modo' } as const, 'auto')
const detalhe = atom({ plugin: 'mb-ia-switch-barra', key: 'detalhe' } as const, null)
const isRodando = atom({ plugin: 'mb-ia-switch-barra', key: 'isRodando' } as const, false)

const MODOS: Modo[] = ['off', 'leve', 'auto', 'max']
const NOME_MODO: Record<Modo, string> = { off: 'off', leve: 'leve', auto: 'auto', max: 'máx' }

const REGRA =
  'Use o script da skill MB IA Switch (python ~/.claude/skills/mb-ia-switch/scripts/mbiaswitch.py; ' +
  'instrucoes em ~/.claude/skills/mb-ia-switch/SKILL.md) para mandar a execucao para as IAs auxiliares ' +
  'do perfil, com o contexto do cofre, e confira o resultado antes de aplicar. Regras: diga o custo antes; ' +
  'IA paga so com OK; nunca envie senha, chave, dado de cliente ou valor financeiro.'
const TEXTO_MODO: Record<Modo, string | null> = {
  off: null,
  leve: `MB IA Switch, modo leve: delegue so imagem e video; texto e codigo voce mesmo faz. ${REGRA}`,
  auto:
    'MB IA Switch, modo auto: delegue imagem, video e texto em volume (variacoes de legenda, descricoes, ' +
    `rascunhos, traducoes, resumos de documento longo sem dado sensivel). ${REGRA}`,
  max:
    'MB IA Switch, modo maximo: poupe a cota do Claude ao maximo. Delegue toda execucao que nao for decisao, ' +
    `codigo do sistema do usuario ou dado sensivel; voce planeja, coordena e confere. ${REGRA}`,
}

const COR: Record<Motor['estado'], string> = {
  uso: 'success',        // verde: em uso
  proxima: '#3b82f6',    // azul: proxima da fila
  esgotada: 'error',     // vermelho: acabou
  espera: 'subtle',
  off: 'subtle',
}

function fmt(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1).replace('.', ',')}M`
  if (n >= 1_000) return `${(n / 1_000).toFixed(n >= 10_000 ? 0 : 1).replace('.', ',')}k`
  return String(Math.round(n))
}

async function casa($: EngineInterface): Promise<string | undefined> {
  return (await $.env.get('USERPROFILE')) ?? (await $.env.get('HOME'))
}

async function lerBarra($: EngineInterface): Promise<void> {
  const c = await casa($)
  if (!c) return
  try {
    const dados = JSON.parse(await $.fs.read(`${c}/.mb-ia-switch/barra.json`)) as Barra
    await update($, barra, () => dados)
  } catch {
    // sem arquivo ainda: o painel mostra so o Claude
  }
}

// Roda um comando do script (status, gasto, checklist, barra) sem gastar o Claude.
async function rodarScript($: EngineInterface, args: string[]): Promise<string> {
  const c = await casa($)
  const script = `${c}/.claude/skills/mb-ia-switch/scripts/mbiaswitch.py`
  for (const py of ['python', 'python3', 'py']) {
    try {
      const r = await $.process.run([py, script, ...args], { timeoutMs: 60_000 })
      return (r.stdout || r.stderr).trim() || `(sem saida, codigo ${r.exitCode})`
    } catch {
      // tenta o proximo nome do Python
    }
  }
  return 'Nao achei o Python neste PC (python, python3 ou py).'
}

async function mostrar($: EngineInterface, titulo: string, args: string[]): Promise<void> {
  await update($, isRodando, () => true)
  const texto = await rodarScript($, args)
  await update($, detalhe, () => ({ titulo, texto }) as Detalhe)
  await update($, isRodando, () => false)
  await lerBarra($)
}

async function trocarModo($: EngineInterface, m: Modo): Promise<void> {
  if ((await read($, modo)) === m) return
  await update($, modo, () => m)
  await $.store.set('modo', m)
  const texto = TEXTO_MODO[m] ?? 'MB IA Switch, modo off: nao delegue para IAs auxiliares; faca voce mesmo.'
  await $.session.append({ message: { type: 'user', content: [{ type: 'text', text: texto }] } })
  $.ui.toast(`MB IA Switch: delegar = ${NOME_MODO[m]}`)
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const salvo = await $.store.get('modo')
    if (typeof salvo === 'string' && (MODOS as string[]).includes(salvo)) await update($, modo, () => salvo as Modo)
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

  // O modo vira uma secao curta do prompt de sistema (off = nada).
  on('prompt.compose', async ($, e, next) => {
    const r = await next(e)
    const texto = TEXTO_MODO[await read($, modo)]
    if (!texto) return r
    return { sections: [...r.sections, { id: `${P}:modo`, text: texto, scope: 'session' as const }] }
  })

  // O Marcelo pediu: o painel do ponytail sai da faixa enquanto o nosso estiver ligado.
  on('ui.render', { component: 'AbovePromptList' }, async ($, e, next) => {
    if (await read($, isHidden)) return next(e)
    return next({ ...e, props: { ...e.props, rows: e.props.rows.filter(r => !r.plugin.startsWith('ponytail')) } })
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (e.props.hasSurvey || (await read($, isHidden))) return next(e)
    const dados = await read($, barra)
    const janelas: Janela[] = await read($, claude)
    const atual = await read($, modo)
    const det = await read($, detalhe)
    const rodando = await read($, isRodando)
    const { Box, Text, Button } = $.ui.resolve(e)
    const term = e.surface === 'terminal'
    const fino = term ? 1 : 0.3
    const trilho = term ? 'userMessageBackground' : 'promptBorder'

    const cinco = janelas.find(j => j.kind === 'five_hour')
    const sete = janelas.find(j => j.kind === 'seven_day')
    const hoje = dados?.hoje

    function Num(p: { k: string; rotulo: string; valor: string; sub: string }) {
      return (
        <Box key={p.k} flexDirection="column" flexGrow={1}>
          <Text size="caption" dimColor>{p.rotulo}</Text>
          <Text bold>{p.valor}</Text>
          <Text size="caption" dimColor>{p.sub}</Text>
        </Box>
      )
    }

    function Chip(p: { nome: string; texto: string; cor: string; pct: number | null; k: string }) {
      return (
        <Box key={p.k} flexDirection="column">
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

    const chips = (dados?.motores ?? []).map(m => {
      const total = m.cota ? `/${fmt(m.cota)}` : ''
      const unid = m.unidade === 'tokens' ? '' : ` ${m.unidade}`
      const fim = m.estado === 'off' ? ' sem login' : m.estado === 'esgotada' ? (m.volta ? ` volta ${m.volta}` : ' esgotou') : ''
      return Chip({
        k: m.id,
        nome: m.nome,
        cor: COR[m.estado],
        texto: `${m.estimado ? '~' : ''}${fmt(m.usado)}${total}${unid}${fim}`,
        pct: m.cota ? (m.usado / m.cota) * 100 : null,
      })
    })

    const pctClaude = cinco?.percentUsed ?? null
    return (
      <Box flexDirection="column" gap={term ? 0 : 1}>
        <Box flexDirection="row" alignItems="center" gap={1}>
          <Box key="titulo"><Text bold color="#007EB3">MB IA Switch</Text></Box>
          <Text size="caption" dimColor>· delegar</Text>
          {MODOS.map(m => (
            <Button
              key={`modo-${m}`}
              label={NOME_MODO[m]}
              variant={m === atual ? 'primary' : undefined}
              plain={m === atual ? undefined : true}
              onPress={() => trocarModo($, m)}
            />
          ))}
          <Box flexGrow={1} />
          <Button key="status" label="Status" plain onPress={() => mostrar($, 'Status', ['status'])} />
          <Button key="gasto" label="Gasto" plain onPress={() => mostrar($, 'Gasto', ['gasto', '--dias', '7'])} />
          <Button key="checklist" label="Checklist" plain onPress={() => mostrar($, 'Checklist', ['checklist'])} />
          <Button
            key="conselheiro"
            label="Conselheiro"
            plain
            onPress={() =>
              $.prompt.submit({
                text:
                  'Chame o subagente conselheiro para revisar o que estamos fazendo agora: mande o objetivo, ' +
                  'o que ja foi feito, os arquivos e qualquer erro, e me traga o veredito e o plano dele.',
                consent: 'Clicou em Conselheiro no painel da MB IA Switch',
              })
            }
          />
          <Button key="esconder" label="×" plain onPress={() => update($, isHidden, () => true)} />
        </Box>
        <Box backgroundColor={trilho} height={fino} width="100%" />
        <Box flexDirection="row" gap={2}>
          {Num({
            k: 'claude',
            rotulo: 'Claude (plano)',
            valor: cinco ? `5h ${Math.round(cinco.percentUsed)}%${sete ? ` · 7d ${Math.round(sete.percentUsed)}%` : ''}` : 'coordena',
            sub: pctClaude !== null && pctClaude >= 100 ? 'janela esgotada' : 'janela real do app',
          })}
          {Num({
            k: 'aux',
            rotulo: 'auxiliares hoje',
            valor: `${hoje?.estimado ? '~' : ''}${fmt(hoje?.tokens ?? 0)} tokens · ${hoje?.imagens ?? 0} img`,
            sub: `${hoje?.pedidos ?? 0} pedidos · ${hoje?.trocas ?? 0} troca(s) de reserva`,
          })}
          {Num({
            k: 'poupado',
            rotulo: 'poupado do Claude',
            valor: `~${fmt(hoje?.tokens ?? 0)} tokens`,
            sub: `estimado · custo pago US$ ${(hoje?.custo_usd ?? 0).toFixed(2).replace('.', ',')}`,
          })}
        </Box>
        <Box flexDirection="row" flexWrap="wrap" gap={2}>
          {chips}
        </Box>
        {rodando ? <Text key="rodando" size="caption" dimColor>rodando…</Text> : null}
        {det === null ? null : (
          <Box key="detalhe" flexDirection="column">
            <Box flexDirection="row" gap={1} alignItems="center">
              <Text bold>{det.titulo}</Text>
              <Box flexGrow={1} />
              <Button key="fechar" label="fechar" plain onPress={() => update($, detalhe, () => null)} />
            </Box>
            <Box mono>
              <Text size="caption">{det.texto}</Text>
            </Box>
          </Box>
        )}
      </Box>
    )
  })
}
