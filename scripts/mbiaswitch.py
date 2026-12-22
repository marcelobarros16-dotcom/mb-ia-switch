#!/usr/bin/env python3
"""MB IA Switch: o Claude e o carro que puxa; as outras IAs sao motores auxiliares.

O Claude coordena (escreve o prompt com o contexto do cofre, confere e aplica) e
delega a execucao para as IAs que a pessoa ja tem (assinaturas e contas gratis),
na ordem do perfil dela. O Claude so executa quando todas acabaram.

So biblioteca padrao do Python 3.9+. Chaves: so em variavel de ambiente; este
script nunca grava, mostra nem loga chave.

  python mbiaswitch.py status
  python mbiaswitch.py config --cofre "<pasta do cofre>"
  python mbiaswitch.py perfil --tenho agy,codex,openrouter,pollinations   (cria o perfil no cofre)
  python mbiaswitch.py texto  --ia auto --prompt-arquivo p.md [--contexto-arquivo c.md] --titulo "..."
  python mbiaswitch.py imagem --ia auto --prompt "..." --largura 1080 --altura 1920 --titulo "..."
  python mbiaswitch.py video  --prompt "..." --titulo "..."
  python mbiaswitch.py barra [--ansi]      (atualiza a barra de uso e imprime)
  python mbiaswitch.py checklist            (instalacao passo a passo: o que falta e o proximo passo)
  python mbiaswitch.py cofre-novo --nuvem "<pasta do Drive>" --nome "Fulano"   (cria "Obsidian Fulano")
  python mbiaswitch.py instalar-agentes     (copia o subagente conselheiro para ~/.claude/agents)
  python mbiaswitch.py gasto [--dias 14]   (uso por IA e por dia; grava "Uso por IA.md" no cofre)

v0.3 (ideias do Claude Code Router e do OmniRoute, escritas do zero):
  - cadeias de reserva por cenario (texto, texto-longo, volume, imagem), opcionais no perfil;
  - pedido longo pula motor de contexto pequeno; "volume" gasta primeiro o gratis/local;
  - camadas: assinatura -> gratis -> local -> pago (pago so com --pago-ok);
  - pausa ate a cota voltar (Retry-After / fim do periodo); limite curto espera e tenta de novo;
  - fora do ar tenta 1 vez de novo; erro do pedido para (a proxima erraria igual).
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

VERSAO = "0.5.0"
PASTA_LOCAL = Path(os.environ.get("MB_IA_SWITCH_LOCAL") or Path.home() / ".mb-ia-switch")        # config (so o caminho do cofre) e barra.json
CONFIG = PASTA_LOCAL / "config.json"
BARRA = PASTA_LOCAL / "barra.json"                  # lido pelo mod da barra no app
PASTA_NO_COFRE = Path("Claude") / "MB IA Switch"
PERFIL_NOME = "Perfil de IAs.md"

for s in (sys.stdout, sys.stderr):
    try:
        s.reconfigure(encoding="utf-8")
    except Exception:
        pass

# ---------------------------------------------------------------- catalogo
# acesso: cli | gemini | openai | ollama | pollinations | cloudflare | gemini-imagem | manual
# Cada pessoa liga so as que tem no perfil; pode acrescentar outras do tipo "openai" ou "cli".
CATALOGO: dict[str, dict] = {
    "agy": {"camada": "assinatura", "contexto": 1000000, "nome": "Gemini (Antigravity CLI)", "tipo": "texto", "acesso": "cli",
            "comando": ["agy", "-p", "{prompt}", "--output-format", "json"], "json_resposta": "response",
            "assinatura": "Conta Google (Free, AI Plus, AI Pro ou Ultra)", "login": "agy login",
            "custo": "cota do plano Google (Free: semanal; AI Pro: renova a cada 5 h)", "periodo": "5h"},
    "codex": {"camada": "assinatura", "contexto": 200000, "nome": "ChatGPT (Codex CLI)", "tipo": "texto", "acesso": "cli",
              "comando": ["codex", "exec", "--skip-git-repo-check", "-s", "read-only", "{prompt}"],
              "assinatura": "ChatGPT Plus, Pro, Business (login com a conta ChatGPT)", "login": "codex login",
              "custo": "cota do plano ChatGPT (compartilhada com o Codex)", "periodo": "5h"},
    "gemini-api": {"camada": "gratis", "contexto": 1000000, "nome": "Gemini API", "tipo": "texto", "acesso": "gemini", "chave_env": "GEMINI_API_KEY",
                   "modelo": "gemini-flash-latest", "assinatura": "chave gratis do AI Studio (nao usa o AI Pro)",
                   "custo": "gratis no nivel free (limite por minuto/dia)", "periodo": "dia"},
    "openrouter": {"camada": "gratis", "contexto": 32000, "nome": "OpenRouter :free", "tipo": "texto", "acesso": "openai",
                   "base_url": "https://openrouter.ai/api/v1", "chave_env": "OPENROUTER_API_KEY",
                   "modelo": "openrouter/free", "so_gratis": True, "assinatura": "conta gratis",
                   "custo": "gratis: 50 pedidos/dia (1.000 com US$ 10 comprados)", "periodo": "dia"},
    "nvidia-nim": {"camada": "gratis", "contexto": 128000, "nome": "NVIDIA NIM", "tipo": "texto", "acesso": "openai",
                   "base_url": "https://integrate.api.nvidia.com/v1", "chave_env": "NVIDIA_API_KEY",
                   "modelo": "meta/llama-3.3-70b-instruct", "assinatura": "conta de desenvolvedor NVIDIA (build.nvidia.com)",
                   "custo": "gratis para teste/desenvolvimento (~40 pedidos/min; nao e para producao)", "periodo": "dia"},
    "ollama": {"camada": "local", "contexto": 8000, "nome": "Ollama (local)", "tipo": "texto", "acesso": "ollama", "modelo": "llama3.2",
               "assinatura": "nenhuma (roda no PC)", "custo": "gratis", "periodo": "dia"},
    "pollinations": {"camada": "gratis", "nome": "Pollinations", "tipo": "imagem", "acesso": "pollinations",
                     "assinatura": "nenhuma (POLLINATIONS_TOKEN opcional)",
                     "custo": "gratis sem conta: 1 a cada 45 s, ~576x1024, com marca d'agua", "periodo": "dia",
                     "unidade": "img"},
    "cloudflare": {"camada": "gratis", "nome": "Cloudflare FLUX", "tipo": "imagem", "acesso": "cloudflare",
                   "assinatura": "conta gratis Cloudflare", "custo": "gratis ate 10.000 neurons/dia (~230 imagens)",
                   "periodo": "dia", "unidade": "img", "cota": 230},
    "gemini-imagem": {"camada": "pago", "nome": "Gemini imagem (API)", "tipo": "imagem", "acesso": "gemini-imagem",
                      "chave_env": "GEMINI_API_KEY", "modelo": "gemini-2.5-flash-image", "pago": True,
                      "assinatura": "chave com faturamento", "periodo": "mes", "unidade": "img", "custo_unit": 0.05,
                      "custo": "PAGO: ~US$ 0,03 a 0,07 por imagem"},
}

# Assinaturas que NAO dao acesso por API/CLI: so uso manual (colar o prompt no app).
SO_MANUAL = {
    "Claude Pro/Max": "e o proprio coordenador (Claude Code); a assinatura nao vira chave de API",
    "Gemini app / Flow (Google AI Pro)": "imagem (Nano Banana) e video (Veo) so no app; a API e cobrada a parte",
    "ChatGPT app (imagem, Sora)": "imagem e video so no app; o plano nao inclui a API da OpenAI",
    "Microsoft Copilot Pro": "so no app",
    "Midjourney": "sem API publica; so no site/Discord",
    "Kling": "creditos gratis diarios no site; API e paga a parte",
}

# ---------------------------------------------------------------- seguranca
PADROES_PROIBIDOS = [
    (r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b", "CPF"),
    (r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b", "CNPJ"),
    (r"\b(?:\d[ -]?){13,19}\b", "numero de cartao/conta"),
    (r"R\$\s?\d", "valor em reais"),
    (r"(?i)\b(senha|password|passwd|pin|token|api[_ -]?key|partner ?key|secret)\b\s*[:=]", "senha/segredo"),
    (r"\b(sk-[A-Za-z0-9_-]{16,}|AIza[0-9A-Za-z_-]{30,}|ghp_[A-Za-z0-9]{30,}|nvapi-[A-Za-z0-9_-]{20,}|xox[bp]-[A-Za-z0-9-]{10,})", "chave de API"),
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "chave privada"),
]


def barrar_se_sensivel(*textos: str) -> None:
    achados = sorted({nome for t in textos if t for p, nome in PADROES_PROIBIDOS if re.search(p, t)})
    if achados:
        sys.exit("BLOQUEADO: o texto tem " + ", ".join(achados) +
                 ". Tire o dado (ou troque por exemplo ficticio) antes de mandar para outra IA.")


class Esgotou(Exception):
    """Cota acabou: a IA fica em pausa ate `ate` (ou o fim do periodo) e a fila passa para a proxima."""
    def __init__(self, msg: str, ate: float | None = None):
        super().__init__(msg)
        self.ate = ate


class Limite(Exception):
    """Limite temporario (por minuto): espera `espera` s e tenta de novo, ou pausa curta e passa."""
    def __init__(self, msg: str, espera: float = 30):
        super().__init__(msg)
        self.espera = espera


class ForaDoAr(Exception):
    """Timeout, 5xx, sem conexao: tenta 1 vez de novo; depois a proxima, sem marcar esgotada."""


class ErroPedido(Exception):
    """O pedido em si esta errado/bloqueado: para sem trocar de IA (a proxima erraria igual)."""


CAMADAS = ["assinatura", "gratis", "local", "pago"]          # ordem padrao (OmniRoute): o que ja paga, gratis, PC, pago
LIMIAR_LONGO = 30000                                         # tokens: acima disso o cenario vira "texto-longo"
ESPERA_MAX = 60                                              # s: espera total por pedido (somando todas as IAs)


# ---------------------------------------------------------------- cofre e perfil
def cofre() -> Path | None:
    if os.environ.get("MB_IA_SWITCH_COFRE"):
        return Path(os.environ["MB_IA_SWITCH_COFRE"])
    try:
        c = json.loads(CONFIG.read_text(encoding="utf-8")).get("cofre")
        return Path(c) if c else None
    except Exception:
        return None


def pasta_cofre() -> Path:
    base = cofre()
    if base is None or not base.exists():
        sys.exit("Cofre nao configurado. Rode: python mbiaswitch.py config --cofre \"<pasta do cofre>\"")
    p = base / PASTA_NO_COFRE
    p.mkdir(parents=True, exist_ok=True)
    return p


def bloco_perfil() -> dict | None:
    base = cofre()
    arq = base / PASTA_NO_COFRE / PERFIL_NOME if base else None
    if arq and arq.exists():
        m = re.search(r"```json\s*(.*?)```", arq.read_text(encoding="utf-8"), re.S)
        if m:
            return json.loads(m.group(1))
    return None


def ler_cadeias() -> dict[str, list[str]]:
    """Cadeias de reserva por cenario (opcional no perfil): {"texto": ["agy", "codex", ...], ...}."""
    return (bloco_perfil() or {}).get("cadeias") or {}


def ler_perfil() -> list[dict]:
    """Le o bloco ```json do 'Perfil de IAs.md'. Sem perfil: todas do catalogo, na ordem padrao."""
    b = bloco_perfil()
    itens = b.get("motores", []) if b else None
    if itens is None:
        itens = [{"id": k, "prioridade": i + 1} for i, k in enumerate(CATALOGO)]
    lista = []
    for it in itens:
        if it.get("ativo", True) is False:
            continue
        base_cat = dict(CATALOGO.get(it["id"], {}))
        base_cat.update(it)
        if "acesso" not in base_cat:
            continue
        base_cat.setdefault("nome", it["id"])
        base_cat.setdefault("unidade", "tokens")
        lista.append(base_cat)
    return sorted(lista, key=lambda x: x.get("prioridade", 99))


# ---------------------------------------------------------------- uso
def arq_uso() -> Path:
    return pasta_cofre() / "uso.json"


def ler_uso() -> list[dict]:
    try:
        return json.loads(arq_uso().read_text(encoding="utf-8"))
    except Exception:
        return []


def gravar_evento(ev: dict) -> None:
    uso = ler_uso()
    corte = time.time() - 40 * 86400                       # guarda 40 dias
    uso = [e for e in uso if e.get("t", 0) >= corte] + [ev]
    arq_uso().write_text(json.dumps(uso, ensure_ascii=False), encoding="utf-8")


def inicio_periodo(periodo: str) -> float:
    agora = dt.datetime.now()
    if periodo == "5h":
        return time.time() - 5 * 3600
    if periodo == "semana":
        return (agora - dt.timedelta(days=agora.weekday())).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    if periodo == "mes":
        return agora.replace(day=1, hour=0, minute=0, second=0, microsecond=0).timestamp()
    return agora.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


def fim_periodo(periodo: str, agora: dt.datetime | None = None) -> float:
    """Quando a cota volta, se a IA nao disser (estimativa conservadora)."""
    agora = agora or dt.datetime.now()
    zero = agora.replace(hour=0, minute=0, second=0, microsecond=0)
    if periodo == "5h":
        return agora.timestamp() + 5 * 3600
    if periodo == "semana":
        return (zero + dt.timedelta(days=7 - agora.weekday())).timestamp()
    if periodo == "mes":
        return (zero.replace(day=1) + dt.timedelta(days=32)).replace(day=1).timestamp()
    return (zero + dt.timedelta(days=1)).timestamp()


def situacao(m: dict, uso: list[dict]) -> dict:
    ini = inicio_periodo(m.get("periodo", "dia"))
    agora = time.time()
    meus = [e for e in uso if e.get("ia") == m["id"]]
    evs = [e for e in meus if e.get("t", 0) >= ini]
    usado = sum(e.get("qtd", 0) for e in evs)
    estimado = any(e.get("estimado") for e in evs)
    cota = m.get("cota")
    # pausa ativa: evento com "ate" no futuro; evento antigo sem "ate" vale ate o fim do periodo atual
    pausas = [e for e in meus if e.get("esgotou") and ((e.get("ate") or 0) > agora if "ate" in e else e.get("t", 0) >= ini)]
    volta = max((e["ate"] for e in pausas if e.get("ate")), default=None)
    falha = pausas[-1].get("falha", "cota") if pausas else None
    if not pausas and cota and usado >= cota:
        pausas, volta, falha = [1], fim_periodo(m.get("periodo", "dia")), "cota"
    ultimo = max((e["t"] for e in evs if not e.get("esgotou")), default=0)
    return {"usado": usado, "cota": cota, "estimado": estimado, "esgotada": bool(pausas), "ultimo": ultimo,
            "volta": volta, "falha": falha}


def hora(ts: float | None) -> str:
    if not ts:
        return "?"
    d = dt.datetime.fromtimestamp(ts)
    return f"{d:%H:%M}" if d.date() == dt.date.today() else f"{d:%d/%m %H:%M}"


# ---------------------------------------------------------------- prontidao
def exe(nome: str) -> str | None:
    achado = shutil.which(nome)
    if achado:
        return achado
    extra = {"agy": Path(os.environ.get("LOCALAPPDATA", "")) / "agy" / "bin" / "agy.exe"}
    p = extra.get(nome)
    return str(p) if p and p.exists() else None


def pronta(m: dict) -> tuple[bool, str]:
    a = m["acesso"]
    if a == "cli":
        e = exe(m["comando"][0])
        return (bool(e), "" if e else f"instalar a CLI '{m['comando'][0]}' e fazer '{m.get('login', 'login')}'")
    if a in ("gemini", "openai", "gemini-imagem"):
        ok = bool(os.environ.get(m["chave_env"]))
        return ok, "" if ok else f"variavel {m['chave_env']}"
    if a == "cloudflare":
        ok = bool(os.environ.get("CLOUDFLARE_ACCOUNT_ID") and os.environ.get("CLOUDFLARE_API_TOKEN"))
        return ok, "" if ok else "CLOUDFLARE_ACCOUNT_ID + CLOUDFLARE_API_TOKEN"
    if a == "ollama":
        try:
            http("http://localhost:11434/api/tags", timeout=3)
            return True, ""
        except Exception:
            return False, "Ollama rodando em localhost:11434"
    return True, ""


# ---------------------------------------------------------------- http
def http(url: str, dados: dict | None = None, cabec: dict | None = None, timeout: int = 180):
    corpo = json.dumps(dados).encode() if dados is not None else None
    h = {"User-Agent": f"mb-ia-switch/{VERSAO}"}
    if corpo is not None:
        h["Content-Type"] = "application/json"
    h.update(cabec or {})
    req = urllib.request.Request(url, data=corpo, headers=h, method="POST" if corpo is not None else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), r.headers.get("Content-Type", "")


def segundos_retry(cabecalho: str | None, corpo: str) -> float | None:
    if cabecalho:
        try:
            return float(cabecalho)
        except ValueError:
            try:
                from email.utils import parsedate_to_datetime
                return max(0.0, parsedate_to_datetime(cabecalho).timestamp() - time.time())
            except Exception:
                pass
    m = re.search(r'(?i)retry[ _-]?(?:after|delay)\W{0,4}(\d+(?:\.\d+)?)\s*s', corpo)
    return float(m.group(1)) if m else None


COTA_LONGA = r"(?i)per ?day|daily|weekly|per ?week|monthly|insufficient|credits?\b|billing|balance"


def classificar(codigo: int, corpo: str, retry: float | None) -> Exception:
    """Separa: limite curto (espera) / cota esgotada (pausa e proxima) / fora do ar / erro do pedido."""
    msg = f"HTTP {codigo}: {' '.join(corpo.split())[:200]}"
    cota_txt = re.search(r"(?i)quota|exhaust|limit reached|usage limit", corpo)
    if codigo in (402, 429) or (codigo == 403 and cota_txt):
        longa = re.search(COTA_LONGA, corpo)
        if retry is not None and retry <= 300 and not longa:
            return Limite(msg, retry)
        if codigo == 429 and not cota_txt and not longa:
            return Limite(msg, retry or 30)
        return Esgotou(msg, time.time() + retry if retry else None)
    if codigo >= 500:
        return ForaDoAr(msg)
    if codigo in (400, 413, 422):
        if re.search(r"(?i)context|too long|too many tokens|maximum.{0,20}tokens", corpo) or codigo == 413:
            return RuntimeError("pedido grande demais para este motor: " + msg)
        return ErroPedido(msg)
    return RuntimeError(msg)                                 # 401/403/404: login, chave ou modelo deste motor


def chamar(url, dados=None, cabec=None, timeout=180):
    """http() que separa os tipos de falha (Limite, Esgotou, ForaDoAr, ErroPedido)."""
    try:
        return http(url, dados, cabec, timeout)
    except urllib.error.HTTPError as e:
        try:
            corpo = e.read().decode("utf-8", "replace")[:600]
        except Exception:
            corpo = ""
        raise classificar(e.code, corpo, segundos_retry(e.headers.get("Retry-After"), corpo))
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        raise ForaDoAr(f"sem conexao ({getattr(e, 'reason', e)})")


def estimar(*t: str) -> int:
    return max(1, sum(len(x) for x in t) // 4)


# ---------------------------------------------------------------- motores de texto
def rodar_texto(m: dict, prompt: str, pago_ok: bool) -> tuple[str, int, bool]:
    """Devolve (resposta, tokens, estimado)."""
    a = m["acesso"]
    if a == "cli":
        cmd = [exe(m["comando"][0]) or m["comando"][0]] + [c.replace("{prompt}", prompt) for c in m["comando"][1:]]
        if m.get("modelo") and m["id"] == "agy":
            cmd += ["--model", m["modelo"]]
        with tempfile.TemporaryDirectory() as vazio:        # roda numa pasta vazia: nao mexe em nada
            try:
                r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=900, cwd=vazio)
            except subprocess.TimeoutExpired:
                raise ForaDoAr(f"{m['id']} passou de 15 min")
        saida, erro = r.stdout.strip(), r.stderr.strip()
        if r.returncode != 0:
            tudo = erro + " " + saida
            if re.search(r"(?i)quota|usage limit|exhaust|limit reached|out of credits", tudo):
                raise Esgotou(tudo.strip()[:200], (time.time() + s) if (s := segundos_retry(None, tudo)) else None)
            if re.search(r"(?i)rate.?limit|too many requests|\b429\b", tudo):
                raise Limite(tudo.strip()[:200], segundos_retry(None, tudo) or 60)
            raise RuntimeError(f"{m['id']} falhou ({r.returncode}): {erro[:300]}")
        tokens, estimado = 0, True
        if m.get("json_resposta"):
            try:
                j = json.loads(saida)
                u = j.get("usage") or {}
                tokens = int(u.get("total_tokens") or u.get("totalTokens") or 0)
                estimado = not tokens
                saida = j.get(m["json_resposta"], saida)
            except (json.JSONDecodeError, ValueError, TypeError):
                pass
        return saida, tokens or estimar(prompt, saida), estimado
    if a == "gemini":
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m['modelo']}:generateContent"
        corpo, _ = chamar(url, {"contents": [{"parts": [{"text": prompt}]}]},
                          {"x-goog-api-key": os.environ[m["chave_env"]]})
        j = json.loads(corpo)
        txt = "".join(p.get("text", "") for p in j["candidates"][0]["content"]["parts"])
        tk = j.get("usageMetadata", {}).get("totalTokenCount", 0)
        return txt, tk or estimar(prompt, txt), not tk
    if a == "openai":
        modelo = m["modelo"]
        if m.get("so_gratis") and not (modelo.endswith(":free") or modelo == "openrouter/free") and not pago_ok:
            raise RuntimeError(f"modelo {modelo} e pago; precisa --pago-ok depois do OK do usuario")
        corpo, _ = chamar(m["base_url"].rstrip("/") + "/chat/completions",
                          {"model": modelo, "messages": [{"role": "user", "content": prompt}]},
                          {"Authorization": "Bearer " + os.environ[m["chave_env"]], "X-Title": "MB IA Switch"})
        j = json.loads(corpo)
        txt = j["choices"][0]["message"]["content"]
        tk = (j.get("usage") or {}).get("total_tokens", 0)
        return txt, tk or estimar(prompt, txt), not tk
    if a == "ollama":
        corpo, _ = chamar("http://localhost:11434/api/generate",
                          {"model": m["modelo"], "prompt": prompt, "stream": False}, timeout=900)
        j = json.loads(corpo)
        tk = j.get("prompt_eval_count", 0) + j.get("eval_count", 0)
        return j["response"], tk or estimar(prompt, j["response"]), not tk
    raise RuntimeError(f"{m['id']} nao faz texto")


# ---------------------------------------------------------------- motores de imagem
def rodar_imagem(m: dict, prompt: str, w: int, h: int, seed: int | None) -> bytes:
    a = m["acesso"]
    prompt = " ".join(prompt.split())                     # sem quebra de linha (URL com %0A pode dar 404)
    if a == "pollinations":
        q = {"width": w, "height": h, "nologo": "true", "model": "flux"}
        if seed is not None:
            q["seed"] = seed
        url = "https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt) + "?" + urllib.parse.urlencode(q)
        cab = {"Authorization": "Bearer " + os.environ["POLLINATIONS_TOKEN"]} if os.environ.get("POLLINATIONS_TOKEN") else {}
        corpo, tipo = chamar(url, None, cab, timeout=240)    # limite de 45 s vira Limite: executar() espera
        if tipo.startswith("image/"):
            return corpo
        raise RuntimeError(f"devolveu {tipo}")
    if a == "cloudflare":
        url = (f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CLOUDFLARE_ACCOUNT_ID']}"
               "/ai/run/@cf/black-forest-labs/flux-1-schnell")
        dados = {"prompt": prompt, "steps": 4}
        if seed is not None:
            dados["seed"] = seed
        corpo, _ = chamar(url, dados, {"Authorization": "Bearer " + os.environ["CLOUDFLARE_API_TOKEN"]})
        return base64.b64decode(json.loads(corpo)["result"]["image"])
    if a == "gemini-imagem":
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m['modelo']}:generateContent"
        corpo, _ = chamar(url, {"contents": [{"parts": [{"text": prompt}]}],
                                "generationConfig": {"responseModalities": ["IMAGE"]}},
                          {"x-goog-api-key": os.environ[m["chave_env"]]})
        for p in json.loads(corpo)["candidates"][0]["content"]["parts"]:
            if "inlineData" in p:
                return base64.b64decode(p["inlineData"]["data"])
        raise RuntimeError("nao devolveu imagem")
    raise RuntimeError(f"{m['id']} nao faz imagem")


def ext_imagem(b: bytes) -> str:
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return ".webp"
    return ".jpg"


# ---------------------------------------------------------------- fila
def achar(mid: str, perfil: list[dict]) -> dict | None:
    return next((x for x in perfil if x["id"] == mid), None) or (
        {**CATALOGO[mid], "id": mid, "unidade": CATALOGO[mid].get("unidade", "tokens")} if mid in CATALOGO else None)


def ordem_cenario(tipo: str, cenario: str, perfil: list[dict]) -> list[dict]:
    """Cadeia do perfil para o cenario, se houver; senao a ordem do perfil (no 'volume', gratis/local primeiro)."""
    cad = ler_cadeias().get(cenario)
    if cad:
        return [m for m in (achar(i, perfil) for i in cad) if m]
    lista = [m for m in perfil if m.get("tipo") == tipo]
    if cenario == "volume":                                   # muito pedido simples: poupa a assinatura
        rank = {"local": 0, "gratis": 1, "assinatura": 2, "pago": 3}
        lista.sort(key=lambda m: rank.get(m.get("camada", "gratis"), 1))
    return lista


def fila(tipo: str, a, tokens: int = 0) -> list[dict]:
    perfil, uso = ler_perfil(), ler_uso()
    cenario = getattr(a, "cenario", None) or tipo
    ordem = ordem_cenario(tipo, cenario, perfil)
    if a.ia != "auto":
        m = achar(a.ia, perfil)
        if not m:
            sys.exit(f"IA '{a.ia}' nao esta no perfil nem no catalogo.")
        if m.get("pago") and not a.pago_ok:
            sys.exit(f"{m['nome']} e paga ({m.get('custo')}). Mostre o custo e rode com --pago-ok so depois do OK.")
        reservas = [] if a.sem_reservas else [x for x in ordem if x["id"] != m["id"]]
        ordem = [m] + reservas
    lista, pulados = [], []
    for m in ordem:
        if m.get("tipo") != tipo:
            continue
        if m.get("pago") and not a.pago_ok:
            pulados.append(f"{m['id']} (pago, sem --pago-ok)")
            continue
        ok, falta = pronta(m)
        if not ok:
            pulados.append(f"{m['id']} (falta {falta})")
            continue
        s = situacao(m, uso)
        if s["esgotada"]:
            pulados.append(f"{m['id']} ({'limite' if s['falha'] == 'limite' else 'cota'}; volta {hora(s['volta'])})")
            continue
        if tokens and m.get("contexto") and tokens * 1.2 + 2000 > m["contexto"]:
            pulados.append(f"{m['id']} (contexto {fmt(m['contexto'])} pequeno para ~{fmt(tokens)} tokens)")
            continue
        lista.append(m)
    if pulados:
        print("[MB IA Switch] fora da fila: " + "; ".join(pulados), file=sys.stderr)
    if not lista:
        sys.exit(f"Nenhum motor auxiliar de {tipo} disponivel no cenario '{cenario}'. "
                 "Ultimo recurso: o proprio Claude executa. Veja 'status'.")
    print(f"[MB IA Switch] cenario {cenario}: " + " -> ".join(m["id"] for m in lista), file=sys.stderr)
    return lista


def pausar(m: dict, falha: str, ate: float) -> None:
    gravar_evento({"t": time.time(), "ia": m["id"], "qtd": 0, "esgotou": True, "falha": falha, "ate": ate})


def executar(tipo: str, a, fazer, tokens: int = 0) -> tuple[dict, object, list[str]]:
    """Roda na ordem da fila. Devolve (motor, resultado, trilha das trocas)."""
    trilha: list[str] = []
    esperado = 0.0                                            # teto de espera da fila inteira (nao por IA)
    for m in fila(tipo, a, tokens):
        print(f"[MB IA Switch] motor: {m['nome']} | custo: {m.get('custo', '?')}", file=sys.stderr)
        tentativa = 0
        while True:
            tentativa += 1
            try:
                return m, fazer(m), trilha
            except Limite as e:
                if esperado + e.espera <= ESPERA_MAX and tentativa <= 2:
                    esperado += e.espera
                    print(f"[MB IA Switch] {m['id']}: limite curto, aguardando {e.espera:.0f} s...", file=sys.stderr)
                    time.sleep(e.espera + 1)
                    continue
                pausar(m, "limite", time.time() + max(e.espera, 60))
                trilha.append(f"{m['id']} no limite")
            except Esgotou as e:
                ate = e.ate or fim_periodo(m.get("periodo", "dia"))
                pausar(m, "cota", ate)
                trilha.append(f"{m['id']} esgotou")
                print(f"[MB IA Switch] {m['nome']} esgotou ({e}); volta {hora(ate)}.", file=sys.stderr)
            except ForaDoAr as e:
                if tentativa == 1:
                    print(f"[MB IA Switch] {m['id']} fora do ar ({e}); tentando de novo...", file=sys.stderr)
                    time.sleep(3)
                    continue
                trilha.append(f"{m['id']} fora do ar")
            except ErroPedido as e:
                sys.exit(f"{m['nome']} recusou o pedido ({e}). Nao troquei de IA: a proxima erraria igual. "
                         "Ajuste o prompt.")
            except (RuntimeError, KeyError) as e:
                trilha.append(f"{m['id']} falhou")
                print(f"[MB IA Switch] {m['nome']} falhou ({e}).", file=sys.stderr)
            break
        print("[MB IA Switch] passando para a proxima.", file=sys.stderr)
    sys.exit("Todos os motores falharam ou esgotaram (" + ", ".join(trilha) + "). "
             "Ultimo recurso: o proprio Claude executa.")


# ---------------------------------------------------------------- saida
def slug(t: str) -> str:
    t = re.sub(r"[^\w\- ]", "", t, flags=re.UNICODE).strip().replace(" ", "-")
    return (t or "tarefa")[:50]


def base_saida(titulo: str) -> Path:
    p = pasta_cofre() / "saidas" / dt.date.today().isoformat()
    p.mkdir(parents=True, exist_ok=True)
    return p / f"{dt.datetime.now():%H%M%S}-{slug(titulo)}"


def registrar(m: dict, tipo: str, titulo: str, arquivo: Path, prompt_arq: Path, qtd: int, estimado: bool,
              trilha: list[str] | None = None) -> None:
    reg = pasta_cofre() / "Registro.md"
    if not reg.exists():
        reg.write_text("---\ntags: [mb-ia-switch, registro]\n---\n\n# MB IA Switch: registro de delegacoes\n\n"
                       "| Quando | IA | Tipo | Tarefa | Resultado | Prompt | Uso | Custo |\n|---|---|---|---|---|---|---|---|\n",
                       encoding="utf-8")
    rel = lambda p: p.relative_to(cofre()).as_posix()
    custo = (f"PAGO ~US$ {m['custo_unit'] * qtd:.2f}" if m.get("custo_unit") else "PAGO") if m.get("pago") else "gratis/plano"
    unidade = m.get("unidade", "tokens")
    ia = m["id"] + (f" (reserva: {', '.join(trilha)})" if trilha else "")
    titulo = titulo.replace("|", "/")
    with reg.open("a", encoding="utf-8") as f:
        f.write(f"| {dt.datetime.now():%Y-%m-%d %H:%M} | {ia} | {tipo} | {titulo} | [[{rel(arquivo)}]] | "
                f"[[{rel(prompt_arq)}]] | {'~' if estimado else ''}{qtd} {unidade} | {custo} |\n")
    gravar_evento({"t": time.time(), "ia": m["id"], "qtd": qtd, "estimado": estimado, "tipo": tipo})
    atualizar_barra()
    nota_uso()


# ---------------------------------------------------------------- uso por IA e por dia
def tabela_uso(dias: int = 14) -> tuple[list[str], list[str]]:
    """Linhas (texto e markdown) do uso por dia e por IA, com custo estimado das pagas."""
    perfil = {m["id"]: m for m in ler_perfil()}
    corte = (dt.datetime.now() - dt.timedelta(days=dias - 1)).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    soma: dict[tuple[str, str], dict] = {}
    for e in ler_uso():
        if e.get("t", 0) < corte:
            continue
        k = (dt.datetime.fromtimestamp(e["t"]).date().isoformat(), e.get("ia", "?"))
        d = soma.setdefault(k, {"qtd": 0, "vezes": 0, "trocas": 0, "estimado": False})
        if e.get("esgotou"):
            d["trocas"] += 1
        else:
            d["qtd"] += e.get("qtd", 0)
            d["vezes"] += 1
            d["estimado"] |= bool(e.get("estimado"))
    txt, md = [], ["| Dia | IA | Pedidos | Uso | Esgotou/limite | Custo |", "|---|---|---|---|---|---|"]
    for (dia, ia), d in sorted(soma.items(), reverse=True):
        m = perfil.get(ia) or CATALOGO.get(ia, {})
        un = m.get("unidade", "tokens")
        custo = (f"~US$ {m['custo_unit'] * d['qtd']:.2f}" if m.get("custo_unit") else "pago") if m.get("pago") else "gratis/plano"
        uso = f"{'~' if d['estimado'] else ''}{fmt(d['qtd'])} {un}"
        txt.append(f"{dia}  {ia:14} {d['vezes']:>3} pedidos  {uso:16} {d['trocas']} esgot.  {custo}")
        md.append(f"| {dia} | {ia} | {d['vezes']} | {uso} | {d['trocas']} | {custo} |")
    return txt, md


def nota_uso() -> Path:
    arq = pasta_cofre() / "Uso por IA.md"
    _, md = tabela_uso(14)
    arq.write_text("---\ntags: [mb-ia-switch, uso]\n---\n\n# MB IA Switch: uso por IA e por dia (14 dias)\n\n"
                   "Gerado pelo script a cada delegacao. `~` = estimado (a IA nao informou tokens). "
                   "Esgotou/limite = vezes que a fila passou para a reserva.\n\n" + "\n".join(md) + "\n",
                   encoding="utf-8")
    return arq


def salvar_prompt(base: Path, prompt: str, contexto: str, ia: str) -> Path:
    arq = base.with_name(base.name + ".prompt.md")
    arq.write_text(f"# Prompt enviado para {ia}\n\n## Contexto\n\n{contexto or '(sem contexto)'}\n\n"
                   f"## Pedido\n\n{prompt}\n", encoding="utf-8")
    return arq


def ler(texto: str | None, arquivo: str | None) -> str:
    return Path(arquivo).read_text(encoding="utf-8") if arquivo else (texto or "")


# ---------------------------------------------------------------- barra
def fmt(n: float) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M".replace(".", ",")
    if n >= 1_000:
        return f"{n / 1_000:.0f}k"
    return str(int(n))


def calcular_barra() -> dict:
    perfil, uso = ler_perfil(), ler_uso()
    linhas = []
    for m in perfil:
        ok, falta = pronta(m)
        s = situacao(m, uso)
        linhas.append({"id": m["id"], "nome": m["nome"], "tipo": m.get("tipo"), "usado": s["usado"],
                       "cota": s["cota"], "unidade": m.get("unidade", "tokens"), "periodo": m.get("periodo", "dia"),
                       "estimado": s["estimado"], "esgotada": s["esgotada"], "pronta": ok, "ultimo": s["ultimo"],
                       "volta": hora(s["volta"]) if s["esgotada"] and s["volta"] else None})
    # em uso = a ultima usada que nao esgotou (por tipo); proxima = a seguinte livre do mesmo tipo; off = sem login/chave
    for tipo in {l["tipo"] for l in linhas}:
        grupo = [l for l in linhas if l["tipo"] == tipo]
        livres = [l for l in grupo if not l["esgotada"] and l["pronta"]]
        atual = max(livres, key=lambda l: l["ultimo"]) if livres and any(l["ultimo"] for l in livres) else (livres[0] if livres else None)
        for l in grupo:
            l["estado"] = "esgotada" if l["esgotada"] else ("espera" if l["pronta"] else "off")
        if atual:
            atual["estado"] = "uso"
            depois = [l for l in livres if l is not atual]
            if depois:
                depois[0]["estado"] = "proxima"
    for l in linhas:
        l.pop("ultimo", None)
    return {"versao": VERSAO, "atualizado": dt.datetime.now().isoformat(timespec="seconds"), "motores": linhas,
            "hoje": resumo_hoje(perfil, uso)}


def resumo_hoje(perfil: list[dict], uso: list[dict]) -> dict:
    """Numeros do painel: o que as auxiliares fizeram hoje."""
    ini = inicio_periodo("dia")
    por_id = {m["id"]: m for m in perfil}
    r = {"pedidos": 0, "tokens": 0, "imagens": 0, "trocas": 0, "custo_usd": 0.0, "estimado": False}
    for e in uso:
        if e.get("t", 0) < ini:
            continue
        if e.get("esgotou"):
            r["trocas"] += 1
            continue
        m = por_id.get(e.get("ia")) or CATALOGO.get(e.get("ia"), {})
        r["pedidos"] += 1
        if m.get("unidade", "tokens") == "tokens":
            r["tokens"] += e.get("qtd", 0)
            r["estimado"] |= bool(e.get("estimado"))
        else:
            r["imagens"] += e.get("qtd", 0)
        if m.get("pago") and m.get("custo_unit"):
            r["custo_usd"] += m["custo_unit"] * e.get("qtd", 0)
    r["custo_usd"] = round(r["custo_usd"], 2)
    return r


def atualizar_barra() -> dict:
    d = calcular_barra()
    PASTA_LOCAL.mkdir(parents=True, exist_ok=True)
    BARRA.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return d


def texto_barra(d: dict, ansi: bool, claude: str = "") -> str:
    cor = {"uso": "\033[32m", "proxima": "\033[34m", "esgotada": "\033[31m", "espera": "\033[90m", "off": "\033[90m"}
    partes = [claude] if claude else []
    for l in d["motores"]:
        cota = f"/{fmt(l['cota'])}" if l["cota"] else ""
        unid = "" if l["unidade"] == "tokens" else f" {l['unidade']}"
        volta = f" esgotou, volta {l['volta']}" if l.get("volta") else " esgotou"
        fim = " (sem login)" if l["estado"] == "off" else (volta if l["estado"] == "esgotada" else "")
        t = f"{l['nome']} {'~' if l['estimado'] else ''}{fmt(l['usado'])}{cota}{unid}{fim}"
        partes.append(f"{cor[l['estado']]}{t}\033[0m" if ansi else f"[{l['estado']}] {t}")
    return " · ".join(partes)


# ---------------------------------------------------------------- comandos
def cmd_texto(a) -> None:
    prompt, contexto = ler(a.prompt, a.prompt_arquivo), ler(None, a.contexto_arquivo)
    if not prompt.strip():
        sys.exit("Prompt vazio.")
    barrar_se_sensivel(prompt, contexto)
    completo = f"CONTEXTO (do cofre do usuario, ja conferido):\n{contexto}\n\nTAREFA:\n{prompt}" if contexto else prompt
    pedido = estimar(completo)
    if not a.cenario:                                         # pedido longo -> cadeia de contexto grande
        a.cenario = "texto-longo" if pedido > (bloco_perfil() or {}).get("longo_acima", LIMIAR_LONGO) else "texto"
    m, (saida, tokens, estimado), trilha = executar("texto", a, lambda m: rodar_texto(m, completo, a.pago_ok), pedido)
    base = base_saida(a.titulo)
    arq = base.with_name(base.name + ".md")
    arq.write_text(f"---\ntags: [mb-ia-switch]\nia: {m['id']}\n---\n\n{saida}\n", encoding="utf-8")
    p = salvar_prompt(base, prompt, contexto, m["id"])
    registrar(m, "texto", a.titulo, arq, p, tokens, estimado, trilha)
    print(json.dumps({"ok": True, "ia": m["id"], "cenario": a.cenario, "reserva": trilha, "arquivo": str(arq),
                      "tokens": tokens, "estimado": estimado}, ensure_ascii=False))


def cmd_imagem(a) -> None:
    prompt, contexto = ler(a.prompt, a.prompt_arquivo), ler(None, a.contexto_arquivo)
    if not prompt.strip():
        sys.exit("Prompt vazio.")
    barrar_se_sensivel(prompt, contexto)
    m, img, trilha = executar("imagem", a, lambda m: rodar_imagem(m, prompt, a.largura, a.altura, a.seed))
    base = base_saida(a.titulo)
    arq = base.with_name(base.name + ext_imagem(img))
    arq.write_bytes(img)
    p = salvar_prompt(base, prompt, contexto, m["id"])
    registrar(m, "imagem", a.titulo, arq, p, 1, False, trilha)
    print(json.dumps({"ok": True, "ia": m["id"], "reserva": trilha, "arquivo": str(arq), "bytes": len(img)}, ensure_ascii=False))


def cmd_video(a) -> None:
    prompt = ler(a.prompt, a.prompt_arquivo)
    barrar_se_sensivel(prompt)
    base = base_saida(a.titulo)
    arq = base.with_name(base.name + ".video.md")
    arq.write_text(
        "# Pacote de video (colar no app)\n\n"
        "Nao ha API gratis confiavel para video. Cole o prompt abaixo em um destes, nesta ordem:\n"
        "1. Gemini app / Flow (Veo), na cota do Google AI Pro.\n"
        "2. ChatGPT app (Sora), se tiver o plano.\n"
        "3. Kling (site): creditos gratis diarios, 720p com marca d'agua.\n\n"
        f"## Prompt\n\n{prompt}\n\nDepois salve o video nesta pasta e avise o Claude para aplicar.\n",
        encoding="utf-8")
    reg = pasta_cofre() / "Registro.md"
    if reg.exists():
        rel = arq.relative_to(cofre()).as_posix()
        with reg.open("a", encoding="utf-8") as f:
            f.write(f"| {dt.datetime.now():%Y-%m-%d %H:%M} | manual | video | {a.titulo} | [[{rel}]] | [[{rel}]] | - | cota do app |\n")
    print(json.dumps({"ok": True, "arquivo": str(arq)}, ensure_ascii=False))


def cmd_status(a) -> None:
    c = cofre()
    print(f"MB IA Switch {VERSAO}")
    print(f"Cofre: {c if c else 'NAO CONFIGURADO'}")
    perfil_arq = (c / PASTA_NO_COFRE / PERFIL_NOME) if c else None
    print(f"Perfil: {perfil_arq if perfil_arq and perfil_arq.exists() else 'nao criado (usando o catalogo inteiro)'}")
    uso = ler_uso() if c and c.exists() else []
    print(f"{'#':>2} {'motor':26} {'tipo':7} {'pronto':7} {'uso no periodo':16} falta / custo")
    for m in ler_perfil():
        ok, falta = pronta(m)
        s = situacao(m, uso)
        est = f"PAUSA ate {hora(s['volta'])}" if s["esgotada"] else f"{'~' if s['estimado'] else ''}{fmt(s['usado'])}{('/' + fmt(s['cota'])) if s['cota'] else ''} ({m.get('periodo', 'dia')})"
        print(f"{m.get('prioridade', '-'):>2} {m['nome'][:26]:26} {m.get('tipo', '?'):7} {'SIM' if ok else 'nao':7} {est:16} {falta or m.get('custo', '')}")
    print(" - Claude (coordenador)       tudo    SIM     ultimo recurso para executar")
    cad = ler_cadeias() if c else {}
    if cad:
        print("\nCadeias de reserva do perfil:")
        for k, v in cad.items():
            print(f"   {k}: {' -> '.join(v)}")
    print("\nSo manual (assinatura sem API):")
    for k, v in SO_MANUAL.items():
        print(f"   {k}: {v}")


def cmd_config(a) -> None:
    p = Path(a.cofre)
    if not p.exists():
        sys.exit(f"Pasta nao existe: {p}")
    PASTA_LOCAL.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps({"cofre": str(p)}, ensure_ascii=False, indent=2), encoding="utf-8")
    (p / PASTA_NO_COFRE / "saidas").mkdir(parents=True, exist_ok=True)
    print(f"OK. Cofre: {p}  (config em {CONFIG}, sem nenhuma chave)")


def cmd_perfil(a) -> None:
    arq = pasta_cofre() / PERFIL_NOME
    if arq.exists() and not a.sobrescrever:
        sys.exit(f"Ja existe: {arq}. Edite o arquivo (ou use --sobrescrever).")
    ids = [x.strip() for x in a.tenho.split(",") if x.strip()]
    desconhecidos = [i for i in ids if i not in CATALOGO]
    if desconhecidos:
        sys.exit(f"Fora do catalogo: {desconhecidos}. Conhecidos: {', '.join(CATALOGO)}. "
                 "Outros (do tipo OpenAI ou CLI) entram editando o perfil depois.")
    # ordem: assinatura paga que a pessoa ja tem > gratis > local > pago por uso
    peso = {"agy": 1, "codex": 2, "gemini-api": 3, "nvidia-nim": 4, "openrouter": 5, "ollama": 6,
            "cloudflare": 1, "pollinations": 2, "gemini-imagem": 9}
    ids.sort(key=lambda i: peso.get(i, 5))
    motores = [{"id": i, "prioridade": n + 1, "cota": None, "periodo": CATALOGO[i].get("periodo", "dia")}
               for n, i in enumerate(ids)]
    assin = ", ".join(x.strip() for x in (a.assinaturas or "").split(",") if x.strip()) or "(nao informado)"
    arq.write_text(
        "---\ntags: [mb-ia-switch, perfil]\n---\n\n# Perfil de IAs (motores auxiliares)\n\n"
        "O Claude coordena; estas IAs executam, na ordem de `prioridade`. O Claude so executa quando todas esgotam.\n"
        "**Sem chave aqui.** Chave fica no gerenciador de senhas e em variavel de ambiente.\n\n"
        f"- Assinaturas declaradas: {assin}\n"
        f"- Criado em: {dt.date.today():%d/%m/%Y}\n\n"
        "Campos: `cota` = limite no periodo (tokens ou imagens; `null` = nao publicado, a barra mostra so o usado), "
        "`periodo` = `5h`, `dia`, `semana` ou `mes`, `ativo: false` desliga. "
        "Motor novo do tipo OpenAI: `{\"id\": \"meu\", \"tipo\": \"texto\", \"acesso\": \"openai\", \"base_url\": \"...\", "
        "\"chave_env\": \"MEU_API_KEY\", \"modelo\": \"...\", \"prioridade\": 3}`. "
        "Opcional: `\"cadeias\": {\"texto\": [\"agy\", \"codex\"], \"volume\": [\"ollama\", \"openrouter\"]}` "
        "(ordem de reserva por cenario; ver docs/catalogo.md) e `\"longo_acima\": 30000`.\n\n"
        "```json\n" + json.dumps({"motores": motores}, ensure_ascii=False, indent=2) + "\n```\n",
        encoding="utf-8")
    atualizar_barra()
    print(f"OK. Perfil: {arq}")



