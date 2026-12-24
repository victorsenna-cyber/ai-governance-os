"""Timer da VPS. Publica a main em checkout dedicado e grava recibos locais para o vigia."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tempfile
from zoneinfo import ZoneInfo

import campanha


PAINEIS = {"projetos-painel": "painel-projetos.py", "financas-painel": "financas-painel.py"}
AGENDA = "agenda-pdfs"
CAMPANHA = "disparo-campanha"
ROTINAS = (*PAINEIS, AGENDA, CAMPANHA)
FERRAMENTAS = Path("40-operacao-rotinas/ferramentas")


def git(repo, *args, entrada=None):
    return subprocess.run(["git", "-C", str(repo), *args], input=entrada, capture_output=True,
                          timeout=300, check=True).stdout


def fonte(repo):
    # O instalador fornece um clone exclusivo; o executor nunca troca a revisão do clone de trabalho da casa.
    if not (repo / ".git").is_dir():
        raise ValueError("clone_dedicado_ausente")
    git(repo, "fetch", "--quiet", "--no-tags", "origin", "+refs/heads/main:refs/remotes/origin/main")
    sha = git(repo, "rev-parse", "--verify", "refs/remotes/origin/main^{commit}").decode().strip()
    padroes = Path(__file__).with_name("fontes.sparse").read_bytes()
    git(repo, "sparse-checkout", "set", "--no-cone", "--stdin", entrada=padroes)
    git(repo, "checkout", "--quiet", "--detach", sha)
    if git(repo, "status", "--porcelain", "--untracked-files=all"):
        raise ValueError("clone_dedicado_divergente")
    return sha


def gravar(p, doc):
    with tempfile.NamedTemporaryFile("w", dir=p.parent, encoding="utf-8", delete=False) as f:
        tmp = Path(f.name)
        try:
            json.dump(doc, f, ensure_ascii=False, sort_keys=True)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.chmod(tmp, 0o640)
        os.replace(tmp, p)
        if os.name == "posix":
            fd = os.open(p.parent, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
    finally:
        tmp.unlink(missing_ok=True)


def ler(p):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def conferir_pdfs(repo):
    def pdf(n):
        partes = PurePosixPath(n).parts
        return len(partes) >= 4 and partes[2] == "00 - roteiros calls" and n.endswith(".pdf")

    entradas = git(repo, "ls-tree", "-rz", "HEAD", "--", "clientes", "parceiros")
    esperados = set()
    for linha in entradas.split(b"\0"):
        if linha:
            meta, nome = linha.split(b"\t", 1)
            nome = nome.decode("utf-8")
            if pdf(nome):
                if meta.split()[0] not in (b"100644", b"100755"):
                    raise ValueError("pdf_fora_da_arvore_regular")
                esperados.add(nome)
    locais = {p.relative_to(repo).as_posix() for pasta in ("clientes", "parceiros")
              for p in (repo / pasta).glob("*/00 - roteiros calls/**/*.pdf")}
    if locais != esperados:
        raise ValueError("indice_pdf_incompleto")
    for nome in esperados:
        with (repo / nome).open("rb") as f:
            if f.read(4) != b"%PDF":
                raise ValueError("pdf_ausente_ou_ponteiro")


def mudou(repo, nome, anterior, sha):
    if anterior == sha:
        return False
    filtros = json.loads(Path(__file__).with_name("entradas.json").read_text(encoding="utf-8"))[nome]
    try:
        git(repo, "diff", "--quiet", anterior, sha, "--", *[":(glob)" + f for f in filtros])
    except subprocess.CalledProcessError as exc:
        if exc.returncode == 1:
            return True
        # Uma revisão antiga expurgada exige republicação integral pelo publicador idempotente.
        if exc.returncode == 128:
            return True
        raise
    return False


def publicar(repo, nome, sha):
    chaves = ["FINANCAS_SYNC_TOKEN"]
    if nome in PAINEIS:
        chaves += ["FINANCAS_SUPABASE_URL", "FINANCAS_SUPABASE_KEY"]
    if not all(os.environ.get(k, "").strip() for k in chaves):
        raise ValueError("credencial_do_publicador_ausente")
    if nome == AGENDA:
        conferir_pdfs(repo)  # O destino remove do bucket as entradas ausentes do índice.
    script = PAINEIS.get(nome, "agenda_pdfs.py")
    cmd = [sys.executable, "-B", "-X", "utf8", str(repo / FERRAMENTAS / script)]
    if nome in PAINEIS:
        cmd.append("--publicar")
    env = dict(os.environ, GITHUB_SHA=sha, PYTHONDONTWRITEBYTECODE="1", TZ="America/Sao_Paulo")
    env.pop("ROTINA_CAMPANHA_TOKEN", None)
    subprocess.run(cmd, cwd=repo, env=env, check=True, timeout=600,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def ciclo(estado, agora):
    repo = estado / "fonte"
    em = agora.astimezone(timezone.utc).isoformat(timespec="seconds")
    dia = agora.astimezone(ZoneInfo("America/Sao_Paulo")).date().isoformat()
    try:
        sha = fonte(repo)
    except (OSError, ValueError, subprocess.SubprocessError):
        sha = None
    falhou = False
    for nome in ROTINAS:
        p = estado / (nome + ".json")
        try:
            ultimo = ler(p).get("ultimo_sucesso")
            anterior = ultimo["revisao"] if ultimo else None
            recibo = dict(rotina=nome, revisao=sha, revisao_anterior=anterior, em=em, ultimo_sucesso=ultimo)
            try:
                if nome == CAMPANHA and os.environ.get("PUBLICACOES_CAMPANHA_ATIVA") != "1":
                    campanha.desarmar(estado, sha, gravar, ler)
                    recibo.update(estado="desligado_por_decisao")
                elif sha is None:
                    raise ValueError("main_indisponivel")
                elif nome == CAMPANHA:
                    recibo.update(campanha.ciclo(repo, estado, sha, em, git, gravar, ler))
                elif (ultimo and (nome == AGENDA or ultimo.get("dia") == dia)
                      and not mudou(repo, nome, anterior, sha)):
                    recibo.update(estado="sem_mudanca")
                else:
                    publicar(repo, nome, sha)
                    recibo.update(estado="ok")
                if nome == CAMPANHA:
                    aceite = ler(estado / campanha.LIVRO).get("ultimo_aceite")
                    if aceite:
                        recibo["ultimo_sucesso"] = {k: aceite[k] for k in
                            ("em", "operacao", "http", "retorno_sha256", "prova_sha256") if k in aceite}
                        recibo["ultimo_sucesso"].update(revisao=aceite["ate"], revisao_anterior=aceite["de"])
                elif recibo["estado"] == "ok":
                    recibo["ultimo_sucesso"] = dict(revisao=sha, revisao_anterior=anterior, em=em, dia=dia)
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                motivo = str(exc) if type(exc) is ValueError and str(exc).isascii() and str(exc).isidentifier() else type(exc).__name__
                recibo.update(estado="erro", motivo=motivo)
            gravar(p, recibo)
            falhou |= recibo["estado"] in {"erro", "aguarda_conciliacao"}
        except (OSError, TypeError, KeyError, ValueError):
            falhou = True
            print(f"{nome}: recibo local indisponível", file=sys.stderr)
    return int(falhou)


def main():
    import fcntl
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--estado", type=Path, default=Path("/var/lib/publicacoes-casa"))
    p.add_argument("--conciliar", choices=("aceito", "dispensado"))
    p.add_argument("--operacao")
    p.add_argument("--prova-sha256")
    args = p.parse_args()
    if any((args.conciliar, args.operacao, args.prova_sha256)) and not all((args.conciliar, args.operacao, args.prova_sha256)):
        p.error("a conciliação exige decisão, operação e SHA-256 da prova")
    estado = args.estado.resolve()
    with (estado / "publicacoes.lock").open("a") as trava:
        fcntl.flock(trava, fcntl.LOCK_EX)
        agora = datetime.now(timezone.utc)
        if args.conciliar:
            campanha.conciliar(estado, args.operacao, args.conciliar, args.prova_sha256,
                               agora.isoformat(timespec="seconds"), gravar, ler)
            return 0
        return ciclo(estado, agora)


if __name__ == "__main__":
    raise SystemExit(main())
