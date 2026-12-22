# Onboarding: cofre de notas na nuvem

> O jeito mais fácil é rodar `/mb-ia-switch` no Claude Code: a skill faz este passo a passo com você, em ordem (`mbia checklist`). Esta página é para quem prefere fazer à mão.

A MB IA Switch usa um cofre de notas como **memória compartilhada**: o Claude lê dali o contexto antes de delegar e grava ali o que as outras IAs devolveram. Se o cofre ficar numa pasta na nuvem, vale em qualquer PC.

## 1. Já tem cofre?

- **Obsidian, Logseq ou qualquer pasta de notas em Markdown:** basta dizer a pasta.
  `python ~/.claude/skills/mb-ia-switch/scripts/mbiaswitch.py config --cofre "<pasta do cofre>"`
- **Não tem:** siga os passos abaixo (10 minutos).

## 2. Escolher a nuvem

| Nuvem | App para o PC | Pasta típica no Windows |
|---|---|---|
| Google Drive | "Google Drive para computador" (https://www.google.com/drive/download/) | `G:\Meu Drive\` |
| OneDrive | já vem no Windows | `C:\Users\<você>\OneDrive\` |
| Dropbox | https://www.dropbox.com/install | `C:\Users\<você>\Dropbox\` |
| Outra (iCloud, Nextcloud, pasta de rede) | o app dela | a pasta sincronizada |

Instale e faça login no app **você mesmo** (o Claude não faz login por você). Confirme que a pasta aparece no Explorador de Arquivos.

## 3. Criar o cofre no Obsidian

1. Baixe o Obsidian (grátis): https://obsidian.md/download
2. Abra → **Create new vault** → nome (ex.: `Cofre <Seu Nome>`) → local: **dentro da pasta da nuvem** (ex.: `G:\Meu Drive\`).
3. Crie as pastas: `Diario`, `Empresas` (ou `Projetos`), `Claude`.
4. Crie a nota `00 - INDICE (Claude le primeiro).md` com 5 a 10 linhas: quem você é, suas empresas/projetos, como gosta das respostas.
5. Rode o `config` acima com a pasta do cofre.

## 4. Dica: Claude lendo o cofre em toda sessão

No `~/.claude/CLAUDE.md` acrescente:

```
Meu cofre de notas fica em <pasta>. Antes de cada tarefa leia "00 - INDICE (Claude le primeiro).md"
e as notas do assunto. Ao terminar, registre um resumo em Diario/AAAA-MM-DD.md.
Nunca grave senha, token ou chave no cofre.
```

## 5. Não guarde no cofre

Senha, token, chave de API, dado de cartão ou banco. O cofre sincroniza com a nuvem em texto puro. Use um gerenciador de senhas criptografado (KeePassXC, Bitwarden, 1Password).
