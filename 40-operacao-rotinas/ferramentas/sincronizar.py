#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sincronizar.py — CLAUDE.md §11.6, mecanizado.

Uma operação, igual no local (Windows) e na nuvem (sessão web, branch claude/...):
  1. commita tudo o que mudou na pasta (git add -A)
  2. traz a main do GitHub e mescla no ponto atual (merge, nunca rebase)
  3. regenera o AGENTS.md (título próprio, linha de espelho e restante do CLAUDE.md vigente)
  4. publica: HEAD → main  (e HEAD → a própria branch, se não for a main)

Conflitos:
  AGENTS.md           → resolvido sozinho (é gerado: regenera do CLAUDE.md mesclado)
  logs append-only    → união de linhas (LOGS_APPEND_ONLY: GASTO.jsonl e *.jsonl de tarefas/log/ e tokens/)
  registro por rodada → as duas versões, a da outra ponta no fim (LOGS_JUNTAR: tarefas/log/RODADA-*.md)
  qualquer outro      → a mescla é desfeita, nada se perde, e o conflito é reportado

  5. repositórios vivos de cliente: para cada um listado em
     clientes/<Conta>/[<pasta>/]repositorios.json → respeita .em-andamento, clona se faltar, acerta o remoto,
     copia as ferramentas de 90-templates/repo-cliente/ferramentas/ e roda o sincronizar.py dele
     (vetos de dado sensível, commit, mescla, publicação). Falha num deles não para a Governança.

Rodado pelos hooks do .claude/settings.json (SessionStart e Stop) e à mão:
  python 40-operacao-rotinas/ferramentas/sincronizar.py [-m "mensagem"]
  --hook   modo hook: lê o JSON do Claude Code no stdin; em conflito no Stop,
           sai com código 2 para o Claude resolver (uma vez — sem laço)
  --sem-push   commita e mescla, mas não publica
  --forcar-repo NOME   modo exclusivo: publica só o repositório indicado, depois de retirado o .em-andamento
