"""Publica os painéis preparados usando os objetos do clone em modo de leitura."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sem_janela  # noqa: F401  (no PC, todo filho sem janela)


PASTA_REPO = "40-operacao-rotinas/vigia-rotinas"
NOME = re.compile(r"PAINEL-[0-9]{4}-[0-9]{2}-[0-9]{2}\.md")
MAIN = "refs/heads/main"


class PontaPendente(RuntimeError):
    """A sincronia ainda precisa trazer a ponta remota para o clone."""


def _entradas(git, arvore):
    entradas = {}
    if arvore:
        for registro in git("ls-tree", "-z", arvore).split(b"\0"):
            if registro:
                cabecalho, nome = registro.split(b"\t", 1)
                entradas[nome] = cabecalho
    return entradas


def _montar(git, entradas):
    registros = (cabecalho + b"\t" + nome + b"\0" for nome, cabecalho in entradas.items())
    return git("mktree", "-z", "--missing", entrada=b"".join(registros)).strip()


def publicar(caixa, repositorio):
    arquivos = sorted(p for p in caixa.glob("PAINEL-*.md") if NOME.fullmatch(p.name))
    if not arquivos:
        return 0
    if any(p.is_symlink() or not p.is_file() for p in arquivos):
        raise ValueError("painel fora da caixa")
    repositorio = repositorio.resolve()
    if not (repositorio / "objects/info/alternates").is_file():
        raise ValueError("configure a leitura dos objetos do clone no bare do publicador")
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1")

    def git(*args, entrada=None):
        return subprocess.run(["git", "--git-dir", str(repositorio), *args], cwd=caixa, input=entrada,
                              capture_output=True, env=env, timeout=120, check=True).stdout

    if git("rev-parse", "--is-bare-repository").strip() != b"true":
        raise ValueError("a publicação exige repositório bare")
    chaves = git("config", "--name-only", "--list").lower().splitlines()
    if any(c == b"extensions.partialclone" or c.endswith((b".promisor", b".partialclonefilter")) for c in chaves):
        raise ValueError("prepare o bare sem configuração de clone parcial")

    ponta, ref = git("ls-remote", "--refs", "--exit-code", "origin", MAIN).strip().split(b"\t")
    if ref != MAIN.encode() or not re.fullmatch(rb"[0-9a-f]{40}|[0-9a-f]{64}", ponta):
        raise ValueError("resposta inesperada ao consultar a main")
    if git("cat-file", "--batch-check=%(objecttype)", entrada=ponta + b"\n").strip() != b"commit":
        raise PontaPendente("main remota ainda ausente no clone. Aguardando a sincronia.")

    base = ponta.decode("ascii")
    arvore = git("rev-parse", base + "^{tree}").strip()
    ancestrais = []
    for parte in PASTA_REPO.encode().split(b"/"):
        entradas = _entradas(git, arvore)
        ancestrais.append((entradas, parte))
        filho = entradas.get(parte)
        if filho and not filho.startswith(b"040000 tree "):
            raise ValueError("o caminho dos painéis atravessa uma entrada que não é diretório")
        arvore = filho.split()[-1] if filho else None
    paineis = _entradas(git, arvore)

    nomes = [p.name.encode("ascii") for p in arquivos]
    hashes = git("hash-object", "--no-filters", "--stdin-paths", entrada=b"\n".join(nomes) + b"\n").splitlines()
    pai = base
    feitos = 0
    for arquivo, nome, esperado in zip(arquivos, nomes, hashes, strict=True):
        anterior = paineis.get(nome)
        if anterior and not anterior.startswith(b"100644 blob "):
            raise ValueError("o destino do painel não é um arquivo regular 100644")
        prefixo = b"100644 blob "
        if anterior == prefixo + esperado:
            continue
        # O avisador pode substituir a fotografia entre a comparação e esta leitura.
        blob = git("hash-object", "-w", "--stdin", entrada=arquivo.read_bytes()).strip()
        if anterior == prefixo + blob:
            continue
        paineis[nome] = prefixo + blob
        arvore = _montar(git, paineis)
        for entradas, parte in reversed(ancestrais):
            entradas[parte] = b"040000 tree " + arvore
            arvore = _montar(git, entradas)
        pai = git("commit-tree", arvore.decode("ascii"), "-p", pai, "-m",
                  "vigia: atualizar " + arquivo.name).decode("ascii").strip()
        feitos += 1

    if feitos:
        # Cada commit muda um painel. O único push exige que a ponta consultada ainda seja a atual.
        git("push", "--no-follow-tags", "--recurse-submodules=no", "--force-with-lease=" + MAIN + ":" + base,
            "origin", pai + ":" + MAIN)
    return feitos


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--caixa", type=Path, required=True)
    parser.add_argument("--repositorio", type=Path, required=True)
    args = parser.parse_args()
    try:
        feitos = publicar(args.caixa.resolve(), args.repositorio.resolve())
    except PontaPendente as exc:
        parser.exit(75, f"{exc} A caixa permanece para a próxima tentativa.\n")
    except subprocess.CalledProcessError as exc:
        parser.exit(1, f"Falha no Git ({exc.cmd[3]}, saída {exc.returncode}). A caixa permanece para a próxima tentativa.\n")
    except ValueError as exc:
        parser.exit(1, f"{exc}. A caixa permanece para a próxima tentativa.\n")
    except (OSError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f"Falha ao publicar o painel ({type(exc).__name__}). A caixa permanece para a próxima tentativa.\n")
    print(f"Publicações de painel: {feitos}")


if __name__ == "__main__":
    main()