# ---------------------------------------------------------------- instalacao passo a passo
PASTA_SKILL = Path(__file__).resolve().parent.parent
AGENTES = Path.home() / ".claude" / "agents"


def nuvens() -> list[tuple[str, Path]]:
    """Pastas de nuvem sincronizadas neste PC (Google Drive primeiro)."""
    casa, achadas = Path.home(), []
    cand = []
    if os.name == "nt":
        for letra in "DEFGHIJKLMNOPQRSTUVWXYZ":
            for nome in ("Meu Drive", "My Drive"):
                cand.append(("Google Drive", Path(f"{letra}:\\") / nome))
    cand += [("Google Drive", casa / "Google Drive" / "Meu Drive"), ("Google Drive", casa / "Google Drive" / "My Drive"),
             ("Google Drive", casa / "Google Drive")]
    for g in (casa / "Library" / "CloudStorage").glob("GoogleDrive-*"):
        cand += [("Google Drive", g / "Meu Drive"), ("Google Drive", g / "My Drive")]
    for v in ("OneDriveConsumer", "OneDrive", "OneDriveCommercial"):
        if os.environ.get(v):
            cand.append(("OneDrive", Path(os.environ[v])))
    cand += [("OneDrive", casa / "OneDrive"), ("Dropbox", casa / "Dropbox"), ("iCloud", casa / "iCloudDrive"),
             ("iCloud", casa / "Library" / "Mobile Documents" / "com~apple~CloudDocs")]
    for nome, pasta in cand:
        try:
            if pasta.is_dir() and all(pasta.resolve() != p.resolve() for _, p in achadas):
                if nome == "Google Drive" and pasta.name == "Google Drive" and any(n == "Google Drive" for n, _ in achadas):
                    continue
                achadas.append((nome, pasta))
        except OSError:
            pass
    return achadas


