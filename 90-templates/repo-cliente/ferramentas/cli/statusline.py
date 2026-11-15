#!/usr/bin/env python3
"""Barra de consumo do Claude Code (statusLine).

Linha 1: % da janela de 5h, da semana (todos os modelos) e dos limites por modelo
         (Fable). 5h e semana vêm do CLI; o limite por modelo, de /api/oauth/usage.
Linha 2: tokens por modelo em cada janela, lidos dos transcritos desta máquina.
         Conta entrada + escrita de cache + saída; leitura de cache fica fora.

O endpoint não é documentado e pode mudar. Uso autorizado pelo {{OPERADOR}}.
O token de login é só lido, enviado só à Anthropic, nunca gravado nem renovado aqui:
vencido, espera-se o próprio CLI renovar. Se a consulta falhar, fica o último valor.

Tudo é recalculado em segundo plano (tokens a cada minuto, plano a cada 5 min), para
a barra nunca esperar a varredura. Depende só da biblioteca padrão do Python.
"""
import datetime
import glob
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

BASE = os.path.expanduser("~/.claude")
PROJETOS = os.path.join(BASE, "projects")
ESTADO = os.path.join(BASE, "cache", "statusline-estado.json")
MODELOS = os.path.join(BASE, "cache", "statusline-modelos.json")
PLANO = os.path.join(BASE, "cache", "statusline-plano.json")
CREDENCIAIS = os.path.join(BASE, ".credentials.json")
URL_USO = "https://api.anthropic.com/api/oauth/usage"
TTL = 60
TTL_PLANO = 300
DEFASADO = 900
H5 = 5 * 3600
D7 = 7 * 86400
FAMILIAS = ("fable", "opus", "sonnet", "haiku")
NOMES_JANELA = {"five_hour": "5h", "seven_day": "semana"}
DIAS = ("seg", "ter", "qua", "qui", "sex", "sáb", "dom")
RESET = "\033[0m"
TENUE = "\033[2m"


def ler_json(caminho):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def gravar_json(caminho, dados):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    temporario = f"{caminho}.{os.getpid()}.tmp"
    with open(temporario, "w", encoding="utf-8") as f:
        json.dump(dados, f)
    try:
        os.replace(temporario, caminho)
    except OSError:
        # Windows: outro processo segura o destino; descarta o temporário em vez de deixá-lo órfão
        try:
            os.remove(temporario)
        except OSError:
            pass


def epoch_iso(texto):
    """Converte 2026-11-05T13:46:00.123Z em epoch sem custo de datetime por linha."""
    import calendar

    return calendar.timegm(time.strptime(texto[:19], "%Y-%m-%dT%H:%M:%S"))


def varrer(inicio_5h, inicio_7d):
    """Soma tokens por família de modelo desde o início de cada janela."""
    soma = {"5h": {}, "7d": {}}
    vistos = set()
    corte = min(inicio_5h, inicio_7d)
    for arquivo in glob.iglob(os.path.join(PROJETOS, "**", "*.jsonl"), recursive=True):
        try:
            if os.path.getmtime(arquivo) < corte:
                continue
            with open(arquivo, encoding="utf-8", errors="replace") as f:
                for linha in f:
                    if '"usage"' not in linha or '"assistant"' not in linha:
                        continue
                    try:
                        o = json.loads(linha)
                        msg = o.get("message") or {}
                        uso = msg.get("usage")
                        if not uso:
                            continue
                        quando = epoch_iso(o["timestamp"])
                    except (ValueError, KeyError, TypeError):
                        continue
                    if quando < corte:
                        continue
                    chave = (msg.get("id"), o.get("requestId"))
                    if chave in vistos:
                        continue
                    vistos.add(chave)
                    modelo = str(msg.get("model") or "")
                    familia = next((n for n in FAMILIAS if n in modelo), None)
                    if not familia:
                        continue
                    total = sum(
                        int(uso.get(c) or 0)
                        for c in ("input_tokens", "cache_creation_input_tokens", "output_tokens")
                    )
                    if quando >= inicio_7d:
                        soma["7d"][familia] = soma["7d"].get(familia, 0) + total
                    if quando >= inicio_5h:
                        soma["5h"][familia] = soma["5h"].get(familia, 0) + total
        except OSError:
            continue
    return soma