"""
import io, json, os, subprocess, sys, time, socket
from datetime import datetime
from pathlib import Path
from stat import S_ISREG

# console do Windows em cp1252 quebrava no "✅" do print final, depois do push feito (mesmo conserto do verificar-propagacao.py)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AUTO = {"AGENTS.md"}
NOTA_ESPELHO = (
    "> Espelho do CLAUDE.md, para agentes que leem AGENTS.md (Codex e equivalentes). "
    "Mesmo kernel; em divergência, regenera-se a partir do CLAUDE.md."
).encode("utf-8")
# Logs append-only, escritos por mais de uma máquina (PC, VPS, nuvem): conflito se resolve por união de linhas.
# Lista explícita aqui; nunca merge=union no .gitattributes (duplica o STATUS.md, CRLF x LF).
LOGS_APPEND_ONLY = ("40-operacao-rotinas/tarefas/log/GASTO.jsonl",)
LOGS_APPEND_PREFIXOS = (("40-operacao-rotinas/tarefas/log/", ".jsonl"), ("40-operacao-rotinas/tokens/", ".jsonl"))
# Registro de rodada do despachante: duas máquinas gravavam o mesmo RODADA-AAAA-MM-DD-HHMM.md na mesma hora e a
# mescla abortava, deixando um dos clones atrás da main. O nome agora leva a máquina (despachar.py); isto é a rede:
# o conflito mantém as duas versões, a da outra ponta acrescentada no fim. Não é união de linhas (linha igual é dado).
LOGS_JUNTAR = (("40-operacao-rotinas/tarefas/log/RODADA-", ".md"),)
# Estado de uma máquina só. O .gitignore impede a entrada; isto tira o que já entrou (o .lock publicado
# travaria o despachante da outra máquina). O arquivo local fica: só sai do índice.
NUNCA_NO_GIT = ("40-operacao-rotinas/tarefas/.lock",)


def git(*args, ok=False):
    r = subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0 and not ok:
        raise RuntimeError(f"git {' '.join(args)}: {(r.stderr or r.stdout).strip()[-800:]}")
    return r


def espelho_agents(claude):
    """Espelha o kernel sem alterar os bytes do corpo nem a quebra de linha."""
    titulo, separador, corpo = claude.partition(b"\n")
    if not separador or not titulo.startswith(b"# CLAUDE.md ") or not corpo:
        return None
    quebra = b"\r\n" if titulo.endswith(b"\r") else b"\n"
    titulo = titulo.replace(b"CLAUDE.md", b"AGENTS.md", 1)
    return titulo + separador + NOTA_ESPELHO + quebra + corpo


def regenerar_agents():
    raiz = Path(RAIZ)
    claude = raiz / "CLAUDE.md"
    agents = raiz / "AGENTS.md"
    if not claude.is_file():
        return False
    novo = espelho_agents(claude.read_bytes())
    if novo is None or (agents.is_file() and agents.read_bytes() == novo):
        return False
    agents.write_bytes(novo)
    return True


def commitar(msg):
    git("add", "-A")
    git("rm", "-q", "--cached", "--ignore-unmatch", *NUNCA_NO_GIT)
    if git("diff", "--cached", "--quiet", ok=True).returncode != 0:
        git("commit", "-q", "-m", msg)
        return True
    return False


def eh_log_append_only(f):
    if f in LOGS_APPEND_ONLY:
        return True
    return any(f.startswith(pre) and f.endswith(suf) for pre, suf in LOGS_APPEND_PREFIXOS)



def eh_log_juntar(f):
    return any(f.startswith(pre) and f.endswith(suf) and "/" not in f[len(pre):] for pre, suf in LOGS_JUNTAR)


def juntar_versoes(f):
    """Conflito em registro de rodada: a nossa versão inteira e, no fim, a da outra ponta (se trouxer algo que a nossa
    não tem). Lado ausente (apagado numa ponta) fica com o que existe. Preserva o fim de linha."""
    def estagio(n):
        r = subprocess.run(["git", "show", f":{n}:{f}"], cwd=RAIZ, capture_output=True)
        return r.stdout if r.returncode == 0 else b""
    ours, theirs = estagio(2), estagio(3)
    eol = b"\r\n" if b"\r\n" in (ours or theirs) else b"\n"
    o = ours.replace(b"\r\n", b"\n").rstrip(b"\n")
    t = theirs.replace(b"\r\n", b"\n").rstrip(b"\n")
    if not t or t in o:
        corpo = o
    elif not o or o in t:
        corpo = t
    else:
        corpo = o + b"\n\n" + t
    with open(os.path.join(RAIZ, f), "wb") as fh:
        fh.write((corpo + b"\n").replace(b"\n", eol) if corpo else b"")
    git("add", "--", f)


def unir_log(f):
    """Resolve conflito de log append-only: linhas de ours + as de theirs que não estão em ours. Preserva o fim de linha."""
    def estagio(n):
        r = subprocess.run(["git", "show", f":{n}:{f}"], cwd=RAIZ, capture_output=True)
        return r.stdout if r.returncode == 0 else b""
    ours, theirs = estagio(2), estagio(3)
    eol = b"\r\n" if b"\r\n" in (ours or theirs) else b"\n"
    lo = [l for l in ours.replace(b"\r\n", b"\n").split(b"\n") if l.strip()]
    lt = [l for l in theirs.replace(b"\r\n", b"\n").split(b"\n") if l.strip()]
    vistos = set(lo)
    saida = list(lo)
    for l in lt:
        if l not in vistos:
            vistos.add(l)
            saida.append(l)
    with open(os.path.join(RAIZ, f), "wb") as fh:
        fh.write(eol.join(saida) + eol if saida else b"")
    git("add", "--", f)


def mesclar_main():
    """Mescla origin/main no HEAD. Devolve lista de conflitos não resolvíveis (vazia = ok)."""
    git("fetch", "-q", "origin", "main")
    if git("merge-base", "--is-ancestor", "origin/main", "HEAD", ok=True).returncode == 0:
        return []
    r = git("merge", "--no-edit", "-q", "origin/main", ok=True)
    if r.returncode == 0:
        return []
    conflitos = [l for l in git("-c", "core.quotepath=false", "diff", "--name-only", "--diff-filter=U").stdout.splitlines() if l]
    for f in [f for f in conflitos if eh_log_append_only(f)]:
        unir_log(f)
    for f in [f for f in conflitos if eh_log_juntar(f)]:
        juntar_versoes(f)
    duros = [f for f in conflitos if f not in AUTO and not eh_log_append_only(f) and not eh_log_juntar(f)]
    if duros:
        git("merge", "--abort", ok=True)
        return duros
    regenerar_agents()
    git("add", "-A")
    git("commit", "-q", "--no-edit")
    return []


FERRAMENTAS_CLIENTE = os.path.join(RAIZ, "90-templates", "repo-cliente", "ferramentas")
SEM_PROMPT = dict(os.environ, GIT_TERMINAL_PROMPT="0")


def _copiar_se_mudou(origem, destino):
    novo = open(origem, "rb").read()
    if os.path.exists(destino) and open(destino, "rb").read() == novo:
        return False
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    open(destino, "wb").write(novo)
    return True


def repos_de_cliente():
    """Os repositórios vivos (§11.6): clientes/<Conta>/[<pasta>/]repositorios.json e parceiros/<Parceiro>/[<pasta>/]repositorios.json."""
    import glob
    achados = []
    # também os de parceiro (parceiros/<Parceiro>/repositorios.json)
    for padrao in ("clientes/*/repositorios.json", "clientes/*/*/repositorios.json",
                   "parceiros/*/repositorios.json", "parceiros/*/*/repositorios.json"):
        for j in sorted(glob.glob(os.path.join(RAIZ, padrao))):
            try:
                dados = json.load(io.open(j, encoding="utf-8"))
            except Exception as e:
                achados.append((None, {"nome": os.path.relpath(j, RAIZ), "erro": str(e)}))
                continue
            for r in dados.get("repos", []):
                achados.append((os.path.dirname(j), r))
    return achados


def aviso_em_andamento(pasta):
    """Marcador .em-andamento na raiz do repo vivo: alguém está trabalhando nele; a sincronia pula esse repo."""
    marcador = Path(pasta) / ".em-andamento"
    try:
        estado = marcador.lstat()
    except FileNotFoundError:
        return None
    except OSError:
        return ".em-andamento não pôde ser verificado; dono e idade desconhecidos"

    agora = time.time()
    dono = "desconhecido"
    desde = estado.st_mtime
    detalhe = ""
    try:
        if not S_ISREG(estado.st_mode):
            raise ValueError("esperado um arquivo regular")
        dados = json.loads(marcador.read_text(encoding="utf-8"))
        dono = " ".join(dados["quem"].split()) or dono
        inicio = datetime.fromisoformat(dados["desde"].replace("Z", "+00:00"))
        if inicio.utcoffset() is None:
            raise ValueError("desde exige fuso horário")
        desde = inicio.timestamp()
    except (AttributeError, KeyError, OSError, OverflowError, TypeError, ValueError):
        detalhe = " (marcador inválido ou ilegível; idade pela data do arquivo)"
    idade = max(0, agora - desde)
    horas, minutos = divmod(int(idade // 60), 60)
    velho = " — marcador velho (>12 h)" if idade > 12 * 3600 else ""
    return f".em-andamento de {dono}, idade {horas} h {minutos:02d} min{velho}{detalhe}"


def sincronizar_repos_cliente(carimbo, onde, sem_push=False, somente_repo=None):
    linhas = []
    repos = repos_de_cliente()
    if somente_repo is not None:
        repos = [(base, r) for base, r in repos
                 if base is not None and (r.get("nome") or r.get("pasta")) == somente_repo]
        if not repos:
            raise RuntimeError(f"repositório não encontrado: {somente_repo}")
        if len(repos) > 1:
            raise RuntimeError(f"nome de repositório ambíguo: {somente_repo}")
    for base, r in repos:
        nome = r.get("nome") or r.get("pasta", "?")
        try:
            if base is None:
                raise RuntimeError(f"registro ilegível: {r.get('erro')}")
            pasta = os.path.join(base, r["pasta"])
            aviso = aviso_em_andamento(pasta)
            if aviso is not None:
                if somente_repo is not None:
                    raise RuntimeError(f"{aviso}; o dono deve retirar o marcador ao encerrar a tarefa")
                linhas.append(f"   ↳ {nome}: pulado — {aviso}")
                continue
            rel = os.path.relpath(pasta, RAIZ).replace("\\", "/")
            if git("check-ignore", "-q", rel + "/", ok=True).returncode != 0:
                raise RuntimeError(f"{rel}/ não está no .gitignore da Governança: pulado, para não virar gitlink")
            if not os.path.isdir(os.path.join(pasta, ".git")):
                c = subprocess.run(["git", "clone", "-q", r["remoto"], pasta], capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", env=SEM_PROMPT, timeout=180)
                if c.returncode != 0:
                    raise RuntimeError("clone falhou: " + (c.stderr or "").strip()[-200:])
            atual = subprocess.run(["git", "remote", "get-url", "origin"], cwd=pasta, capture_output=True,
                                   text=True, encoding="utf-8").stdout.strip()
            if r.get("remoto") and atual != r["remoto"]:
                # só troca quando o endereço novo responde: transferência aceita e convite de colaborador aceito
                novo = subprocess.run(["git", "ls-remote", "--exit-code", "-q", r["remoto"], "HEAD"], cwd=pasta,
                                      capture_output=True, text=True, env=SEM_PROMPT, timeout=60)
                if novo.returncode == 0:
                    subprocess.run(["git", "remote", "set-url", "origin", r["remoto"]], cwd=pasta, check=True)
                    linhas.append(f"   ↳ {nome}: remoto trocado para {r['remoto']}")
                else:
                    linhas.append(f"   ↳ {nome}: remoto novo ainda sem acesso (transferência ou convite pendente); seguindo em {atual}")
            ferr = os.path.join(pasta, r.get("ferramentas", "ferramentas"))
            for arq in ("sincronizar.py", "verificar.py", "backup.py", "versionar.py", "README.md"):
                _copiar_se_mudou(os.path.join(FERRAMENTAS_CLIENTE, arq), os.path.join(ferr, arq))
            # a barra de consumo e o painel de agentes do Claude Code (cli/), instalados só a pedido
            cli = os.path.join(FERRAMENTAS_CLIENTE, "cli")
            for dirpath, _, nomes in os.walk(cli):
                for n in nomes:
                    if n.endswith((".pyc",)) or "__pycache__" in dirpath:
                        continue
                    origem = os.path.join(dirpath, n)
                    destino = os.path.join(ferr, "cli", os.path.relpath(origem, cli))
                    os.makedirs(os.path.dirname(destino), exist_ok=True)
                    _copiar_se_mudou(origem, destino)
            cfg = os.path.join(pasta, ".claude", "settings.json")
            if not os.path.exists(cfg):
                modelo = io.open(os.path.join(FERRAMENTAS_CLIENTE, "settings.modelo.json"), encoding="utf-8").read()
                os.makedirs(os.path.dirname(cfg), exist_ok=True)
                io.open(cfg, "w", encoding="utf-8", newline="\n").write(
                    modelo.replace("{FERRAMENTAS}", r.get("ferramentas", "ferramentas")))
            # o que a Governança publica num repo vivo é mudança nossa (VERSOES.md e commit "· por Continuum")
            cmd = [sys.executable, os.path.join(ferr, "sincronizar.py"), "-m", f"sync ({onde}): {carimbo}", "--autor", "Continuum"]
            if sem_push:
                cmd.append("--sem-push")
            p = subprocess.run(cmd, cwd=pasta, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", env=dict(SEM_PROMPT, PYTHONUTF8="1"), timeout=150)
            saida = [l for l in ((p.stdout or "") + (p.stderr or "")).strip().splitlines() if l.strip()]
            if somente_repo is not None and p.returncode:
                raise RuntimeError(" ".join(saida[-6:]) or f"sincronizador saiu com código {p.returncode}")
            linhas.append(f"   ↳ {nome}: " + (" ".join(saida[-6:]) if p.returncode else (saida[-1] if saida else "sem saída")))
        except Exception as e:
            if somente_repo is not None:
                raise RuntimeError(f"{nome}: {e}") from e
            linhas.append(f"   ↳ ⚠️ {nome}: {e}")
    return linhas


def main():
    if sys.argv[1:2] == ["--forcar-repo"]:
        # modo exclusivo: publica só o repo indicado, sem tocar a Governança
        if len(sys.argv) != 3 or not sys.argv[2].strip() or sys.argv[2].startswith("-"):
            sys.exit("sincronizar.py: use --forcar-repo NOME sem outras opções")
        if os.environ.get("SINCRONIZAR_SEM_CLIENTES"):
            sys.exit("repositórios de cliente pulados nesta máquina (SINCRONIZAR_SEM_CLIENTES)")
        carimbo = time.strftime("%d/%m/%Y %H:%M")
        try:
            for linha in sincronizar_repos_cliente(carimbo, socket.gethostname(), somente_repo=sys.argv[2]):
                print(linha)
        except RuntimeError as exc:
            sys.exit(f"sincronizar: {exc}")
        return
    hook = "--hook" in sys.argv
    # worker do despachante com --sem-sync: quem sincroniza é quem o chamou. O hook publicava a trava e a task no meio da execução.
    if hook and os.environ.get("SINCRONIZAR_PULAR"):
        print("sincronia a cargo de quem chamou o worker (SINCRONIZAR_PULAR)")
        return
    sem_push = "--sem-push" in sys.argv
    msg = None
    if "-m" in sys.argv:
        msg = sys.argv[sys.argv.index("-m") + 1]
    evento, repetido = {}, False
    if hook:
        try:
            evento = json.load(sys.stdin)
        except Exception:
            evento = {}
        repetido = bool(evento.get("stop_hook_active"))

    if os.name == "nt":
        git("config", "core.fileMode", "false", ok=True)

    ramo = git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    onde = "nuvem" if ramo.startswith("claude/") else socket.gethostname()
    carimbo = time.strftime("%d/%m/%Y %H:%M")
    try:
        if git("rev-parse", "-q", "--verify", "MERGE_HEAD", ok=True).returncode == 0:
            raise RuntimeError("há uma mescla em andamento — resolva os conflitos e rode de novo")
        commitar(msg or f"sync ({onde}): {carimbo}")
        duros = mesclar_main()
        if duros:
            txt = ("🔴 sincronizar: conflito com a main em " + ", ".join(duros) +
                   ". A mescla foi desfeita e nada se perdeu. Resolver: `git merge origin/main`, "
                   "editar os arquivos (manter as duas versões quando ambas forem válidas), "
                   "`git add -A`, `git commit`, e rodar o sincronizar.py de novo.")
            print(txt, file=sys.stderr)
            if hook and evento.get("hook_event_name") == "Stop" and not repetido:
                sys.exit(2)
            sys.exit(0 if hook else 1)
        if regenerar_agents():
            commitar(f"AGENTS.md regenerado ({onde}): {carimbo}")
        if not sem_push:
            for tentativa in range(3):
                r = git("push", "-q", "origin", "HEAD:main", ok=True)
                if r.returncode == 0:
                    break
                if mesclar_main():
                    raise RuntimeError("main mudou durante o push e gerou conflito")
            else:
                raise RuntimeError("push para a main recusado: " + r.stderr.strip()[-300:])
            if ramo not in ("main", "HEAD"):
                git("push", "-q", "-u", "origin", f"HEAD:{ramo}", ok=True)
        print(f"✅ sincronizado ({onde}, {ramo} → main) {carimbo}")
    except RuntimeError as e:
        print(f"🔴 sincronizar: {e}", file=sys.stderr)
        sys.exit(0 if hook else 1)
    finally:
        try:
            if os.environ.get("SINCRONIZAR_SEM_CLIENTES"):   # numa máquina sem credencial para os repos de cliente
                raise RuntimeError("pulados nesta máquina (SINCRONIZAR_SEM_CLIENTES)")
            for linha in sincronizar_repos_cliente(carimbo, onde, sem_push):
                print(linha)
        except Exception as e:   # repo de cliente nunca derruba a sincronia da Governança
            print(f"   ↳ ⚠️ repositórios de cliente: {e}")


if __name__ == "__main__":
    main()
