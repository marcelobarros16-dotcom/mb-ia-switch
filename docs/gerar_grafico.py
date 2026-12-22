"""Gera docs/comparativo.svg (notas 0 a 5 por IA e tipo de tarefa). Edite LINHAS e rode de novo."""
from pathlib import Path

LINHAS = [
    ("Antigravity CLI (AI Pro)", [5, 0, 0, 5]),
    ("ChatGPT via Codex CLI (plano)", [5, 0, 0, 5]),
    ("Gemini app / Flow (AI Pro)", [4, 5, 4, 0]),
    ("Gemini API (chave, imagem paga)", [4, 4, 3, 5]),
    ("NVIDIA NIM (grátis teste)", [3, 0, 0, 5]),
    ("OpenRouter :free", [3, 0, 0, 5]),
    ("Ollama (local)", [2, 0, 0, 4]),
    ("Pollinations", [0, 3, 0, 4]),
    ("Cloudflare FLUX", [0, 3, 0, 5]),
    ("Kling (site)", [0, 0, 4, 1]),
]
COLUNAS = ["Texto", "Imagem", "Vídeo", "Automático"]
CORES = ["#f1f1ef", "#dbe9f6", "#b5d3ee", "#7fb2e0", "#4a8fcf", "#1f6fb8"]
X0, Y0, CW, CH = 270, 92, 110, 40
W = 760
H = Y0 + CH * len(LINHAS) + 70

o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Segoe UI, Arial, sans-serif">',
     f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
     '<text x="20" y="30" font-size="18" font-weight="600" fill="#222">MB IA Switch: qual IA usar para cada tarefa</text>',
     '<text x="20" y="50" font-size="12" fill="#666">Nota 0 a 5 (qualidade + cota grátis). — = não faz. Dados de 22/12/2026.</text>']
for j, c in enumerate(COLUNAS):
    o.append(f'<text x="{X0 + j * CW + CW / 2}" y="{Y0 - 10}" font-size="13" font-weight="600" text-anchor="middle" fill="#333">{c}</text>')
for i, (nome, notas) in enumerate(LINHAS):
    y = Y0 + i * CH
    o.append(f'<text x="{X0 - 12}" y="{y + CH / 2 + 5}" font-size="13" text-anchor="end" fill="#222">{nome}</text>')
    for j, n in enumerate(notas):
        o.append(f'<rect x="{X0 + j * CW + 2}" y="{y + 2}" width="{CW - 4}" height="{CH - 4}" rx="4" fill="{CORES[n]}"/>')
        cor = "#fff" if n >= 4 else "#333"
        o.append(f'<text x="{X0 + j * CW + CW / 2}" y="{y + CH / 2 + 5}" font-size="14" text-anchor="middle" fill="{cor}">{"—" if n == 0 else n}</text>')
yb = Y0 + CH * len(LINHAS) + 30
o.append(f'<text x="20" y="{yb}" font-size="12" fill="#333">Melhor: texto → Antigravity CLI (Google AI Pro) ou Codex CLI (ChatGPT) · imagem → Nano Banana no Gemini app (auto: Cloudflare)</text>')
o.append(f'<text x="20" y="{yb + 18}" font-size="12" fill="#333">vídeo → Veo no Gemini app/Flow. Gemini app/Flow e Kling são manuais (colar o prompt).</text>')
o.append('</svg>')
(Path(__file__).parent / "comparativo.svg").write_text("\n".join(o), encoding="utf-8")
print("ok")
