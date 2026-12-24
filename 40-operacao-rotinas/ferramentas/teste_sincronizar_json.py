#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
teste_sincronizar_json.py — o sincronizar.py não commita .json inválido (19/11/2026).

Num repositório git temporário (com remoto bare de mentira, sem rede): um .json quebrado no meio de uma edição fica FORA
do commit e segue no disco; o .json válido e os outros arquivos entram; arquivo novo inválido também fica fora; o
.json corrigido entra na sincronia seguinte.

  python teste_sincronizar_json.py     sai 0 só com todos os casos verdes
"""
import io, os, shutil, subprocess, sys, tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
ENV = dict(os.environ, GIT_AUTHOR_NAME="teste", GIT_AUTHOR_EMAIL="t@exemplo.invalid", GIT_COMMITTER_NAME="teste",
           GIT_COMMITTER_EMAIL="t@exemplo.invalid", GIT_TERMINAL_PROMPT="0", SINCRONIZAR_SEM_CLIENTES="1", SINCRONIZAR_SEM_AVISO="1")
for k in ("SINCRONIZAR_PULAR",):
    ENV.pop(k, None)
FERR = ("40-operacao-rotinas", "ferramentas")
res = []


def g(onde, *a):
    r = subprocess.run(["git", "-c", "core.autocrlf=false", *a], cwd=onde, capture_output=True, env=ENV)
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf-8", "replace")[-300:])
    return r.stdout.decode("utf-8", "replace")


def esc(onde, nome, txt):
    p = os.path.join(onde, *nome.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with io.open(p, "w", encoding="utf-8", newline="") as f:
        f.write(txt)


def sinc(onde):
    return subprocess.run([sys.executable, "-X", "utf8", os.path.join(onde, *FERR, "sincronizar.py"), "-m", "teste"],
                          cwd=onde, capture_output=True, env=ENV, text=True, encoding="utf-8", errors="replace")


def no_head(onde, nome):
    r = subprocess.run(["git", "show", "HEAD:" + nome], cwd=onde, capture_output=True, env=ENV)
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None


def caso(nome, ok, detalhe=""):
    res.append((nome, None if ok else f"reprovou {detalhe}"))


d = tempfile.mkdtemp(prefix="sinc-json-")
try:
    g(d, "init", "-q", "--bare", "-b", "main", "remoto.git")
    g(d, "clone", "-q", os.path.join(d, "remoto.git"), "A")
    A = os.path.join(d, "A")
    g(A, "checkout", "-q", "-b", "main") if False else None
    os.makedirs(os.path.join(A, *FERR))
    for nome in ("sincronizar.py", "reserva_obra.py"):
        shutil.copy(os.path.join(AQUI, nome), os.path.join(A, *FERR, nome))
    esc(A, "cfg.json", '{"a": 1}\n')
    esc(A, "nota.md", "base\n")
    g(A, "add", "-A")
    g(A, "commit", "-q", "-m", "base")
    g(A, "push", "-q", "origin", "HEAD:main")
    g(A, "branch", "-q", "-M", "main")
    g(A, "branch", "-q", "--set-upstream-to=origin/main", "main")

    # 1 · edição no meio: JSON quebrado + nota boa + JSON novo quebrado + JSON novo bom
    esc(A, "cfg.json", '{"a": 1, "b": [\n')
    esc(A, "nota.md", "editada\n")
    esc(A, "novo-ruim.json", '{"x": }')
    esc(A, "novo-bom.json", '{"x": 2}\n')
    r = sinc(A)
    caso("o json modificado e quebrado fica fora do commit", no_head(A, "cfg.json") == '{"a": 1}\n', r.stderr[-200:])
    caso("o json quebrado segue no disco como está", open(os.path.join(A, "cfg.json"), encoding="utf-8").read().startswith('{"a": 1, "b": ['))
    caso("o json novo inválido fica fora", no_head(A, "novo-ruim.json") is None)
    caso("o resto sincroniza normalmente (nota e json válido)", no_head(A, "nota.md") == "editada\n" and no_head(A, "novo-bom.json") == '{"x": 2}\n')
    caso("aviso claro no stderr", "cfg.json" in r.stderr and "FORA do commit" in r.stderr)
    caso("o commit saiu e chegou na main", g(A, "rev-parse", "HEAD").strip() == g(d + "/remoto.git", "rev-parse", "main").strip())

    # 2 · conserto: entra na sincronia seguinte
    esc(A, "cfg.json", '{"a": 1, "b": [2]}\n')
    esc(A, "novo-ruim.json", '{"x": 3}\n')
    sinc(A)
    caso("consertado, o json entra na sincronia seguinte", no_head(A, "cfg.json") == '{"a": 1, "b": [2]}\n' and no_head(A, "novo-ruim.json") == '{"x": 3}\n')

    # 3 · 21/11/2026 · o estado de captura (`01 - contexto/<Fonte>/.estado.json`) em conflito se resolve por regra: é um cursor.
    # Caso real de 20/11: a VPS (17h24) e o PC (17h27) puxaram a mesma conversa nova; a mescla abortava a cada passada e o
    # clone da VPS ficou 17 horas atrás da main.
    import importlib.util
    import json
    sp = importlib.util.spec_from_file_location("sinc_teste", os.path.join(AQUI, "sincronizar.py"))
    S = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(S)
    grupo = {"ultimo_ts": 1795039282, "ids": ["3EB0"], "puxado_em": "2026-11-18T19:02:30-03:00", "nome": "Grupo", "contexto_ts": 1795039282,
             "contexto_em": "2026-11-18T19:04:49-03:00"}
    base = {"g@g.us": grupo, "_propagar": {"ultima_ts": 1795041547, "ultima": "2026-11-18T19:39:07-03:00", "task": "T-510", "parou_em": "revisao"}}
    vps = {"g@g.us": grupo, "_propagar": {"ultima_ts": 1795206621, "ultima": "2026-11-20T17:30:21-03:00", "task": "T-504", "parou_em": "revisao"},
           "p@s.whatsapp.net": {"ultimo_ts": 1794606536, "ids": ["2A1A"], "puxado_em": "2026-11-20T17:24:57-03:00", "nome": "Pessoa",
                                "contexto_ts": 1794606536, "contexto_em": "2026-11-20T17:25:13-03:00"}}
    pc = {"g@g.us": grupo, "_propagar": base["_propagar"],
          "p@s.whatsapp.net": {"ultimo_ts": 1794606536, "ids": ["2A1A"], "puxado_em": "2026-11-20T17:27:10-03:00", "nome": "Pessoa"}}
    m = S.mesclar_estado(vps, pc)
    caso("estado de captura: a conversa que as duas pontas puxaram fica com o contexto já propagado e a puxada mais recente",
         m["p@s.whatsapp.net"].get("contexto_ts") == 1794606536 and m["p@s.whatsapp.net"]["puxado_em"] == "2026-11-20T17:27:10-03:00"
         and m["p@s.whatsapp.net"]["ids"] == ["2A1A"], str(m["p@s.whatsapp.net"]))
    caso("estado de captura: o cursor da propagação nunca volta (vence a ponta mais adiantada)",
         m["_propagar"]["task"] == "T-504" and m["_propagar"]["ultima_ts"] == 1795206621 and S.mesclar_estado(pc, vps)["_propagar"]["task"] == "T-504")
    caso("estado de captura: a ordem das pontas não muda o resultado", S.mesclar_estado(vps, pc) == S.mesclar_estado(pc, vps),
         str(S.mesclar_estado(pc, vps)))
    caso("estado de captura: chave que só uma ponta tem entra, e lista vira união",
         S.mesclar_estado({"a": {"ultimo_ts": 5, "ids": ["x"]}}, {"a": {"ultimo_ts": 9, "ids": ["y"]}, "b": {"ultimo_ts": 1}})
         == {"a": {"ultimo_ts": 9, "ids": ["x", "y"]}, "b": {"ultimo_ts": 1}})
    caso("estado de captura: só o `.estado.json` de `01 - contexto/` entra na regra",
         S.eh_estado_de_captura("clientes/X/01 - contexto/Evolution/.estado.json") and not S.eh_estado_de_captura("clientes/X/.estado.json")
         and not S.eh_estado_de_captura("clientes/X/01 - contexto/Evolution/mapa.json"))
    # de ponta a ponta: B (a outra máquina) publica a versão dela; A tem a sua; a sincronia de A resolve e publica
    EST = "clientes/X/01 - contexto/Evolution/.estado.json"
    esc(A, EST, json.dumps(base, indent=1) + "\n")
    sinc(A)
    g(d, "clone", "-q", os.path.join(d, "remoto.git"), "B")
    B = os.path.join(d, "B")
    esc(B, EST, json.dumps(pc, indent=1) + "\n")
    g(B, "add", "-A")
    g(B, "commit", "-q", "-m", "pc")
    g(B, "push", "-q", "origin", "HEAD:main")
    esc(A, EST, json.dumps(vps, indent=1) + "\n")
    r = sinc(A)
    fim = json.loads(no_head(A, EST) or "{}")
    caso("estado de captura: o conflito entre as duas máquinas se resolve sozinho na sincronia e chega à main",
         fim == S.mesclar_estado(vps, pc) and g(A, "rev-parse", "HEAD").strip() == g(d + "/remoto.git", "rev-parse", "main").strip(), r.stdout[-300:] + r.stderr[-300:])
finally:
    shutil.rmtree(d, ignore_errors=True)

ruim = [(n, e) for n, e in res if e]
for n, e in res:
    print(("✅ " if not e else "🔴 ") + n + ("" if not e else f" · {e}"))
print(f"\n{len(res) - len(ruim)}/{len(res)} casos verdes")
sys.exit(1 if ruim else 0)