def obsidian_instalado() -> bool:
    locais = [Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Obsidian" / "Obsidian.exe",
              Path(os.environ.get("ProgramFiles", "")) / "Obsidian" / "Obsidian.exe",
              Path("/Applications/Obsidian.app"), Path.home() / "Applications" / "Obsidian.app"]
    return any(p.exists() for p in locais) or bool(shutil.which("obsidian"))


def na_nuvem(p: Path) -> str | None:
    try:
        rp = p.resolve()
        for nome, n in nuvens():
            if rp == n.resolve() or n.resolve() in rp.parents:
                return nome
    except OSError:
        pass
    return None


def passos() -> list[dict]:
    """Cada passo: feito? (o proximo so comeca quando o anterior estiver feito)."""
    c = cofre()
    cofre_ok = bool(c and c.exists())
    perfil_ok = bool(cofre_ok and (c / PASTA_NO_COFRE / PERFIL_NOME).exists())
    motores = ler_perfil() if perfil_ok else []
    prontos = [m["id"] for m in motores if pronta(m)[0]]
    conselheiro_ok = (AGENTES / "conselheiro.md").exists()
    teste_ok = bool(cofre_ok and any(not e.get("esgotou") for e in ler_uso()))
    nv = nuvens()
    return [
        {"n": 1, "nome": "Escolher o cofre de notas (recomendado: Obsidian)",
         "feito": obsidian_instalado() or cofre_ok,
         "como": "Pergunte: Obsidian (recomendado) / Logseq ou outro app de notas em Markdown / nao tenho nenhum. "
                 "Obsidian: com o OK, instale (Windows: winget install -e --id Obsidian.Obsidian; Mac: brew install --cask obsidian; "
                 "ou https://obsidian.md/download)."},
        {"n": 2, "nome": "Nuvem no PC (recomendado: Google Drive para computador)",
         "feito": bool(nv), "detalhe": ", ".join(f"{a}: {b}" for a, b in nv) or "nenhuma achada",
         "como": "Sem nuvem: com o OK, instale o Google Drive para computador (Windows: winget install -e --id Google.GoogleDrive; "
                 "ou https://www.google.com/drive/download/). O LOGIN e a pessoa que faz."},
        {"n": 3, "nome": "Pasta do cofre na nuvem ('Obsidian <Nome>') configurada",
         "feito": cofre_ok and bool(na_nuvem(c)), "detalhe": str(c) if c else "nao configurado",
         "como": "Pergunte o nome e PECA LICENCA para criar a pasta: mbia cofre-novo --nuvem \"<pasta do Drive>\" --nome \"<Nome>\". "
                 "Ja tem cofre: mbia config --cofre \"<pasta>\". Depois, no Obsidian: 'Abrir pasta como cofre'."},
        {"n": 4, "nome": "Perfil de IAs (assinaturas e contas da pessoa)", "feito": perfil_ok,
         "como": "Pergunte assinaturas pagas, contas gratis e se quer IA no PC; rode mbia perfil --tenho <ids> --assinaturas \"...\"."},
        {"n": 5, "nome": "Pelo menos um motor auxiliar pronto", "feito": bool(prontos),
         "detalhe": ", ".join(prontos) or "nenhum", "como": "Siga docs/chaves.md para cada motor 'nao' do status (login/chave e da pessoa)."},
        {"n": 6, "nome": "Conselheiro instalado (subagente Opus, no lugar do Advisor)", "feito": conselheiro_ok,
         "como": "mbia instalar-agentes"},
        {"n": 7, "nome": "Teste: primeira delegacao com sucesso", "feito": teste_ok,
         "como": "mbia imagem --ia auto --prompt \"friendly robot mascot waving, clean background\" --titulo \"teste\" (gratis)."},
    ]


