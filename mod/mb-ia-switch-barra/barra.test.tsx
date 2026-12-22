import { expect, test } from 'claude-code/testing'

const BARRA = { plugin: 'mb-ia-switch-barra', component: 'AbovePrompt', props: {} } as const

test('a faixa mostra o Claude no app e no terminal', async $ => {
  for (const surface of ['desktop', 'terminal'] as const) {
    const ui = await $.ui.mount({ ...BARRA, surface })
    expect(await ui.find({ key: 'claude' })).toBeDefined()
    await ui.unmount()
  }
})

test('o x esconde a faixa', async $ => {
  const ui = await $.ui.mount({ ...BARRA, surface: 'desktop' })
  await ui.press({ key: 'esconder' })
  expect(await ui.find({ key: 'claude' })).toBeUndefined()
  await ui.unmount()
})
