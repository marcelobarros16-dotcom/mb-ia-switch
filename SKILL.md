---
name: mb-ia-switch
description: MB IA Switch. O Claude é o carro que puxa e as outras IAs que a pessoa já tem (assinaturas como Gemini/Google AI Pro, ChatGPT, contas grátis como OpenRouter, NVIDIA NIM, Pollinations, Cloudflare, Ollama local) são motores auxiliares. O Claude coordena (prompt com o contexto do cofre, confere, aplica) e delega a execução de imagem, vídeo e texto em volume para poupar a própria cota. Use quando o usuário chamar /mb-ia-switch ou pedir para "mandar para outra IA".
disable-model-invocation: true
---

# MB IA Switch

O Claude Code continua falando com a Anthropic normalmente. A skill **não troca o modelo** do Claude: ela manda tarefas prontas para outras IAs, pela CLI ou API oficial de cada uma e com o login da própria pessoa, e traz o resultado de volta. O Claude coordena e só executa quando todos os motores auxiliares acabaram.

Script: `python ~/.claude/skills/mb-ia-switch/scripts/mbiaswitch.py` (só Python padrão). Abaixo, `mbia` = esse comando.

## 0. Primeira vez: checklist passo a passo

Comece **sempre** por `mbia checklist`. Ele mostra 7 passos (`[x]` feito, `[ ]` falta) e o PRÓXIMO PASSO.

**Regras do checklist:**
- Faça **um passo por vez**.
- Só vá para o seguinte quando `mbia checklist` mostrar o atual como `[x]`. Rode o checklist de novo depois de cada passo.
- Abra cada passo com uma linha: "Passo N de 7: …".
- Se tudo já estiver `[x]`, pule para a seção 1.

**Passo 1. Cofre de notas.** Pergunte com a ferramenta de perguntas (AskUserQuestion), com 3 opções. No campo da pergunta, escreva embaixo: "Recomendado: Obsidian".
- **"Obsidian (Recomendado)":** grátis, guarda tudo em arquivos no PC e sincroniza pela nuvem.
- **"Já uso outro app de notas em Markdown":** Logseq, Notion exportado ou uma pasta de notas.
- **"Não tenho nenhum":** recomende o Obsidian.

Obsidian e não instalado: diga que vai instalar e espere o OK. Depois rode `winget install -e --id Obsidian.Obsidian` (Windows) ou `brew install --cask obsidian` (Mac); sem nenhum dos dois, use https://obsidian.md/download.

Outro app: peça a pasta das notas e vá ao passo 3 (`mbia config --cofre "<pasta>"`).

**Passo 2. Nuvem (Google Drive).** O checklist lista as nuvens achadas no PC.
- **Achou o Google Drive:** siga para o passo 3.
- **Não achou:** recomende o "Google Drive para computador". Com o OK, rode `winget install -e --id Google.GoogleDrive` ou passe o link https://www.google.com/drive/download/.
- **O login no Google é a pessoa que faz.** O Claude nunca digita senha.
- **Prefere OneDrive ou Dropbox:** vale do mesmo jeito.
- Espere a pessoa dizer que entrou e rode o checklist.

**Passo 3. Pasta do cofre na nuvem.**
1. Pergunte o nome da pessoa.
2. **Peça licença:** "Posso criar a pasta `Obsidian <Nome>` dentro do seu Google Drive (`<pasta achada>`)? Tudo da skill vai ficar lá."
3. Com o sim, rode `mbia cofre-novo --nuvem "<pasta do Drive>" --nome "<Nome>"`. O comando cria a pasta com o índice e as pastas Diario, Projetos, Claude e Templates, e configura a skill. Se a pasta já existir, nada é apagado.
4. Peça para abrir o Obsidian → "Abrir pasta como cofre" → essa pasta.

