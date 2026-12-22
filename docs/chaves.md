# Chaves e logins (quem faz é você, não o Claude)

Regra: a chave fica **no gerenciador de senhas** (ex.: KeePassXC) e, no PC, numa **variável de ambiente do usuário**. Nunca em arquivo de texto, no cofre de notas, no Drive, no chat nem no histórico do terminal.

## Antigravity CLI (texto, usa o plano Google; recomendado)

1. Instalar (PowerShell; instalador oficial do Google, confere o checksum):
   ```powershell
   irm https://antigravity.google/cli/install.ps1 | iex
   ```
2. Abrir um terminal novo e entrar com a conta Google que tem o **Google AI Pro**:
   ```powershell
   agy login
   ```
   Abre o navegador; você escolhe a conta e autoriza. A credencial fica no cofre do Windows (keyring), não em arquivo.
3. Rodar `agy` uma vez no modo normal (aceitar os termos), sair com `/quit`.
4. Conferir: `agy login --status` e `agy usage`.

## Codex CLI (texto, usa o plano ChatGPT Plus/Pro)

1. Instalar (pacote oficial da OpenAI, precisa do Node):
   ```powershell
   npm install -g @openai/codex
   ```
2. Entrar com a conta do ChatGPT (abre o navegador; escolha "Sign in with ChatGPT"):
   ```powershell
   codex login
   ```
3. Conferir: `codex login status`. O uso sai da cota do plano (a mesma do Codex no app). O plano **não** dá chave de API.

## Variável de ambiente sem deixar rastro

Copie a chave do KeePass (Ctrl+C) e rode no PowerShell. A chave é lida da área de transferência e não aparece na tela nem no histórico:

```powershell
[Environment]::SetEnvironmentVariable('NOME_DA_VARIAVEL', (Get-Clipboard).Trim(), 'User'); Set-Clipboard -Value ' '
```

Troque `NOME_DA_VARIAVEL` por uma destas e feche/abra o terminal (e o Claude Code) depois:

| Variável | Onde gerar (você, logado) | Custo |
|---|---|---|
| `OPENROUTER_API_KEY` | https://openrouter.ai/settings/keys | grátis nos modelos `:free` |
| `GEMINI_API_KEY` | https://aistudio.google.com/apikey | texto grátis no nível free; imagem paga |
| `NVIDIA_API_KEY` | https://build.nvidia.com → escolher um modelo → "Get API Key" (começa com `nvapi-`) | grátis para teste/desenvolvimento |
| `CLOUDFLARE_ACCOUNT_ID` | painel Cloudflare → Workers AI (não é segredo) | — |
| `CLOUDFLARE_API_TOKEN` | Cloudflare → My Profile → API Tokens → modelo "Workers AI" | grátis até 10.000 neurons/dia |
| `POLLINATIONS_TOKEN` (opcional) | https://enter.pollinations.ai | grátis com mais cota |

Para apagar: `[Environment]::SetEnvironmentVariable('NOME_DA_VARIAVEL', $null, 'User')`.

## Ollama (local, sem chave)

`winget install Ollama.Ollama` e depois `ollama pull llama3.2`. Sem placa de vídeo boa fica lento.
