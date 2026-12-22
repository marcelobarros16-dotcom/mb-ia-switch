import { expect, test } from 'claude-code/testing'

const PAINEL = { plugin: 'mb-ia-switch-barra', component: 'AbovePrompt', props: {} } as const

test('o painel mostra o Claude, o seletor e os botoes no app e no terminal', async $ => {
  for (const surface of ['desktop', 'terminal'] as const) {
    const ui = await $.ui.mount({ ...PAINEL, surface })
    for (const key of ['titulo', 'claude', 'modo-auto', 'modo-max', 'status', 'gasto', 'checklist', 'conselheiro', 'esconder']) {
      expect(await ui.find({ key })).toBeDefined()
    }
    await ui.unmount()
  }
})

test('trocar o modo grava a escolha e avisa o Claude', async ($, on) => {
  const gravado: unknown[] = []
  const avisos: string[] = []
  on('store.set', (_, e) => (gravado.push(e.value), { value: undefined }))
  on('session.append', (_, e, next) => {
    const bloco = e.message.content[0]
    avisos.push(bloco && 'text' in bloco ? bloco.text : '')
    return next(e)
  })
  on('ui.toast', () => ({ value: undefined }))
  const ui = await $.ui.mount({ ...PAINEL, surface: 'desktop' })
  await ui.press({ key: 'modo-max' })
  await ui.press({ key: 'modo-off' })
  expect(gravado).toEqual(['max', 'off'])
  expect(avisos[0]).toContain('modo maximo')
  expect(avisos[1]).toContain('modo off')
  await ui.unmount()
})

test('o x esconde o painel', async $ => {
  const ui = await $.ui.mount({ ...PAINEL, surface: 'desktop' })
  await ui.press({ key: 'esconder' })
  expect(await ui.find({ key: 'claude' })).toBeUndefined()
  await ui.unmount()
})