def cmd_checklist(a) -> None:
    ps = passos()
    proximo = next((p for p in ps if not p["feito"]), None)
    if a.json:
        print(json.dumps({"passos": ps, "proximo": proximo["n"] if proximo else None}, ensure_ascii=False, indent=1))
        return
    print(f"MB IA Switch {VERSAO}: instalacao passo a passo")
    bloqueado = False
    for p in ps:
        marca = "[x]" if p["feito"] else "[ ]"
        extra = f"  ({p['detalhe']})" if p.get("detalhe") else ""
        print(f"{marca} {p['n']}. {p['nome']}{extra}")
        bloqueado = bloqueado or not p["feito"]
    if proximo:
        print(f"\nPROXIMO PASSO: {proximo['n']}. {proximo['nome']}\n  Como: {proximo['como']}")
        print("  So passe para o seguinte quando este ficar [x] (rode 'checklist' de novo).")
    else:
        print("\nTudo pronto. Opcional: a barra de uso (README, secao 'Barra de uso').")


def cmd_cofre_novo(a) -> None:
    nuvem = Path(a.nuvem)
    if not nuvem.is_dir():
        sys.exit(f"Pasta da nuvem nao existe: {nuvem}")
    nome = " ".join(a.nome.split())
    if not nome or re.search(r'[<>:"/\\|?*]', nome):
        sys.exit("Nome invalido para pasta.")
    p = nuvem / f"Obsidian {nome}"
    novo = not p.exists()
    for sub in ("Diario", "Projetos", "Claude", "Templates"):
        (p / sub).mkdir(parents=True, exist_ok=True)
    indice = p / "00 - INDICE (Claude le primeiro).md"
    if not indice.exists():
        indice.write_text(
            f"---\ntags: [indice, claude]\ncriado: {dt.date.today().isoformat()}\n---\n\n# Cofre de {nome}: INDICE\n\n"
            "> Claude: leia esta pagina antes de cada tarefa e abra as notas do assunto. Ao terminar, registre um resumo "
            "em `Diario/AAAA-MM-DD.md`. Nunca grave senha, token ou chave aqui.\n\n"
            "## Quem sou\n- (preencha: nome, o que faz, como gosta das respostas)\n\n"
            "## Projetos / empresas\n- \n\n## Ferramentas\n- [[Claude/MB IA Switch/Registro|MB IA Switch: registro]]\n",
            encoding="utf-8")
    a.cofre = str(p)
    cmd_config(a)
    print(("Criada" if novo else "Ja existia (nada apagado)") + f": {p}")
    print("No Obsidian: 'Abrir pasta como cofre' e escolha essa pasta.")
    if not na_nuvem(p):
        print("AVISO: essa pasta nao parece estar numa nuvem sincronizada.")


