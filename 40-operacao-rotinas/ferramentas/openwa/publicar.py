"""
publicar.py — leva o OpenWA para um servidor e o mantém lá (modo opcional, alternativa ao Docker local).
No modo local, o motor roda no Docker da máquina e a rotina diária o abre; no modo servidor, roda no
servidor e o PC só chama a captura por SSH.

  python3 publicar.py                   copia vps/ para /srv/openwa/ e roda o instalar.sh (contêiner + timer 05h)
  python3 publicar.py --migrar-sessao   ANTES: para o contêiner local e leva a sessão do WhatsApp (data/, sem cache)
                                        — uma vez só; a máquina local fica parada, com os dados guardados onde estavam
  python3 publicar.py --conferir        estado da sessão do WhatsApp e do timer no servidor
  python3 publicar.py --rodar           dispara a rodada agora (no timer, em segundo plano)

O servidor vem do ambiente: OPENWA_SERVIDOR=usuario@host (acesso só por chave SSH). O código-fonte e a
imagem do motor saem da pasta isolada fora do repositório (OPENWA_MOTOR, ou ../../repos-externos/OpenWA a
partir da raiz do repo); a imagem vai por docker save | docker load quando o servidor não a tem. Nada de
segredo neste arquivo: a chave fica no data/.api-key do servidor e no /srv/ordens/openwa/ do usuário de serviço.
"""
import os, shutil, subprocess, sys

VPS = os.environ.get("OPENWA_SERVIDOR", "").strip()
AQUI = os.path.dirname(os.path.abspath(__file__))
GOV = os.path.dirname(os.path.dirname(os.path.dirname(AQUI)))
MOTOR = os.environ.get("OPENWA_MOTOR") or os.path.normpath(os.path.join(GOV, "..", "..", "repos-externos", "OpenWA"))
ARQS = ["compose.yml", "captura.sh", "instalar.sh"]
SEM_CACHE = ["Cache", "Code Cache", "GPUCache", "CacheStorage", "ScriptCache", "SingletonLock",
             "SingletonCookie", "SingletonSocket", "DevToolsActivePort"]


def ssh(cmd, entrada=None, check=True):
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", VPS, cmd], input=entrada)
    if check and r.returncode != 0:
        sys.exit(f"falhou no servidor: {cmd[:80]}")
    return r


def copiar():
    ssh("mkdir -p /srv/openwa/data")
    for nome in ARQS:
        corpo = open(os.path.join(AQUI, "vps", nome), "rb").read().replace(b"\r\n", b"\n")
        ssh(f"cat > /srv/openwa/{nome}", entrada=corpo)
    tem_env = subprocess.run(["ssh", VPS, "test -f /srv/openwa/.env"]).returncode == 0
    if not tem_env:
        linhas = [l for l in open(os.path.join(MOTOR, ".env"), encoding="utf-8").read().splitlines()
                  if l.strip() and not l.lstrip().startswith("#")]
        ssh("umask 077; cat > /srv/openwa/.env", entrada=("\n".join(linhas) + "\n").encode())
    tem_img = subprocess.run(["ssh", VPS, "docker image inspect openwa-openwa:latest >/dev/null 2>&1"]).returncode == 0
    if not tem_img:
        print("levando a imagem (docker save | docker load)…", flush=True)
        save = subprocess.Popen(["docker", "save", "openwa-openwa:latest"], stdout=subprocess.PIPE)
        subprocess.run(["ssh", VPS, "docker load"], stdin=save.stdout, check=True)


def migrar_sessao():
    vazio = subprocess.run(["ssh", VPS, "test -z \"$(ls -A /srv/openwa/data 2>/dev/null)\""]).returncode == 0
    if not vazio and "--forcar" not in sys.argv:
        sys.exit("o servidor já tem data/ em /srv/openwa; use --forcar para sobrescrever (a sessão de lá se perde)")
    print("parando o contêiner local (a sessão não pode rodar em dois lugares)…", flush=True)
    subprocess.run(["docker", "update", "--restart=no", "openwa-api"])
    subprocess.run(["docker", "stop", "-t", "75", "openwa-api"])
    exclui = sum([["--exclude", p] for p in SEM_CACHE], [])
    print("levando data/ sem cache…", flush=True)
    tar = subprocess.Popen([shutil.which("tar") or "tar", "-C", os.path.join(MOTOR, "data"), "-czf", "-"] + exclui + ["."],
                           stdout=subprocess.PIPE)
    subprocess.run(["ssh", VPS, "mkdir -p /srv/openwa/data && tar -C /srv/openwa/data -xzf -"],
                   stdin=tar.stdout, check=True)


def conferir():
    ssh("K=$(cat /srv/openwa/data/.api-key); curl -s -H \"X-API-Key: $K\" http://127.0.0.1:2785/api/sessions"
        " | python3 -c 'import json,sys; d=json.load(sys.stdin); d=d.get(\"data\",d) if isinstance(d,dict) else d;"
        " [print(s.get(\"name\"), s.get(\"status\"), s.get(\"phone\") and \"(com telefone)\") for s in d]';"
        " systemctl list-timers openwa-rodada.timer --no-pager | head -2; tail -3 /srv/ordens/openwa/rodada.log 2>/dev/null",
        check=False)


def main():
    if not VPS:
        sys.exit("defina OPENWA_SERVIDOR=usuario@host (acesso por chave SSH) antes de publicar")
    if "--conferir" in sys.argv:
        return conferir()
    if "--rodar" in sys.argv:
        return ssh("systemctl start --no-block openwa-rodada.service && echo rodada disparada")
    copiar()
    if "--migrar-sessao" in sys.argv:
        migrar_sessao()
    ssh("bash /srv/openwa/instalar.sh")
    conferir()


if __name__ == "__main__":
    main()
