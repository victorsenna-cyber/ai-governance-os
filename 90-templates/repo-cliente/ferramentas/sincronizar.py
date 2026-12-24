#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sincronizar.py — a sincronia deste repositório com o GitHub, igual à da Governança.

🔴 Não editar aqui. A fonte é a Governança, `90-templates/repo-cliente/ferramentas/`,
e o sincronizar da Governança copia a versão nova para cá a cada rodada.

Uma operação, igual em qualquer computador:
  1. confere dado sensível (verificar.py, vetos): achou → não publica nada e diz onde está
  2. commita tudo o que mudou na pasta (git add -A)
  3. traz a main do GitHub e mescla no ponto atual (merge, nunca rebase)
  4. publica: HEAD → main

Conflito: a mescla é desfeita, nada se perde, e o aviso diz o que fazer.

Backup (10/11/2026): antes de juntar com o GitHub e depois de publicar, o backup.py guarda o estado numa cópia
fora da pasta, neste computador (<pasta do usuário>/Backups-repositorios/). Falha no backup nunca para a sincronia.

Versão do kernel (13/11/2026): antes do commit, o versionar.py confere se mudou arquivo de estrutura e, se a
sessão não escreveu a entrada em VERSOES.md, abre a entrada com os arquivos e o autor. O autor vai também na
mensagem do commit ("· por <autor>"): `--autor Continuum` quando quem roda é a Governança Continuum; sem ele,
o dono do repositório (`.versionamento.json`).

Roda sozinho pelos hooks de `.claude/settings.json` (ao abrir e ao fechar a conversa no Claude) e à mão:
  python <este arquivo> [-m "mensagem"] [--hook] [--sem-push] [--autor <nome>]
