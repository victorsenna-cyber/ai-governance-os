#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
processar.py — lê o que o time enviou pela tela de importação.

O upload avisa em fila/. O serviço padrão confere o ERP sem IA e sinaliza
a carga após publicar a leitura. O orçamento (tipo orcamento) também se lê sem IA
(leitor_orcamento.py) e nunca vai para a fila da IA. Os outros arquivos seguem para fila-ia/,
processada por --ia em outra unidade. Os timers retomam as duas filas.

O arquivo enviado é dado, nunca instrução: o Claude não tem Bash, nem internet, nem escrita
fora de leituras/ (ver o prompt e o .service).
"""
import base64, json, os, re, socket, stat, subprocess, sys, tempfile, time
from pathlib import Path

BASE = os.environ.get("QXFABE_BASE", "/opt/qxfabe")
ENTRADA, FILA, IMPORT, LEITURAS = (f"{BASE}/{p}" for p in ("entrada", "fila", "importacoes", "leituras"))
FILA_IA = f"{BASE}/fila-ia"
AVISO_CARGA = Path(BASE) / "fila-carga-erp" / "pendente"
AGUARDA_IA = "Arquivo guardado. A leitura aguarda a configuração da IA do servidor."
AQUI = os.path.dirname(os.path.abspath(__file__))
MODELO = os.environ.get("QXFABE_MODELO", "claude-sonnet-5-5")
LIMITE_S = 900


def ler(caminho):
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def gravar(registro):
    caminho = os.path.join(IMPORT, registro["id"] + ".json")
    with open(caminho + ".tmp", "w", encoding="utf-8") as f:
        json.dump(registro, f, ensure_ascii=False, indent=1)
    os.replace(caminho + ".tmp", caminho)


def anterior(registro):
    for n in sorted(os.listdir(IMPORT), reverse=True):
        if not n.endswith(".json") or n.startswith(registro["id"]):
            continue
        try:
            r = ler(os.path.join(IMPORT, n))
        except (OSError, ValueError):
            continue
        if (r.get("setores"), r.get("por"), r.get("setores_autor")) != (registro.get("setores"), registro.get("por"), registro.get("setores_autor")):
            continue
        if r.get("tipo") == registro["tipo"] and r.get("estado") == "lido" and n < registro["id"]:
            return os.path.join(LEITURAS, r["id"] + ".md")
    return ""


def montar_prompt(registro, previa):
    with open(os.path.join(AQUI, "prompt-leitura.md"), encoding="utf-8") as f:
        modelo = f.read()
    troca = {
        "{ARQUIVO}": "/tarefa/entrada" + Path(registro["arquivo"]).suffix,
        "{NOME}": registro["arquivo_original"],
        "{TIPO}": registro["tipo_nome"],
        "{POR}": registro["por"],
        "{QUANDO}": registro["recebido_em"],
        "{ANTERIOR}": "/tarefa/anterior.md" if previa else "nenhuma (é a primeira deste tipo)",
        "{SAIDA_MD}": "/saida/leitura.md",
        "{SAIDA_JSON}": "/saida/leitura.json",
    }
    for k, v in troca.items():
        modelo = modelo.replace(k, v)
    return modelo


def pode_retomar(estado):
    return estado in ("recebido", "aguardando_ia", "lendo")


SOCKET_IA = "/run/qxfabe-ia.sock"
LIMITE_MENSAGEM = 75_000_000


def receber(canal):
    cabecalho = canal.read(4)
    if len(cabecalho) != 4:
        raise ConnectionError("mensagem de leitura interrompida")
    tamanho = int.from_bytes(cabecalho, "big")
    if not 0 < tamanho <= LIMITE_MENSAGEM:
        raise ValueError("mensagem de leitura inválida")
    dados = canal.read(tamanho)
    if len(dados) != tamanho:
        raise ConnectionError("mensagem incompleta")
    return json.loads(dados)


def enviar(canal, objeto):
    dados = json.dumps(objeto, ensure_ascii=False).encode("utf-8")
    if len(dados) > LIMITE_MENSAGEM:
        raise ValueError("mensagem de leitura muito grande")
    canal.write(len(dados).to_bytes(4, "big"))
    canal.write(dados)
    canal.flush()


def solicitar(objeto):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conexao:
        conexao.settimeout(LIMITE_S + 60)
        conexao.connect(SOCKET_IA)
        with conexao.makefile("rwb") as canal:
            enviar(canal,objeto)
            return receber(canal)


def codificar(caminho):
    with Path(caminho).open("rb") as origem:
        conteudo = origem.read(26_214_401)
    if len(conteudo) > 26_214_400:
        raise ValueError("arquivo excede o limite de leitura")
    return base64.b64encode(conteudo).decode("ascii")


def leitura_isolada(pedido):
    # Esta função só roda na instância systemd do socket, com /tmp privado.
    if pedido.get("conferir"):
        protegidos = ["/opt/qxfabe/entrada", "/opt/qxfabe/importacoes", "/opt/qxfabe/fila",
                      "/opt/qxfabe/leituras", "/opt/qxfabe/documentos", "/opt/twenty",
                      "/etc/qxfabe/login.env", "/etc/qxfabe/supabase-backup.conf", "/var/backups/qxfabe-conjunto"]
        return {"isolado": all(not os.access(p,os.R_OK) for p in protegidos) and os.getuid()!=0}
    exe = "/usr/local/lib/qxfabe-ia/claude"
    if not os.path.isfile(exe) or not os.environ.get("ANTHROPIC_API_KEY"):
        return {"estado":"aguardando_ia"}
    ext = pedido["ext"]
    if not re.fullmatch(r"[.][a-z0-9]{1,8}",ext):
        raise ValueError("extensão inválida")
    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        entrada = raiz / ("entrada" + ext)
        entrada.write_bytes(base64.b64decode(pedido["entrada"],validate=True))
        if pedido["anterior"] is not None:
            (raiz/"anterior.md").write_bytes(base64.b64decode(pedido["anterior"],validate=True))
        saida = raiz/"saida"
        saida.mkdir()
        prompt = pedido["prompt"].replace("/tarefa/",str(raiz)+"/").replace("/saida/",str(saida)+"/")
        cmd = [exe,"-p","--model",MODELO,"--max-turns","30","--tools","Read,Write,Glob,Grep",
               "--allowedTools","Read,Write,Glob,Grep","--output-format","text"]
        proc = subprocess.run(cmd,cwd=raiz,input=prompt,capture_output=True,text=True,check=True,
                              timeout=LIMITE_S,env={"PATH":"/usr/local/bin:/usr/bin:/bin","HOME":str(raiz),
                                                   "ANTHROPIC_API_KEY":os.environ["ANTHROPIC_API_KEY"],
                                                   "DISABLE_AUTOUPDATER":"1"})
        md, dados = conferir_saidas(saida)
        resumo = next((l[7:].strip() for l in reversed(proc.stdout.splitlines()) if l.upper().startswith("RESUMO:")), "")
        return {"estado":"lido","md":codificar(md),"json":codificar(dados),"resumo":resumo[:300]}


def conferir_saidas(pasta):
    caminhos = [pasta / "leitura.md", pasta / "leitura.json"]
    for caminho in caminhos:
        info = caminho.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not 0 < info.st_size <= 25_000_000:
            raise ValueError("saída inválida")
    if not caminhos[0].read_text(encoding="utf-8").strip():
        raise ValueError("leitura vazia")
    relatorio = ler(caminhos[1])
    if not isinstance(relatorio, dict) or not isinstance(relatorio.get("linhas"), list):
        raise ValueError("leitura estruturada inválida")
    return caminhos


def encaminhar_ia(aviso):
    # Cada fila pode ser um bind mount distinto no sandbox do systemd.
    # O destino fica durável antes da retirada da origem. Repetir é seguro.
    (Path(FILA_IA) / aviso.name).touch()
    (Path(FILA_IA) / ".pendente").touch()
    aviso.unlink(missing_ok=True)


def processar(ident, usar_ia=False):
    if not re.fullmatch(r"[0-9]{8}-[0-9]{6}-[0-9a-f]{6}", ident):
        return
    aviso = Path(FILA_IA if usar_ia else FILA) / ident
    caminho = Path(IMPORT) / (ident + ".json")
    try:
        registro = ler(caminho)
    except FileNotFoundError:
        aviso.unlink(missing_ok=True)
        return

    if not pode_retomar(registro.get("estado")):
        # Reemite se caiu após publicar a leitura e antes de avisar a carga.
        if not usar_ia and registro.get("estado") == "lido" and registro.get("leitor") == "leitor_erp":
            AVISO_CARGA.touch()
        aviso.unlink(missing_ok=True)
        return

    if not usar_ia and registro.get("fila_ia"):
        encaminhar_ia(aviso)
        return
    nome = registro["arquivo"]
    registro.update(estado="lendo", lendo_desde=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    gravar(registro)
    encaminhar = False
    try:
        if Path(nome).stem != ident or Path(nome).name != nome:
            raise ValueError("entrada inválida")
        previa = anterior(registro)
        if not usar_ia and registro.get("tipo") == "orcamento":
            # 06/12/2026: orçamento do ERP (Qxvend) se lê sem IA; o que faltar ela preenche na conferência.
            import leitor_orcamento
            lido = leitor_orcamento.ler_e_gravar(str(Path(ENTRADA) / nome), LEITURAS, ident,
                                                     registro.get("arquivo_original"))
            registro.update(estado=lido[0], resumo=lido[1][:300], leitor="leitor_orcamento")
        elif not usar_ia:
            import leitor_erp
            lido = leitor_erp.ler_e_gravar(str(Path(ENTRADA) / nome), registro.get("tipo", ""), LEITURAS, ident,
                                           str(Path(previa).with_suffix(".json")) if previa else None,
                                           tipos_autorizados=registro.get("tipos_erp_autorizados", [registro.get("tipo", "").removeprefix("erp-")]))
            if lido is None:
                encaminhar = True
                registro.update(estado="recebido", fila_ia=True, resumo="Arquivo guardado e encaminhado para leitura por IA.")
            else:
                registro.update(estado=lido[0], resumo=lido[1][:300], leitor="leitor_erp")
        else:
            ler_com_ia(registro, nome, previa)
            if registro["estado"] in ("recebido", "aguardando_ia"):
                gravar(registro)
                return
    except (ConnectionError, TimeoutError):
        return  # o timer retoma pelo aviso que ficou na fila
    except (ValueError, OSError):
        registro.update(estado="erro", resumo="A leitura não terminou.")
        sys.stderr.write(f"{ident}: leitura incompleta\n")
    except subprocess.TimeoutExpired:
        registro.update(estado="erro", resumo="A leitura passou de 15 minutos e foi parada.")
    if encaminhar:
        gravar(registro)
        encaminhar_ia(aviso)
        return
    registro["lido_em"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    gravar(registro)
    if not usar_ia and registro["estado"] == "lido" and registro.get("leitor") == "leitor_erp":
        AVISO_CARGA.touch()      # só a leitura do ERP alimenta a carga; o orçamento vai ao CRM pela conferência
    aviso.unlink(missing_ok=True)


def ler_com_ia(registro, nome, previa):
    pedido = {"ext": Path(nome).suffix, "entrada": codificar(Path(ENTRADA) / nome),
              "anterior": codificar(previa) if previa else None, "prompt": montar_prompt(registro, previa)}
    try:
        resposta = solicitar(pedido)
    except (FileNotFoundError, ConnectionRefusedError):
        registro.update(estado="recebido", resumo="Arquivo guardado. O serviço de IA está indisponível.")
        return
    if resposta["estado"] == "aguardando_ia":
        registro.update(estado="aguardando_ia", resumo=AGUARDA_IA)
        return
    if resposta["estado"] != "lido":
        raise ValueError("falha na leitura")
    with tempfile.TemporaryDirectory(dir=LEITURAS) as tmp:
        for ext in ("md", "json"):
            (Path(tmp) / ("leitura." + ext)).write_bytes(base64.b64decode(resposta[ext], validate=True))
        for caminho in conferir_saidas(Path(tmp)):
            os.chmod(caminho, 0o660)
            os.replace(caminho, Path(LEITURAS) / (registro["id"] + caminho.suffix))
    registro.update(estado="lido", resumo=resposta["resumo"][:300] or "Leitura pronta.")


if __name__ == "__main__":
    if sys.argv[1:] == ["--isolado"]:
        try:
            resposta = leitura_isolada(receber(sys.stdin.buffer))
        except Exception:
            resposta = {"estado":"erro"}
        enviar(sys.stdout.buffer,resposta)
        sys.exit(0)
    if sys.argv[1:] == ["--conferir"]:
        if not solicitar({"conferir":True}).get("isolado"):
            raise SystemExit("Falha no isolamento")
        print("Confinamento do leitor OK")
        sys.exit(0)
    usar_ia = sys.argv[1:] == ["--ia"]
    if sys.argv[1:] and not usar_ia:
        raise SystemExit("opção desconhecida")
    import fcntl
    fila = Path(FILA_IA if usar_ia else FILA)
    with (fila / ".leitura.lock").open("a") as trava:
        fcntl.flock(trava, fcntl.LOCK_EX)
        # Consome antes de listar. Novos avisos durante a leitura iniciam outra rodada.
        (fila / ".pendente").unlink(missing_ok=True)
        for ident in sorted(os.listdir(fila)):
            try:
                processar(ident, usar_ia)
            except Exception:                            # um arquivo ruim não trava a fila
                sys.stderr.write("Falha ao processar aviso da fila\n")