def cmd_instalar_agentes(a) -> None:
    orig = PASTA_SKILL / "agents"
    AGENTES.mkdir(parents=True, exist_ok=True)
    for f in sorted(orig.glob("*.md")):
        dest = AGENTES / f.name
        if dest.exists() and dest.stat().st_mtime >= f.stat().st_mtime:
            print(f"[ok] {f.stem} ja instalado")
        else:
            shutil.copy2(f, dest)
            print(f"[ok] {f.stem} instalado em {dest}")
    print("Abra uma conversa nova no Claude Code para ele aparecer.")


def cmd_gasto(a) -> None:
    txt, _ = tabela_uso(a.dias)
    print(f"Uso por IA e por dia (ultimos {a.dias} dias):")
    print("\n".join(txt) or "(nada registrado)")
    print(f"\nNota no cofre: {nota_uso()}")


def cmd_barra(a) -> None:
    d = atualizar_barra() if cofre() else {"motores": []}
    claude = ""
    if a.statusline:                    # statusLine do Claude Code: JSON no stdin com rate_limits
        try:
            rl = json.loads(sys.stdin.read() or "{}").get("rate_limits") or {}
            cinco, sete = rl.get("five_hour") or {}, rl.get("seven_day") or {}
            if cinco.get("used_percentage") is not None:
                p5 = round(cinco["used_percentage"])
                txt = f"Claude 5h {p5}%" + (f" · 7d {round(sete['used_percentage'])}%" if sete.get("used_percentage") is not None else "")
                claude = f"{chr(27)}[{'31' if p5 >= 100 else '32'}m{txt}{chr(27)}[0m"
        except Exception:
            pass
        claude = claude or "Claude coordena"
    print(texto_barra(d, a.ansi or a.statusline, claude))