"""
import json, os, socket, subprocess, sys, time

for fluxo in (sys.stdout, sys.stderr):
    if hasattr(fluxo, "reconfigure"):
        fluxo.reconfigure(encoding="utf-8")

sys.dont_write_bytecode = True   # o import do verificar não deixa __pycache__ para trás (subiu ao GitHub em 30/10/2026)
AQUI = os.path.dirname(os.path.abspath(__file__))
AMBIENTE = dict(os.environ, GIT_TERMINAL_PROMPT="0")   # hook nunca fica parado esperando senha
IGNORAR = ["__pycache__/", "*.pyc", "/.em-andamento"]


def _raiz():
    r = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=AQUI, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", env=AMBIENTE)
    return r.stdout.strip() if r.returncode == 0 else ""


RAIZ = _raiz()


def dentro_da_casa(raiz=None):
    """A raiz do git é a da Governança Continuum (a pasta deste repositório ainda não tem git próprio)."""
    raiz = RAIZ if raiz is None else raiz
    return bool(raiz) and os.path.exists(os.path.join(raiz, "40-operacao-rotinas", "ferramentas", "verificar-propagacao.py"))


def git(*args, ok=False):
    r = subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=AMBIENTE)
    if r.returncode != 0 and not ok:
        raise RuntimeError(f"git {' '.join(args)}: {(r.stderr or r.stdout).strip()[-600:]}")
    return r


def identidade():
    """Computador sem nome e e-mail no git: o commit sai com o nome da máquina, em vez de falhar."""
    extra = []
    if not git("config", "user.name", ok=True).stdout.strip():
        extra += ["-c", f"user.name={socket.gethostname()}"]
    if not git("config", "user.email", ok=True).stdout.strip():
        extra += ["-c", "user.email=sistema@repositorio.local"]
    return extra


def vetos():
    sys.path.insert(0, AQUI)
    try:
        import verificar
        return verificar.vetos(RAIZ), ""
    except Exception as e:   # sem o gate, publica, mas avisa
        return [], f"⚠️ verificar.py não rodou ({e}); publicado sem conferir dado sensível"


def garantir_ignorados():
    p = os.path.join(RAIZ, ".gitignore")
    t = open(p, encoding="utf-8").read() if os.path.exists(p) else ""
    falta = [l for l in IGNORAR if l not in t.splitlines()]
    if falta:
        with open(p, "a", encoding="utf-8", newline="\n") as f:
            f.write(("\n" if t and not t.endswith("\n") else "") + "\n".join(falta) + "\n")
    git("rm", "-r", "-q", "--cached", "--ignore-unmatch", "*__pycache__*", ok=True)


def versionar(autor):
    """VERSOES.md (versionar.py): abre a versão do kernel que a sessão esqueceu. Falha aqui nunca para a sincronia."""
    try:
        sys.path.insert(0, AQUI)
        import versionar as vs
        ferr = os.path.relpath(AQUI, RAIZ).replace("\\", "/")
        return vs.registrar(RAIZ, autor, ferr)
    except Exception as e:
        return autor or "?", f"⚠️ versionar.py não rodou ({e}); mudança de estrutura sem versão"


def commitar(msg):
    git("add", "-A")
    if git("diff", "--cached", "--quiet", ok=True).returncode != 0:
        git(*identidade(), "commit", "-q", "-m", msg)
        return True
    return False


def mesclar_main():
    """Mescla origin/main no HEAD. Devolve os arquivos em conflito (vazio = ok)."""
    if not git("ls-remote", "--heads", "origin", "main", ok=True).stdout.strip() and git("ls-remote", "--heads", "origin", ok=True).returncode == 0:
        print("   ↳ primeira publicação: o remoto ainda não tem a main; sem fetch nem mescla, o push abaixo a cria")
        return []
    git("fetch", "-q", "origin", "main")
    if git("merge-base", "--is-ancestor", "origin/main", "HEAD", ok=True).returncode == 0:
        return []
    if git(*identidade(), "merge", "--no-edit", "-q", "origin/main", ok=True).returncode == 0:
        return []
    conflitos = [l for l in git("-c", "core.quotepath=false", "diff", "--name-only",
                                "--diff-filter=U").stdout.splitlines() if l]
    git("merge", "--abort", ok=True)
    return conflitos or ["(mescla recusada sem arquivo em conflito)"]


def backup(avisos):
    """Cópia local fora da pasta (backup.py). Em silêncio; o aviso só aparece quando algo foi reescrito ou falhou."""
    try:
        sys.path.insert(0, AQUI)
        import backup as bk
        r = bk.guardar(rz=RAIZ)
        for parte in r.split(" · "):
            if parte.startswith("⚠️") and ("💾 backup: " + parte) not in avisos:
                avisos.append("💾 backup: " + parte)
    except Exception as e:   # sem backup, sincroniza assim mesmo
        if not avisos:
            avisos.append(f"⚠️ backup local não rodou ({e})")


USO = """uso: sincronizar.py [-m "mensagem"] [--hook] [--sem-push] [--autor NOME] [-h|--help]
  -m MENSAGEM    mensagem do commit
  --hook         modo hook: lê o JSON do Claude Code no stdin
  --sem-push     commita e mescla, mas não publica
  --autor NOME   quem pediu a mudança (a Governança Continuum passa --autor Continuum)
  -h, --help     imprime este uso e sai com 0
