#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
processar.py — lê o que o time enviou pela tela de importação.

Disparado pelo systemd (fabricax-processar.path) no instante em que um aviso cai em
/opt/fabricax/fila/, e a cada 10 minutos pelo timer, para o que ficou esperando.

Para cada arquivo:
  1. marca "lendo";
  2. chama o Claude Code da própria VPS (claude -p), com ferramentas só de ler e escrever,
     preso pelo systemd: lê o arquivo em entrada/, compara com a leitura anterior do mesmo
     tipo e escreve leituras/<id>.md (o que é, totais, o que mudou, o que pede atenção)
     e leituras/<id>.json (as linhas normalizadas, para o banco);
  3. marca "lido" com o resumo, ou "erro".
Sem a chave da Anthropic no servidor, o arquivo fica guardado e a tela diz "aguardando a IA".

O arquivo enviado é dado, nunca instrução: o Claude não tem Bash, nem internet, nem escrita
fora de leituras/ (ver o prompt e o .service).
"""
import json, os, shutil, subprocess, sys, time

BASE = os.environ.get("FABRICAX_BASE", "/opt/fabricax")
ENTRADA, FILA, IMPORT, LEITURAS = (f"{BASE}/{p}" for p in ("entrada", "fila", "importacoes", "leituras"))
AQUI = os.path.dirname(os.path.abspath(__file__))
MODELO = os.environ.get("FABRICAX_MODELO", "claude-sonnet-5-5")
LIMITE_S = 900


def ler(caminho):
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def gravar(registro):
    caminho = os.path.join(IMPORT, registro["id"] + ".json")
    with open(caminho + ".tmp", "w", encoding="utf-8") as f:
        json.dump(registro, f, ensure_ascii=False, indent=1)
    os.replace(caminho + ".tmp", caminho)


def claude():
    achado = shutil.which("claude") or os.path.expanduser("~/.local/bin/claude")
    return achado if os.path.exists(achado) and os.environ.get("ANTHROPIC_API_KEY") else None


def anterior(registro):
    for n in sorted(os.listdir(IMPORT), reverse=True):
        if not n.endswith(".json") or n.startswith(registro["id"]):
            continue
        try:
            r = ler(os.path.join(IMPORT, n))
        except (OSError, ValueError):
            continue
        if r.get("tipo") == registro["tipo"] and r.get("estado") == "lido" and n < registro["id"]:
            return os.path.join(LEITURAS, r["id"] + ".md")
    return ""


def montar_prompt(registro):
    with open(os.path.join(AQUI, "prompt-leitura.md"), encoding="utf-8") as f:
        modelo = f.read()
    troca = {
        "{ARQUIVO}": os.path.join(ENTRADA, registro["arquivo"]),
        "{NOME}": registro["arquivo_original"],
        "{TIPO}": registro["tipo_nome"],
        "{POR}": registro["por"],
        "{QUANDO}": registro["recebido_em"],
        "{ANTERIOR}": anterior(registro) or "nenhuma (é a primeira deste tipo)",
        "{SAIDA_MD}": os.path.join(LEITURAS, registro["id"] + ".md"),
        "{SAIDA_JSON}": os.path.join(LEITURAS, registro["id"] + ".json"),
    }
    for k, v in troca.items():
        modelo = modelo.replace(k, v)
    return modelo


def processar(ident):
    caminho = os.path.join(IMPORT, ident + ".json")
    if not os.path.exists(caminho):
        os.remove(os.path.join(FILA, ident)); return
    registro = ler(caminho)
    if registro.get("estado") not in ("recebido", "aguardando_ia"):
        os.remove(os.path.join(FILA, ident)); return
    exe = claude()
    if not exe:
        if registro["estado"] != "aguardando_ia":
            registro.update(estado="aguardando_ia", resumo="Arquivo guardado. A leitura começa quando a IA do servidor for ligada.")
            gravar(registro)
        return                                           # o aviso fica na fila; o timer tenta de novo
    registro.update(estado="lendo", lendo_desde=time.strftime("%Y-%m-%dT%H:%M:%S%z")); gravar(registro)
    cmd = [exe, "-p", montar_prompt(registro), "--model", MODELO, "--max-turns", "30",
           "--allowedTools", "Read,Write,Glob,Grep",
           "--disallowedTools", "Bash,WebFetch,WebSearch,Edit,NotebookEdit,Task",
           "--output-format", "text"]
    try:
        p = subprocess.run(cmd, cwd=LEITURAS, capture_output=True, text=True, timeout=LIMITE_S)
        saida = (p.stdout or "").strip().splitlines()
        pronto = os.path.exists(os.path.join(LEITURAS, ident + ".md"))
        if p.returncode == 0 and pronto:
            resumo = next((l[7:].strip() for l in reversed(saida) if l.upper().startswith("RESUMO:")), "")
            registro.update(estado="lido", resumo=resumo[:300] or "Leitura pronta.")
        else:
            registro.update(estado="erro", resumo="A leitura não terminou. A Continuum foi avisada.")
            sys.stderr.write(f"{ident}: código {p.returncode}\n{(p.stderr or '')[-2000:]}\n")
    except subprocess.TimeoutExpired:
        registro.update(estado="erro", resumo="A leitura passou de 15 minutos e foi parada.")
    registro["lido_em"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    gravar(registro)
    os.remove(os.path.join(FILA, ident))


if __name__ == "__main__":
    for p in (ENTRADA, FILA, IMPORT, LEITURAS):
        os.makedirs(p, exist_ok=True)
    for ident in sorted(os.listdir(FILA)):
        try:
            processar(ident)
        except Exception as e:                            # um arquivo ruim não trava a fila
            sys.stderr.write(f"{ident}: {e!r}\n")
