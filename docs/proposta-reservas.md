# Lista de reservas (v0.3): IMPLEMENTADA em 22/12/2026

> Tudo abaixo está no `mbiaswitch.py` desde a 0.3.0. Foi testado com um servidor falso (23/23) e com uma imagem real. Como usar: `docs/catalogo.md` (Cadeias de reserva) e o README (Uso). A proposta original segue abaixo, como registro.

Origem: pesquisa sobre troca de modelo quando a cota acaba (Claude Code Router, OmniRoute), usada só como referência.
Inspiração (só a ideia, nenhum código copiado; conferir licenças antes de qualquer reaproveitamento):
- Claude Code Router (musistudio): lista `fallback` por cenário.
- OmniRoute (diegosouzapw): cadeia assinatura → API → baratos → grátis.

## O que a v0.2 já faz
- Com `--ia auto`, monta a fila pelo perfil (assinatura → grátis → PC → pago só com `--pago-ok`).
- Erro 402/429 ou texto de cota/limite vira "esgotou". A skill grava o evento, passa para a próxima, e a barra mostra a IA em vermelho.
- Erro comum passa para a próxima no modo auto.
- Se todas falharem, avisa que o Claude executa.

## O que entraria na v0.3
1. **Reserva também quando a IA foi escolhida.**
   - Hoje, `--ia agy` que esgota termina com erro.
   - Proposta: `--ia agy --reservas` (ou o padrão do perfil) tenta a IA escolhida primeiro e depois o resto da fila.
2. **Cadeias por cenário no perfil**, como no CCR, opcionais. Exemplo:
   ```json
   "cadeias": {
     "texto":       ["agy", "codex", "gemini-api", "nvidia-nim", "openrouter", "ollama"],
     "texto-longo": ["agy", "gemini-api", "ollama"],
     "imagem":      ["cloudflare", "pollinations"]
   }
   ```
   - Uso: `mbia texto --cenario texto-longo`. Sem cadeia, vale a ordem atual.
3. **Pausa até a cota voltar.**
   - Ler "Retry after Ns" ou o horário de reset quando a IA informar.
   - Senão, usar o período do catálogo (5h para agy, dia para as grátis).
   - Até lá, a IA fica fora da fila e a barra mostra a hora em que volta.
4. **Separar o tipo de falha:**
   - **Limite ou cota:** pausa (item 3) e vai para a próxima.
   - **Fora do ar** (timeout, 5xx, conexão): 1 nova tentativa curta, depois a próxima, sem marcar esgotada.
   - **Erro do pedido** (prompt bloqueado, parâmetro inválido): para sem trocar de IA, porque a próxima erraria igual.
5. **Registro mostra a troca**, por exemplo "agy → esgotou → codex". Assim o usuário vê qual reserva trabalhou.

## Regras que não mudam
- Custo mostrado antes de qualquer gasto. IA paga **nunca** entra como reserva sem `--pago-ok`.
- O bloqueio de dados sensíveis roda **antes** da primeira IA. A troca não reenvia nada que tenha sido bloqueado.
- Chave só em variável de ambiente (vinda do KeePass), nunca no perfil, no cofre ou no chat.
- Reserva de dado sensível não muda de destino: as grátis que treinam com os dados continuam no fim da fila. Uma opção `"privado": true` no perfil tiraria essas IAs da fila em tarefas marcadas.

## Fora do escopo
- **Trocar o modelo do próprio Claude Code.** Exigiria mexer em `ANTHROPIC_BASE_URL`, o que conflita com Router, OmniRoute, CC Switch e free-claude-code e pode ferir os termos da assinatura.
- Alternativa nativa: "uso extra" em claude.ai/settings/usage.

## Tamanho
- Cerca de 80–120 linhas no `mbiaswitch.py`, mais testes: cota simulada, 5xx simulado, erro de pedido e cadeia por cenário.
- A barra (mod) precisa só mostrar o estado "volta às HH:MM".