Argumento desconhecido: imprime este uso e sai com 2, sem commitar nem publicar."""
_FLAGS_SEM_VALOR = ("--hook", "--sem-push")
_FLAGS_COM_VALOR = ("-m", "--autor")


def validar_argv(argv):
    """25/11/2026: a flag desconhecida era ignorada e o script rodava o modo que publica (`--help` commitou e publicou a main da Governança;
    o mesmo vício morava aqui). Devolve (None, "") se os argumentos são válidos; (0, USO) para -h/--help; (2, aviso + USO) para o resto."""
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("-h", "--help"):
            return 0, USO
        if a in _FLAGS_SEM_VALOR:
            i += 1
        elif a in _FLAGS_COM_VALOR:
            if i + 1 >= len(argv):
                return 2, f"sincronizar.py: {a} pede um valor\n" + USO
            i += 2
        else:
            return 2, f"sincronizar.py: argumento desconhecido: {a}\n" + USO
    return None, ""


def main():
    codigo, texto = validar_argv(sys.argv[1:])
    if codigo is not None:
        print(texto, file=sys.stdout if codigo == 0 else sys.stderr)
        sys.exit(codigo)
    hook = "--hook" in sys.argv
    sem_push = "--sem-push" in sys.argv
    msg = sys.argv[sys.argv.index("-m") + 1] if "-m" in sys.argv else None
    # quem pediu a mudança: a Governança Continuum passa --autor Continuum; aqui, vale o dono do .versionamento.json
    autor_pedido = sys.argv[sys.argv.index("--autor") + 1] if "--autor" in sys.argv else None
    evento = {}
    if hook:
        try:
            evento = json.load(sys.stdin)
        except Exception:
            evento = {}
    no_stop = hook and evento.get("hook_event_name") == "Stop" and not evento.get("stop_hook_active")

    def falhar(txt):
        print(txt, file=sys.stderr)
        sys.exit(2 if no_stop else (0 if hook else 1))

    if not RAIZ:
        falhar("🔴 sincronizar: esta pasta não é um repositório git.")
    if dentro_da_casa():
        # 11/11/2026: repo de cliente ainda versionado DENTRO da Governança Continuum (sem git próprio, antes da
        # instalação): a raiz do git é a da casa, e sincronizar daqui publicaria a Governança inteira. Não faz nada.
        print("⏸ sincronizar: esta pasta ainda mora dentro da Governança Continuum, sem git próprio; "
              "quem a publica é o sincronizar da Governança. Nada feito.")
        return
    try:
        os.lstat(os.path.join(RAIZ, ".em-andamento"))
    except FileNotFoundError:
        pass
    except OSError as e:
        falhar(f"sincronizar: não consegui verificar .em-andamento ({e}); repo pulado")
        return
    else:
        print("sincronizar: repo pulado por .em-andamento")
        if not hook:
            sys.exit(1)
        return
    if os.name == "nt":
        git("config", "core.fileMode", "false", ok=True)

    onde = socket.gethostname()
    carimbo = time.strftime("%d/%m/%Y %H:%M", time.gmtime(time.time() - 3 * 3600))   # sempre BSB (a nuvem e a VPS rodam em UTC; 10/11/2026)
    try:
        if git("rev-parse", "-q", "--verify", "MERGE_HEAD", ok=True).returncode == 0:
            raise RuntimeError("há uma mescla em andamento: resolva os conflitos e rode de novo")
        garantir_ignorados()
        achados, aviso = vetos()
        if achados:
            falhar("🔴 sincronizar: nada foi publicado. Há dado sensível que não pode ir para o GitHub:\n"
                   + "\n".join(f"   · {a}" for a in achados[:15])
                   + "\n   Tire o dado do arquivo (ele mora no banco de dados ou com o contador) e rode de novo.")
        if aviso:
            print(aviso)
        autor, aviso_v = versionar(autor_pedido)   # 13/11/2026: mudança de estrutura ganha versão com o autor
        if aviso_v:
            print(aviso_v)
        commitar((msg or f"sync ({onde}): {carimbo}") + f" · por {autor}")
        avisos_bk = []
        backup(avisos_bk)   # o estado daqui, antes de juntar com o GitHub
        duros = mesclar_main()
        if duros:
            falhar("🔴 sincronizar: o GitHub tem mudança que conflita com a daqui em " + ", ".join(duros)
                   + ". A mescla foi desfeita e nada se perdeu. Resolver: `git merge origin/main`, editar os "
                   "arquivos mantendo as duas versões quando ambas valem (em STATUS e DECISOES, as entradas "
                   "das duas pontas, em ordem de data), `git add -A`, `git commit`, e rodar de novo.")
        if not sem_push:
            for _ in range(3):
                r = git("push", "-q", "origin", "HEAD:main", ok=True)
                if r.returncode == 0:
                    break
                if mesclar_main():
                    raise RuntimeError("o GitHub mudou durante a publicação e gerou conflito")
            else:
                raise RuntimeError("publicação recusada: " + (r.stderr or "").strip()[-300:])
        backup(avisos_bk)   # o estado publicado e a main do GitHub como chegou
        for a in avisos_bk:
            print(a)
        print(f"✅ sincronizado ({onde}) {carimbo}")
    except RuntimeError as e:
        print(f"🔴 sincronizar: {e}", file=sys.stderr)
        sys.exit(0 if hook else 1)


if __name__ == "__main__":
    main()
