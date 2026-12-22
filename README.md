# MB IA Switch

Skill para o **Claude Code**. O Claude é o carro que puxa; as outras IAs que você já tem são **motores auxiliares** que ajudam a tracionar para o Claude gastar menos.

O Claude continua sendo o cérebro: escreve o prompt com o contexto do seu cofre de notas, manda a execução (imagem, vídeo, texto em volume, rascunho de site) para a primeira IA livre da sua lista, recebe o resultado, confere e aplica com o seu OK. Quando todas as auxiliares acabam, o Claude executa.

![Barra de uso](mod/previa-barra.png)

## O que ela não faz

Não troca o modelo por trás do Claude Code. O Claude Code continua falando com a Anthropic normalmente; a MB IA Switch só chama outras IAs pela CLI ou API oficial de cada uma, com o **seu** login. Não há proxy, a assinatura do Claude não passa por terceiros e nenhuma assinatura é usada fora do app/CLI oficial dela.

## Instalar

```powershell
git clone https://github.com/marcelobarros16-dotcom/mb-ia-switch "$env:USERPROFILE\.claude\skills\mb-ia-switch"
python "$env:USERPROFILE\.claude\skills\mb-ia-switch\scripts\mbiaswitch.py" status
```

Precisa só do Python 3.9+ (nenhum pacote). No Claude Code, chame `/mb-ia-switch` (a skill é manual: `disable-model-invocation: true`).

Na primeira vez, a skill faz um **checklist passo a passo**. `mbia checklist` mostra o que falta, e cada passo só começa quando o anterior está concluído:
1. **Cofre de notas:** 3 opções; o recomendado é o Obsidian, que ela instala com o seu OK.
2. **Nuvem:** procura o Google Drive no PC. Se não houver, ajuda a instalar. O login é você quem faz.
3. **Pasta `Obsidian <Seu Nome>` dentro do Drive:** ela pede licença antes de criar. Tudo da skill fica lá.
4. **Perfil de IAs:** quais assinaturas e contas você tem. Só nomes, nunca chave.
5. **Login ou chave de pelo menos uma IA auxiliar** ([docs/chaves.md](docs/chaves.md)). A Pollinations já funciona sem conta.
6. **Conselheiro** (subagente Opus, no lugar do Advisor), instalado em `~/.claude/agents`.
7. **Teste:** uma imagem grátis.

## Motores

| Tipo | id | Como entra | Custo |
|---|---|---|---|
| texto | `agy` (Antigravity CLI) | login Google | cota do plano Google (Free ou **AI Pro**) |
| texto | `codex` (Codex CLI) | login ChatGPT | cota do plano ChatGPT Plus/Pro |
| texto | `gemini-api` | `GEMINI_API_KEY` | nível free do AI Studio |
| texto | `nvidia-nim` | `NVIDIA_API_KEY` | grátis para teste |
| texto | `openrouter` | `OPENROUTER_API_KEY` | modelos `:free` (50/dia) |
| texto | `ollama` | local | grátis |
| imagem | `cloudflare` | conta grátis + token | ~230 imagens/dia grátis |
| imagem | `pollinations` | sem conta | grátis, 1 a cada 45 s, com marca d'água |
| imagem | `gemini-imagem` | chave com faturamento | **pago**, só com `--pago-ok` |
| vídeo | manual | pacote de prompt para Gemini app/Flow, ChatGPT ou Kling | cota do app |

Qualquer serviço compatível com a API da OpenAI ou qualquer CLI entra no perfil sem mudar o código. Assinaturas que **não** dão acesso automático (Claude Pro/Max como API, Copilot, Midjourney, imagem/vídeo do Gemini e do ChatGPT) ficam como uso manual. Comparativo, gráfico e fontes: [docs/catalogo.md](docs/catalogo.md).

> **Gemini CLI e Google AI Pro:** desde 18/06/2026 o Gemini CLI não aceita mais login pessoal. A assinatura vale no **Antigravity CLI** (`agy`).

## Uso

```powershell
python mbiaswitch.py status
python mbiaswitch.py perfil --tenho agy,codex,openrouter,cloudflare,pollinations --assinaturas "Google AI Pro, ChatGPT Plus"
python mbiaswitch.py texto  --ia auto --prompt-arquivo pedido.md --contexto-arquivo contexto.md --titulo "legendas"
python mbiaswitch.py imagem --ia auto --prompt "cute chibi mascot..." --largura 1080 --altura 1920 --titulo "boneco stories"
python mbiaswitch.py video  --prompt-arquivo cena.txt --titulo "reels"
python mbiaswitch.py barra
```

`--ia auto` segue o perfil, em camadas: assinatura que a pessoa já paga → grátis → local → pago (pago só com `--pago-ok`).
- **Reservas (v0.3):** se a IA falha, a fila decide pelo tipo de falha:
  - **limite curto** (por minuto, até 60 s): espera e tenta de novo na mesma IA;
  - **cota esgotada** (ou limite longo): a IA fica em **pausa até a cota voltar** (Retry-After da IA ou fim do período) e a próxima assume;
  - **fora do ar** (timeout, 5xx): tenta 1 vez de novo e depois passa, sem marcar esgotada;
  - **erro do pedido** (prompt recusado): **para**, porque a próxima erraria igual. Ajuste o prompt.