class SemRedirecionar(urllib.request.HTTPRedirectHandler):
    """Um redirecionamento levaria o cabeçalho com o token a outro endereço."""

    def redirect_request(self, *args, **kwargs):
        return None


def janela_do_limite(linha):
    quando = datetime.datetime.fromisoformat(linha["resets_at"]).timestamp()
    return {"used_percentage": linha["percent"], "resets_at": quando}


def ler_plano():
    oauth = ler_json(CREDENCIAIS).get("claudeAiOauth") or {}
    token = oauth.get("accessToken")
    if not token:
        raise RuntimeError("sem token")
    if oauth.get("expiresAt", 0) / 1000 <= time.time():
        raise RuntimeError("token vencido")
    pedido = urllib.request.Request(
        URL_USO,
        headers={
            "Authorization": f"Bearer {token}",
            "anthropic-beta": "oauth-2025-04-20",
            "User-Agent": "statusline-local",
            "Accept": "application/json",
        },
    )
    with urllib.request.build_opener(SemRedirecionar).open(pedido, timeout=10) as resposta:
        limites = json.load(resposta).get("limits") or []
    plano = {"por_modelo": {}}
    for linha in limites:
        tipo = linha.get("kind")
        if linha.get("percent") is None or not linha.get("resets_at"):
            continue
        if tipo == "session":
            plano["five_hour"] = janela_do_limite(linha)
        elif tipo == "weekly_all":
            plano["seven_day"] = janela_do_limite(linha)
        elif tipo == "weekly_scoped":
            modelo = ((linha.get("scope") or {}).get("model") or {}).get("display_name")
            if modelo:
                plano["por_modelo"][modelo] = janela_do_limite(linha)
    return plano


def atualizar_plano():
    atual = ler_json(PLANO)
    agora = time.time()
    if agora - atual.get("tentativa", 0) < TTL_PLANO:
        return
    atual["tentativa"] = agora
    gravar_json(PLANO, atual)
    try:
        novo = {**ler_plano(), "em": agora, "tentativa": agora}
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, urllib.error.URLError) as erro:
        # Só o tipo e a mensagem de rede ou do código; o token nunca entra numa exceção daqui.
        atual["erro"] = f"{type(erro).__name__}: {erro}"[:200]
        novo = atual
    gravar_json(PLANO, novo)


def atualizar(inicio_5h, inicio_7d):
    atualizar_plano()
    gravar_json(MODELOS, {"em": time.time(), "soma": varrer(inicio_5h, inicio_7d)})


def disparar_atualizacao(inicio_5h, inicio_7d):
    atual = ler_json(MODELOS)
    if time.time() - atual.get("em", 0) < TTL:
        return
    # Marca antes de disparar, para renderizações seguidas não abrirem vários processos.
    atual["em"] = time.time()
    gravar_json(MODELOS, atual)
    opcoes = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if os.name == "nt":
        opcoes["creationflags"] = 0x00000008 | 0x08000000  # DETACHED_PROCESS | CREATE_NO_WINDOW
    else:
        opcoes["start_new_session"] = True
    subprocess.Popen(
        [sys.executable, "-X", "utf8", os.path.abspath(__file__), "--atualizar", str(inicio_5h), str(inicio_7d)],
        **opcoes,
    )


def cor(pct):
    # Tema daltônico: azul, laranja e magenta em vez de verde, amarelo e vermelho.
    if pct >= 90:
        return "\033[1;38;5;163m"
    if pct >= 70:
        return "\033[38;5;208m"
    return "\033[38;5;33m"


def barra(pct, largura=10):
    cheios = min(largura, max(0, round(pct / 100 * largura)))
    return "█" * cheios + "░" * (largura - cheios)