**Passo 4. Perfil de IAs.** Pergunte numa mensagem só:
- quais assinaturas de IA paga (Google AI Pro/Gemini, ChatGPT Plus/Pro, Claude, Copilot, Midjourney);
- quais contas grátis tem ou topa criar (OpenRouter, NVIDIA NIM, Cloudflare, AI Studio);
- se quer IA no PC (Ollama) e se tem placa NVIDIA.

Converta as respostas em ids do catálogo (`docs/catalogo.md`). Diga quais assinaturas **não** têm CLI/API e ficam só no uso manual. Rode `mbia perfil --tenho <ids> --assinaturas "<planos, sem chave>"`. Sem chave no perfil.

**Passo 5. Pelo menos um motor pronto.** Para cada motor `nao` no `mbia status`, mostre o passo a passo de `docs/chaves.md`. A pessoa faz o login e cola a chave; o Claude nunca vê a chave. A Pollinations funciona sem conta, então já conta como pronta.

**Passo 6. Conselheiro.** Rode `mbia instalar-agentes`: o subagente `conselheiro` (Opus, no lugar do Advisor) vai para `~/.claude/agents/`. Avise que ele aparece na próxima conversa.

**Passo 7. Teste.** Gere uma imagem grátis com `mbia imagem --ia auto --prompt "friendly robot mascot waving, clean background" --titulo "teste"`. Mande a imagem para a pessoa.

**Fim.** Quando o checklist der "Tudo pronto", ofereça a barra de uso (opcional, seção 5) e resuma em 3 linhas o que ficou configurado.

## 1. Quando delegar

Delegue execução que outra IA faz bem: imagem (bonequinho, arte de stories), rascunho de vídeo, texto em volume (variações de legenda, descrições de produto, rascunho de página), tradução, resumo de documento longo **sem dado sensível**.

Não delegue: decisão, código do sistema do usuário, nada com senha, dado de cliente ou dinheiro, nem tarefa curta em que escrever o prompt custa mais que fazer.

## 2. Cofre como memória compartilhada

1. Procure no cofre as notas do assunto (marca, cores, público, decisões) e o `Claude/MB IA Switch/Registro.md` (o que já foi gerado e o que deu certo).
2. Escreva um **pacote de contexto** curto (10 a 30 linhas) num arquivo temporário: só o que a outra IA precisa para não perguntar nada. Sem nome de cliente, documento, telefone, valor nem senha.
3. Escreva o prompt final. Texto: o script manda o contexto junto. Imagem: o gerador só recebe o prompt, então ponha nele o que importa (cores em hex, estilo, formato), em inglês, até ~60 palavras.

## 3. Rodar

Diga numa linha: tipo de tarefa, motor que vai tentar primeiro (ordem do perfil) e custo. Pago: **espere o OK** e só então use `--pago-ok`.

```
mbia texto  --ia auto --prompt-arquivo <p.md> --contexto-arquivo <c.md> --titulo "legendas natal"
mbia imagem --ia auto --prompt-arquivo <p.txt> --contexto-arquivo <c.md> --largura 1080 --altura 1920 --titulo "boneco stories"
mbia video  --prompt-arquivo <p.txt> --titulo "reels"
```

- `--ia auto` segue o perfil, em camadas: assinatura que a pessoa já paga → grátis → local → pago (pago só com `--pago-ok`).
- **Reservas (v0.3):** se a IA falha, a fila decide pelo tipo de falha:
  - **limite curto** (por minuto, até 60 s): espera e tenta de novo na mesma IA;
  - **cota esgotada** (ou limite longo): a IA fica em **pausa até a cota voltar** (Retry-After da IA ou fim do período) e a próxima assume;
  - **fora do ar** (timeout, 5xx): tenta 1 vez de novo e depois passa, sem marcar esgotada;
  - **erro do pedido** (prompt recusado): **para**, porque a próxima erraria igual. Ajuste o prompt.
