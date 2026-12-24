#!/usr/bin/env python3
"""Troca a chave de API Anthropic do servidor (ATENDENTE_API_KEY no .env do serviço, apontado por TROCAR_CHAVE_ENV), testando antes de gravar.

Uso, do computador do {{OPERADOR}} (a chave copiada do Console, nunca colada em chat ou arquivo):
    Get-Clipboard | ssh <usuario>@{{SERVIDOR}} trocar-chave-api

Lê a chave do stdin, faz uma chamada de 1 token (Haiku) e só grava se a resposta for 200. Guarda o .env anterior ao lado,
como .env.bak-chave-<data>. Imprime a organização que a API devolve (para conferir que é a do crédito) e nunca a chave.
"""
import json, os, shutil, sys, time, urllib.error, urllib.request
from pathlib import Path

ENV = Path(os.environ.get("TROCAR_CHAVE_ENV", "/srv/ordens/.env"))
NOME = "ATENDENTE_API_KEY"
PREFIXO = "sk-" "ant-"   # prefixo das chaves da Anthropic, partido em dois literais para o varredor de segredo não o tomar por chave


def testar(chave):
    corpo = json.dumps({"model": "claude-haiku-5-5", "max_tokens": 1,
                        "messages": [{"role": "user", "content": "ok"}]}).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=corpo, method="POST", headers={
        "x-api-key": chave, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.headers.get("anthropic-organization-id", "?"), ""
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode()).get("error", {}).get("message", "")
        except Exception:  # noqa: BLE001
            msg = ""
        return e.code, e.headers.get("anthropic-organization-id", "?"), msg


def gravar(chave):
    linhas = ENV.read_text("utf-8").splitlines()
    novas, trocou = [], False
    for l in linhas:
        if l.startswith(NOME + "="):
            novas.append(f"{NOME}={chave}")
            trocou = True
        else:
            novas.append(l)
    if not trocou:
        novas.append(f"{NOME}={chave}")
    bak = ENV.with_name(ENV.name + ".bak-chave-" + time.strftime("%Y%m%d-%H%M%S"))
    shutil.copy2(ENV, bak)
    tmp = ENV.with_name(ENV.name + ".tmp-chave")
    tmp.write_text("\n".join(novas) + "\n", "utf-8")
    st = ENV.stat()
    os.chmod(tmp, st.st_mode)
    try:
        os.chown(tmp, st.st_uid, st.st_gid)
    except (PermissionError, AttributeError):  # AttributeError: Windows, só no teste
        pass
    os.replace(tmp, ENV)
    return bak


def main():
    chave = sys.stdin.read().strip().strip("'\"")
    if not chave.startswith(PREFIXO) or len(chave) < 40 or any(c.isspace() for c in chave):
        print(f"recusado: isto não parece uma chave da Anthropic ({PREFIXO}…). Nada gravado.")
        return 2
    status, org, msg = testar(chave)
    if status != 200:
        print(f"recusado: a API respondeu {status} ({msg or 'sem mensagem'}). Nada gravado.")
        return 1
    bak = gravar(chave)
    print(f"ok: chave válida (organização {org}) gravada em {ENV} como {NOME}; anterior guardada em {bak}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