def quando_zera(epoch, agora):
    t = time.localtime(epoch)
    if epoch - agora < 86400 and t.tm_mday == time.localtime(agora).tm_mday:
        return time.strftime("%H:%M", t)
    return f"{DIAS[t.tm_wday]} {time.strftime('%H:%M', t)}"


def janela(nome, dados, agora):
    rotulo = NOMES_JANELA.get(nome, nome.replace("seven_day_", "").replace("_", " "))
    if not dados or dados.get("used_percentage") is None:
        return f"{rotulo} {TENUE}{barra(0)} --{RESET}"
    resets = dados.get("resets_at")
    if resets and resets <= agora:
        return f"{rotulo} {TENUE}{barra(0)} zerou{RESET}"
    pct = float(dados["used_percentage"])
    fim = f" {TENUE}↻ {quando_zera(resets, agora)}{RESET}" if resets else ""
    return f"{rotulo} {cor(pct)}{barra(pct)} {pct:.0f}%{RESET}{fim}"


def tokens(n):
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M".replace(".", ",")
    if n >= 1000:
        return f"{n / 1000:.0f}k"
    return str(n)


def por_modelo(soma):
    return " · ".join(f"{f.capitalize()} {tokens(soma.get(f, 0))}" for f in FAMILIAS)


def modelo_ativo(entrada):
    """Nome curto do modelo da sessão, vindo do stdin do CLI (ex.: "Opus 5.5")."""
    m = entrada.get("model") or {}
    nome = str(m.get("display_name") or m.get("id") or "").strip()
    if not nome:
        return ""
    nome = nome.removeprefix("Claude ").removeprefix("claude-")
    return f"[1m{nome}{RESET}"


def montar(entrada, agora):
    estado = ler_json(ESTADO)
    limites = entrada.get("rate_limits") or {}
    if limites:
        # O CLI só manda limites depois da 1ª resposta da sessão; guardar mantém a barra sempre cheia.
        estado = {**estado, "rate_limits": limites, "em": agora}
        gravar_json(ESTADO, estado)
    limites = dict(estado.get("rate_limits") or {})

    plano = ler_json(PLANO)
    if plano.get("em", 0) > estado.get("em", 0):
        for nome in NOMES_JANELA:
            if plano.get(nome):
                limites[nome] = plano[nome]

    h5 = limites.get("five_hour") or {}
    d7 = limites.get("seven_day") or {}
    inicio_5h = int(h5["resets_at"] - H5) if h5.get("resets_at", 0) > agora else int(agora - H5)
    inicio_7d = int(d7["resets_at"] - D7) if d7.get("resets_at", 0) > agora else int(agora - D7)
    disparar_atualizacao(inicio_5h, inicio_7d)

    extras = [
        janela(k, v, agora)
        for k, v in limites.items()
        if k not in NOMES_JANELA and k != "spend_limit" and isinstance(v, dict)
    ]
    idade = agora - plano.get("em", agora)
    aviso = f" {TENUE}(há {idade / 60:.0f} min){RESET}" if idade > DEFASADO else ""
    por_limite = [janela(m, v, agora) + aviso for m, v in (plano.get("por_modelo") or {}).items()]
    modelo = modelo_ativo(entrada)
    linha1 = " │ ".join([*([modelo] if modelo else []), janela("five_hour", h5, agora), janela("seven_day", d7, agora), *por_limite, *extras])

    soma = ler_json(MODELOS).get("soma")
    if soma:
        linha2 = f"{TENUE}tokens 5h:{RESET} {por_modelo(soma['5h'])} {TENUE}│ semana:{RESET} {por_modelo(soma['7d'])}"
    else:
        linha2 = f"{TENUE}tokens por modelo: calculando…{RESET}"
    return f"{linha1}\n{linha2}"


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--atualizar":
        atualizar(int(sys.argv[2]), int(sys.argv[3]))
        return
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        entrada = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
    except ValueError:
        entrada = {}
    print(montar(entrada, time.time()))


if __name__ == "__main__":
    try:
        main()
    except Exception as erro:  # a barra nunca pode derrubar nem apagar a linha de status
        print(f"statusline: {type(erro).__name__}: {erro}")