def main() -> None:
    ap = argparse.ArgumentParser(prog="mbiaswitch", description="MB IA Switch: o Claude delega para motores auxiliares")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status").set_defaults(f=cmd_status)
    c = sub.add_parser("config")
    c.add_argument("--cofre", required=True)
    c.set_defaults(f=cmd_config)
    p = sub.add_parser("perfil", help="cria o Perfil de IAs no cofre")
    p.add_argument("--tenho", required=True, help="ids do catalogo, separados por virgula")
    p.add_argument("--assinaturas", help="texto livre: planos que a pessoa paga (sem chave)")
    p.add_argument("--sobrescrever", action="store_true")
    p.set_defaults(f=cmd_perfil)
    for nome, func in (("texto", cmd_texto), ("imagem", cmd_imagem)):
        s = sub.add_parser(nome)
        s.add_argument("--ia", default="auto", help="auto (segue o perfil) ou o id de um motor")
        s.add_argument("--prompt")
        s.add_argument("--prompt-arquivo")
        s.add_argument("--contexto-arquivo")
        s.add_argument("--titulo", required=True)
        s.add_argument("--pago-ok", action="store_true", help="so com o OK do usuario depois de ver o custo")
        s.add_argument("--cenario", help="cadeia de reserva: texto, texto-longo, volume, imagem ou uma do perfil")
        s.add_argument("--sem-reservas", action="store_true", help="com --ia <id>: nao passa para outra IA")
        if nome == "imagem":
            s.add_argument("--largura", type=int, default=1080)
            s.add_argument("--altura", type=int, default=1920)
            s.add_argument("--seed", type=int)
        s.set_defaults(f=func)
    v = sub.add_parser("video")
    v.add_argument("--prompt")
    v.add_argument("--prompt-arquivo")
    v.add_argument("--titulo", required=True)
    v.set_defaults(f=cmd_video)
    k = sub.add_parser("checklist", help="instalacao passo a passo")
    k.add_argument("--json", action="store_true")
    k.set_defaults(f=cmd_checklist)
    n = sub.add_parser("cofre-novo", help="cria 'Obsidian <Nome>' na pasta da nuvem e configura")
    n.add_argument("--nuvem", required=True)
    n.add_argument("--nome", required=True)
    n.set_defaults(f=cmd_cofre_novo)
    sub.add_parser("instalar-agentes", help="copia o conselheiro para ~/.claude/agents").set_defaults(f=cmd_instalar_agentes)
    g = sub.add_parser("gasto", help="uso por IA e por dia; grava 'Uso por IA.md' no cofre")
    g.add_argument("--dias", type=int, default=14)
    g.set_defaults(f=cmd_gasto)
    b = sub.add_parser("barra")
    b.add_argument("--ansi", action="store_true")
    b.add_argument("--statusline", action="store_true", help="modo statusLine do Claude Code (le o JSON do stdin)")
    b.set_defaults(f=cmd_barra)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
