# Catálogo de motores auxiliares (conferido em 22/12/2026)

Limites e preços mudam sempre. Antes de contar com um número, confira a fonte no fim da página.

## Assinatura → motor (o que dá para usar de forma legítima)

| A pessoa tem | Motor (id) | Como entra | Dá acesso automático? |
|---|---|---|---|
| **Google AI Pro / Ultra / Plus** ou conta Google grátis | `agy` (Antigravity CLI) | instalar o `agy` e `agy login` com a conta | **Sim, texto**, na cota do plano (Pro: renova a cada 5 h). Imagem (Nano Banana) e vídeo (Veo) **só no app Gemini/Flow, manual** |
| Google AI Pro, pela chave do AI Studio | `gemini-api` | chave em `GEMINI_API_KEY` | Texto grátis no nível free, **mas não usa a assinatura**; imagem/vídeo pela API são pagos |
| **ChatGPT Plus / Pro / Business** | `codex` (Codex CLI) | instalar o Codex CLI e `codex login` com a conta ChatGPT | **Sim, texto**, na cota do plano (compartilhada com o Codex). **O plano não inclui a API da OpenAI**; imagem e Sora só no app |
| Conta de desenvolvedor **NVIDIA** | `nvidia-nim` | chave `nvapi-...` em `NVIDIA_API_KEY` | Sim, texto (modelos abertos), grátis para teste/desenvolvimento, ~40 pedidos/min; não é para produção |
| Conta **OpenRouter** | `openrouter` | chave em `OPENROUTER_API_KEY` | Sim, texto, modelos `:free` (50/dia; 1.000/dia com US$ 10 comprados) |
| Conta **Cloudflare** grátis | `cloudflare` | `CLOUDFLARE_ACCOUNT_ID` + `CLOUDFLARE_API_TOKEN` | Sim, imagem FLUX, ~230/dia grátis |
| Nenhuma | `pollinations` | nada | Sim, imagem, 1 a cada 45 s, ~576x1024, **com marca d'água** |
| PC com placa NVIDIA | `ollama` | instalar o Ollama | Sim, texto, ilimitado, privado |
| **Claude Pro / Max** | (coordenador) | é o próprio Claude Code | A assinatura **não vira chave de API**; o Claude é o último recurso para executar |
| Microsoft Copilot Pro, Midjourney | — | — | **Não**: sem API para o plano pessoal; só manual |
| Kling | — | site | Créditos grátis diários (~6 vídeos de 5 s, 720p, marca d'água); manual |

Motor novo compatível com a API da OpenAI (Groq, Together, DeepSeek, um servidor local etc.): acrescente no perfil com `"acesso": "openai"`, `base_url`, `chave_env` e `modelo`. CLI nova: `"acesso": "cli"` e `"comando": ["programa", "...", "{prompt}"]`.

> **O Gemini CLI com a conta Google usa o Google AI Pro?** Não mais. Desde 18/06/2026 o Gemini CLI não aceita login pessoal (Free nem AI Pro); o acesso foi para o **Antigravity CLI** (`agy`), que roda na cota do plano sem custo extra.

## Ordem padrão (o perfil de cada pessoa pode mudar)

1. O que a pessoa **já paga** (`agy`, `codex`).
2. Cotas **grátis** (`gemini-api`, `nvidia-nim`, `openrouter`; imagem: `cloudflare`, `pollinations`).
3. **Local** (`ollama`).
4. **Pago por uso** (`gemini-imagem`), só com OK.
5. **Claude** executa por último.

## Cadeias de reserva por cenário (v0.3, opcional)

Sem nada no perfil, a ordem é a `prioridade` dos motores, e cada motor tem uma camada: assinatura, grátis, local ou pago. No cenário `volume`, a ordem vira local → grátis → assinatura, para poupar a cota do plano. Para controlar a ordem, ponha no bloco JSON do `Perfil de IAs.md`:

```json
"cadeias": {
  "texto":       ["agy", "codex", "gemini-api", "nvidia-nim", "openrouter", "ollama"],
  "texto-longo": ["agy", "gemini-api", "codex"],
  "volume":      ["ollama", "openrouter", "nvidia-nim", "gemini-api", "agy"],
  "imagem":      ["cloudflare", "pollinations"]
},
"longo_acima": 30000
```

- Acima de `longo_acima` tokens (estimados), o script usa a cadeia `texto-longo`. Ele também pula o motor cujo `contexto` não comporta o pedido. Valores do catálogo, conservadores: agy e Gemini API 1M; Codex 200k; NVIDIA 128k; OpenRouter :free 32k; Ollama 8k.
- O motor pago continua fora da fila sem `--pago-ok`, mesmo que esteja na cadeia.
- Uma cadeia com outro nome (ex.: `"legendas"`) vale com `--cenario legendas`.

## Qual é melhor para cada tipo

- **Texto:** Antigravity CLI com o Google AI Pro, ou Codex CLI com o ChatGPT. Reserva: NVIDIA NIM / OpenRouter; offline: Ollama.
- **Imagem:** qualidade → Nano Banana no Gemini app (manual, cota do AI Pro). Automático e grátis → Cloudflare FLUX; Pollinations só para rascunho.
- **Vídeo:** Veo no Gemini app/Flow (AI Pro). Reserva: Sora no ChatGPT (se tiver), Kling grátis.

![Comparativo](comparativo.svg)

Notas de 0 a 5 dadas pelo Claude com base nos dados acima (qualidade e cota grátis por tipo; "automático" = o script chama sem a pessoa colar nada).

## Fontes

- Antigravity, planos e cotas: https://antigravity.google/docs/plans/ · CLI: https://antigravity.google/docs/cli/reference/ · headless: https://antigravity.google/docs/cli/headless/
- Gemini CLI (mudança de 18/06/2026): https://github.com/google-gemini/gemini-cli
- Gemini API, limites: https://ai.google.dev/gemini-api/docs/rate-limits
- Codex com o plano ChatGPT: https://help.openai.com/articles/11369540
- NVIDIA NIM (limites por modelo, sem créditos; ~40 RPM relatado): https://forums.developer.nvidia.com/t/is-nim-free/369368
- OpenRouter, limites: https://openrouter.ai/docs/api/reference/limits
- Cloudflare Workers AI, preços (14/12/2026): https://developers.cloudflare.com/workers-ai/platform/pricing/
- Pollinations: resposta do próprio serviço no teste de 22/12/2026
- Vídeo grátis (blog, números aproximados): https://scrimba.com/articles/free-ai-video-generators-2026/