- `--ia <id>` começa por aquela IA e, se ela falhar, segue as reservas. `--sem-reservas` usa só ela.
- `--cenario`: `texto`, `texto-longo` (escolhido sozinho quando o pedido passa de ~30 mil tokens; pula IA de contexto pequeno), `volume` (muito pedido simples: gasta primeiro o local/grátis e poupa a assinatura) ou uma cadeia do perfil (`"cadeias"`).
- `mbia gasto` mostra o uso por IA e por dia e grava `Uso por IA.md` no cofre. O `Registro.md` mostra a troca, ex.: `codex (reserva: agy esgotou)`.
- Se todos esgotarem, o script avisa e **o Claude executa** (último recurso).
- O script bloqueia CPF, CNPJ, cartão, R$, senha e chave. Se bloquear, tire o dado; nunca contorne.
- Saída em `<cofre>/Claude/MB IA Switch/saidas/AAAA-MM-DD/` (resultado + `.prompt.md`), linha no `Registro.md` e o uso em `uso.json` (alimenta a barra).

## 4. Conferir e aplicar

1. Abra o resultado e confira contra o pedido. Ruim: ajuste o prompt e rode de novo (até 3 vezes; depois mostre o melhor e pergunte).
2. Mostre ao usuário (imagem: mande o arquivo).
3. Aplicar (editar, subir, postar, publicar) **só com o OK dele**, cada vez.
4. Registre no Diário: o que foi delegado, para qual motor, o resultado.

## 5. Barra de uso

`mbia barra` atualiza `~/.mb-ia-switch/barra.json` e imprime uma linha por motor: **verde** em uso, **azul** próximo da fila, **vermelho** esgotado, cinza sem login; `~` = estimado.
- No app Claude: o mod `mod/mb-ia-switch-barra` mostra isso numa faixa fina acima da caixa de texto, com o Claude em % real da janela de 5 h e 7 dias (o plano não informa tokens). Instalar só com o OK da pessoa (README, seção "Barra").
- No terminal: `statusLine` com `mbia barra --statusline`.

## Conselheiro (no lugar do Advisor da Anthropic)

O Advisor do Claude Code foi descontinuado: nas assinaturas, ele desliga em 05/01/2027. A skill traz o próprio conselheiro, o subagente `agents/conselheiro.md` (**Opus, só leitura**: Read, Glob e Grep). Ele dá um veredito, um plano curto e o que conferir, em 400 a 700 tokens.

- **Quando chamar** (no máximo 2 ou 3 vezes por tarefa, porque é Opus):
  1. antes de escolher a abordagem;
  2. quando o mesmo erro se repete;
  3. antes de dizer que terminou uma mudança importante.
- **O que mandar:** o objetivo, o que já foi feito, os caminhos dos arquivos e o erro. Ele só lê, não altera nada.
- **Instalação:** `instalar-ambiente.ps1` copia o subagente para `~/.claude/agents/` (cria se faltar, atualiza se a fonte for mais nova). Também dá para copiar à mão.
- **Combina com:**
  - `"model": "opusplan"`: o Opus planeja e o Sonnet executa;
  - o subagente `busca-haiku`, para buscas.
  
  Os dois são configurados pelo instalador (item 14 da lista padrão), não por esta skill.
- **Testado em 22/12:** numa sessão Sonnet, o conselheiro rodou no Opus. Ele apontou uma falha real na fila (a espera não tinha teto total), e a correção entrou na 0.3.1.

## Regras (não negociáveis)

- **Custo antes:** diga o custo antes de usar; motor pago só com OK explícito na conversa.
- **Nada sensível sai:** senha, token, dado de cliente, valor financeiro e conteúdo interno de clientes nunca vão para IA auxiliar.
- **Chaves:** só no gerenciador de senhas e em variável de ambiente do usuário. Nunca em arquivo, cofre, Drive, chat ou linha de comando. O Claude nunca pede, lê, mostra ou grava chave.
- **Uso legítimo:** assinatura só pela CLI/app oficial com o login da própria pessoa; nada de proxy, extrair token do navegador ou compartilhar conta.
- **Não criar conta, não fazer login e não publicar** pela pessoa. Explique o passo a passo e espere.
- Limites mudam: se um motor falhar, diga qual e siga para o próximo.