- `--ia <id>` começa por aquela IA e, se ela falhar, segue as reservas. `--sem-reservas` usa só ela.
- `--cenario`: `texto`, `texto-longo` (escolhido sozinho quando o pedido passa de ~30 mil tokens; pula IA de contexto pequeno), `volume` (muito pedido simples: gasta primeiro o local/grátis e poupa a assinatura) ou uma cadeia do perfil (`"cadeias"`).
- `mbia gasto` mostra o uso por IA e por dia e grava `Uso por IA.md` no cofre. O `Registro.md` mostra a troca, ex.: `codex (reserva: agy esgotou)`.

 Saída em `<cofre>/Claude/MB IA Switch/saidas/AAAA-MM-DD/`, registro em `Registro.md` e uso em `uso.json`.

## Painel de uso (acima da caixa de texto)

![Painel](mod/previa-painel.png)

- **Seletor "delegar":** diz ao Claude quanto ele passa para as IAs auxiliares, e a escolha fica salva.
  - **off:** o Claude faz tudo;
  - **leve:** só imagem e vídeo;
  - **auto:** imagem, vídeo e texto em volume;
  - **máx:** toda execução que não for decisão, código ou dado sensível.
- **Botões:**
  - **Status**, **Gasto** e **Checklist** rodam o script e mostram o resultado no próprio painel, sem gastar o Claude;
  - **Conselheiro** pede ao Claude para chamar o subagente Opus;
  - **×** esconde o painel.
- **Números:**
  - o Claude em % real das janelas de 5 h e 7 dias (o plano não informa tokens);
  - o que as auxiliares fizeram hoje (tokens, imagens, pedidos, trocas de reserva);
  - quanto foi poupado do Claude (estimado) e o custo pago.
- **Uma entrada por IA:** **verde** em uso, **azul** a próxima, **vermelho** esgotada (com a hora em que volta), cinza sem login; `~` quer dizer estimado.

Ideia do painel inspirada no do [ponytail](https://github.com/DietrichGebert/ponytail) (MIT), escrito do zero.

- **Instalar o painel** (vale em toda conversa). No terminal:
  ```
  claude plugin install mb-ia-switch-barra --marketplace marcelobarros16-dotcom/mb-ia-switch
  ```
  Ou dentro do Claude Code: `/plugin install mb-ia-switch-barra --marketplace marcelobarros16-dotcom/mb-ia-switch`. No app desktop: **+** ao lado da caixa → Plugins → Add marketplace `marcelobarros16-dotcom/mb-ia-switch` → Add plugin.
- **Terminal:** no `~/.claude/settings.json`:
  ```json
  "statusLine": { "type": "command", "command": "python C:/Users/<voce>/.claude/skills/mb-ia-switch/scripts/mbiaswitch.py barra --statusline" }
  ```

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

## Segurança

- Mostra o custo antes; motor pago só com `--pago-ok` depois do seu OK.
- Bloqueia o envio de texto com CPF, CNPJ, número de cartão/conta, valor em R$, senha ou chave de API.
- Chaves só em variável de ambiente, lidas na hora. O script nunca grava, mostra ou loga chave. `~/.mb-ia-switch/config.json` guarda só a pasta do cofre; o perfil guarda só nomes.
- CLIs (`agy`, `codex`) rodam numa pasta vazia temporária, com o Codex em modo só leitura: não mexem nos seus arquivos.
- Não cria conta, não faz login e não publica nada por você.

## Por que script local e não Docker

- Os logins do Antigravity e do Codex ficam no cofre de credenciais do Windows; dentro de um container eles não existem e você teria que logar de novo lá dentro.
- Docker Desktop no Windows pesa (WSL2, ~2 GB de RAM) e precisa ser instalado em cada PC; o Python já está lá.
- O script só chama APIs e grava arquivos no cofre: não há serviço rodando nem porta aberta para isolar.
- Docker vale a pena só para modelos locais pesados (Ollama com GPU, ComfyUI/Wan para vídeo). Aí rode o Ollama no Docker e a skill continua igual (`localhost:11434`).

## Referências e créditos

Ideias de projetos que fazem algo diferente (trocam o modelo por trás do Claude Code via proxy). **Nenhum código foi copiado.**

- **free-claude-code**, de Alishahryar1: https://github.com/Alishahryar1/free-claude-code (AGPL-3.0). Inspiração para usar as cotas grátis de outras IAs.
- **Claude Code Router**, de musistudio: https://github.com/musistudio/claude-code-router (MIT). Inspiração para as cadeias de reserva por cenário (texto, texto longo, volume) e para escolher a IA pelo tamanho do pedido.
- **OmniRoute**, de diegosouzapw: https://github.com/diegosouzapw/OmniRoute. Inspiração para a cadeia em camadas (assinatura → grátis → pago), a pausa até a cota renovar e o uso por provedor e por dia. Usar só o repositório oficial: há muitos clones com o mesmo nome.

## Licença

MIT. Ver [LICENSE](LICENSE). Autor: Marcelo Barros.
