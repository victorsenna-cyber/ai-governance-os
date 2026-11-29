#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
publicar.py — sobe o site do painel Caixa para a Hostinger, na RAIZ do domínio
(financeiro.{{DOMINIO}}). Cópia do publicar.py do painel de projetos, com a raiz no lugar da pasta.

Token da API da Hostinger em ~/.continuum/hostinger-token.txt (ou HOSTINGER_API_TOKEN), nunca no repo.
Mesmo envio TUS do painel de resultado (40-operacao-rotinas/ferramentas/painel-resultado/servir.py).

  python3 publicar.py            # envia os arquivos da lista ARQUIVOS (a página, sistema.*, o manifesto do app, os ícones, .htaccess)
  python3 publicar.py --conferir # baixa cada arquivo publicado e compara byte a byte

16/11/2026: o app instalado. manifest.webmanifest e os três ícones (icone-192.png, icone-512.png, icone-mascara-512.png, gerados
do símbolo do kit final) moram aqui, na raiz, e servem também o /projetos/. O --conferir confere, além dos bytes, o tipo com que o
manifesto é servido (application/manifest+json) e se ele é um JSON que aponta para ícones que respondem. Imagem PNG que a
hospedagem recomprime (bytes diferentes, mesma medida) sai como 🟡 e não reprova: era o falso 🔴 de simbolo.png e apple-touch-icon.png.
"""
import argparse, hashlib, io, json, os, struct, sys, urllib.request
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SITE = json.loads((AQUI / ".hostinger" / "site.json").read_text(encoding="utf-8"))
API = "https://developers.hostinger.com/api/hosting/v1/files/upload-urls"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Continuum-painel-caixa"
TOKEN_ARQ = Path.home() / ".continuum" / "hostinger-token.txt"
# sistema.*, o manifesto e os ícones também servem o /projetos/. A página (index.html) sobe depois do que ela aponta.
ARQUIVOS = ("icone-192.png", "icone-512.png", "icone-mascara-512.png", "manifest.webmanifest", "sistema.css", "sistema.js", "simbolo.png", "simbolo.svg", "favicon.svg",
            "favicon.ico", "favicon-32.png", "apple-touch-icon.png", "runtime.css", "runtime.js", "config.js", ".htaccess", "index.html")
TIPO_MANIFESTO = "application/manifest+json"


def medida_png(dados):
    """(largura, altura) de um PNG, ou None se não for PNG."""
    if len(dados) < 24 or dados[:8] != bytes([0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A]) or dados[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", dados[16:24])


def baixar(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read(), (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()


def token():
    t = os.environ.get("HOSTINGER_API_TOKEN") or (TOKEN_ARQ.read_text(encoding="utf-8").strip() if TOKEN_ARQ.exists() else "")
    if not t:
        sys.exit(f"sem token da Hostinger: {TOKEN_ARQ}")
    return t


def pedir_upload_url():
    req = urllib.request.Request(API, data=json.dumps({"username": SITE["username"], "domain": SITE["domain"]}).encode(),
                                 method="POST", headers={"Authorization": f"Bearer {token()}", "Content-Type": "application/json",
                                                         "User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def subir(caminho, dados):
    j = pedir_upload_url()
    base = {"X-Auth": j["auth_key"], "X-Auth-Rest": j["rest_auth_key"], "Tus-Resumable": "1.0.0", "User-Agent": UA}
    alvo = f"{j['url']}/{caminho}"
    for metodo, extra, corpo, esperado in (
            ("POST", {"Upload-Length": str(len(dados)), "Upload-Offset": "0"}, b"", 201),
            ("PATCH", {"Upload-Offset": "0", "Content-Type": "application/offset+octet-stream"}, dados, 204)):
        req = urllib.request.Request(alvo + ("?override=true" if metodo == "POST" else ""), data=corpo, method=metodo,
                                     headers={**base, **extra})
        with urllib.request.urlopen(req, timeout=60) as r:
            if r.status != esperado:
                raise RuntimeError(f"envio falhou ({metodo} {r.status})")


def conferir():
    ok = True
    for a in ARQUIVOS:
        if a == ".htaccess":
            continue
        url = f"https://{SITE['domain']}/{a}"
        remoto, tipo = baixar(url)
        local = (AQUI / a).read_bytes()
        igual = hashlib.sha256(remoto).hexdigest() == hashlib.sha256(local).hexdigest()
        nota = ""
        if not igual and a.endswith(".png") and medida_png(local) and medida_png(remoto) == medida_png(local):
            l, h = medida_png(local)
            print("🟡", url, f"{len(remoto)} bytes · recomprimido pela hospedagem, mesma medida ({l}×{h})")
            continue
        if a == "manifest.webmanifest" and igual:
            # o tipo com que sai e os ícones para onde aponta
            if tipo != TIPO_MANIFESTO:
                igual, nota = False, f" · tipo {tipo or 'ausente'}, esperado {TIPO_MANIFESTO}"
            else:
                for ic in json.loads(remoto.decode("utf-8")).get("icons", []):
                    dados, _ = baixar(f"https://{SITE['domain']}{ic['src']}")
                    m = medida_png(dados)
                    if not m or f"{m[0]}x{m[1]}" != ic["sizes"]:
                        igual, nota = False, nota + f" · ícone {ic['src']} não é PNG de {ic['sizes']}"
                nota = nota or f" · {tipo} · ícones respondem na medida declarada"
        ok &= igual
        print(("✅" if igual else "🔴"), url, f"{len(remoto)} bytes{nota}")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--conferir", action="store_true")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    if a.conferir:
        return conferir()
    for arq in ARQUIVOS:
        dados = (AQUI / arq).read_bytes()
        subir(arq, dados)
        print("↑", arq, len(dados), "bytes")
    print(f"publicado em https://{SITE['domain']}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
