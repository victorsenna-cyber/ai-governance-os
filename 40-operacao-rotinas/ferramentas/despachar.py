# -*- coding: utf-8 -*-
"""
despachar.py — despachante das tasks (N0, sem LLM). Lê tarefas/fila/, confere orçamento,
janela e dependências, e lança um worker por task no nível mais barato permitido.

  python3 despachar.py --dry-run          lista e ordena, mostra orçamento, não executa
  python3 despachar.py                    uma rodada (até --max tasks, padrão 5)
  python3 despachar.py --so N0,N2         só esses níveis
  python3 despachar.py --task T-...-001   força uma task (ignora prioridade, respeita orçamento)
  python3 despachar.py --sem-sync         não roda sincronizar.py: nem no fim, nem nos hooks dos workers

WORKER_CLI=<comando> troca o `claude -p` por outro agente (prompt pelo stdin; {modelo} e {nivel} são substituídos).
Agendamento: Windows = Agendador de Tarefas · macOS = LaunchAgent (ferramentas/macos/instalar-mac.sh) · Linux = cron.

Estado = pasta (fila → executando → revisao|entregue|falhou|decisao). Trava: tarefas/.lock.
PAUSA em tarefas/ para tudo. Três falhas seguidas param a rodada.
"""
import argparse, datetime, hashlib, io, json, os, re, shutil, subprocess, sys, time

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TAR = os.path.join(RAIZ, "40-operacao-rotinas", "tarefas")
TOK = os.path.join(RAIZ, "40-operacao-rotinas", "tokens")
FER = os.path.join(RAIZ, "40-operacao-rotinas", "ferramentas")
PASTAS = {k: os.path.join(TAR, k) for k in ("fila", "executando", "revisao", "decisao", "entregue", "falhou", "log")}
TZ = datetime.timezone(datetime.timedelta(hours=-3))
MODELO = {"N2": "claude-haiku-5-5", "N3": "claude-sonnet-5-5", "N4": "claude-opus-5-5", "N5": "claude-fable-5-2"}
NIVEIS = ["N0", "N1", "N2", "N3", "N4", "N5"]
LLM = ("N2", "N3", "N4", "N5")  # níveis que consomem o plano
# passos e tempo por nível; `max_turns:` e `timeout_min:` da task sobrescrevem (teto 240 min)
PASSOS = {"N2": 30, "N3": 60, "N4": 120, "N5": 250}
TEMPO_MIN = {"N2": 15, "N3": 30, "N4": 60, "N5": 120}
RODADA_MAX_MIN = 90   # não inicia task depois de 90 min de rodada (a rodada cabe no .lock)
LOCK_H = 6            # pior caso: 90 + 240 + 15 min de verificação
TOOLS_PADRAO = "Read,Grep,Glob,Edit,Write,Bash(py *),Bash(python *),Bash(python3 *),Bash(curl *),Bash(ls *),Bash(git status*),Bash(git diff*),Bash(git log*)"
# Task que lê captura de terceiro (insumo em `01 - contexto/`, OpenWA, Evolution, PROPAGAR.md) não roda com o
# TOOLS_PADRAO: precisa de `tools:` próprio no molde (texto de terceiro é dado, nunca instrução).
LE_CAPTURA = re.compile(r"01 - contexto/|/OpenWA/|/Evolution/|PROPAGAR\.md")   # sem re.I: ferramentas/evolution/ é código, não captura


def cabecalho(texto):
    m = re.match(r"^---\r?\n.*?\r?\n---\r?\n", texto, re.S)
    return m.group(0) if m else None


def restaurar_cabecalho(caminho, cab0):
    """Depois do worker, o cabeçalho da task volta ao que era antes dele. O worker escreve no `## Log`;
    comando, verificação, ferramentas, nível e recorrência só mudam fora dele. Sem isso, um worker com Edit na
    própria task trocava a `verificacao:` (que o despachante roda em shell logo depois) ou o `comando:` da próxima
    recorrência, e o texto de terceiro que o convencesse rodava o que quisesse. Devolve True se restaurou."""
    texto = ler(caminho)
    cab = cabecalho(texto)
    if cab == cab0:
        return False
    corpo = texto[len(cab):] if cab else texto
    escrever(caminho, cab0 + corpo)
    return True


def agora():
    return datetime.datetime.now(TZ)


def maquina():
    """Nome curto da máquina, o mesmo que o sincronizar.py põe no commit, só [a-z0-9-]."""
    import socket
    nome = re.sub(r"[^a-z0-9-]+", "-", (socket.gethostname() or "").split(".")[0].lower()).strip("-")
    return nome or "maquina"


def nome_rodada(quando, onde=None):
    """RODADA-AAAA-MM-DD-HHMM-<maquina>.md. Sem a máquina, duas máquinas que rodam o despachante gravavam o mesmo
    nome na mesma hora, a mescla parava em conflito e o clone de uma delas ficava atrás da main. Leitores aceitam o
    formato antigo."""
    return f"RODADA-{quando:%Y-%m-%d-%H%M}-{onde or maquina()}.md"


def ler(p):
    return io.open(p, encoding="utf-8", newline="").read()


def escrever(p, t):
    io.open(p, "w", encoding="utf-8", newline="").write(t)


# ---------- task ----------
def inicio_log(texto):
    """Só o título da seção, nunca uma menção, citação ou exemplo cercado."""
    cerca = None
    pos = 0
    for linha in texto.splitlines(keepends=True):
        conteudo = linha.rstrip("\r\n")
        if cerca:
            if re.fullmatch(r" {0,3}" + cerca + r"[ \t]*", conteudo):
                cerca = None
        elif abertura := re.match(r" {0,3}(`{3,}|~{3,})", conteudo):
            marca = abertura[1]
            cerca = marca[0] + "{" + str(len(marca)) + ",}"
        elif re.fullmatch(r"## Log[ \t]*", conteudo):
            return pos
        pos += len(linha)
    return None


class Task:
    def __init__(self, caminho):
        self.caminho = caminho
        self.texto = ler(caminho)
        self.nl = "\r\n" if self.texto.startswith("---\r\n") else "\n"
        m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", self.texto, re.S)
        if not m:
            raise ValueError("sem frontmatter")
        self.fm = {}
        for linha in m.group(1).splitlines():
            if ":" in linha and not linha.startswith(" "):
                k, v = linha.split(":", 1)
                v = v.split("  #")[0].strip()
                self.fm[k.strip()] = v
        self.corpo = self.texto[m.end():]
        self.id = self.fm.get("id") or os.path.basename(caminho)[:-3]

    def get(self, k, d=""):
        return self.fm.get(k, d) or d

    @property
    def pronto_quando(self):
        m = re.search(r"## Pronto quando\s*\r?\n(.*?)(?:\r?\n## |\Z)", self.corpo, re.S)
        return re.sub(r"<!--.*?-->", "", m[1], flags=re.S).strip() if m else ""

    @property
    def pedido(self):
        m = re.search(r"## Pedido\s*\r?\n(.*?)(?:\r?\n## |\Z)", self.corpo, re.S)
        return (m.group(1).strip() if m else "")

    def set(self, k, v):
        self.fm[k] = v
        cab = cabecalho(self.texto)
        if not cab:
            raise ValueError("sem frontmatter")
        novo, alterou = re.subn(rf"(?m)^{re.escape(k)}:[^\r\n]*", lambda _: f"{k}: {v}", cab, count=1)
        if not alterou:
            novo = cab.replace("---" + self.nl, "---" + self.nl + f"{k}: {v}" + self.nl, 1)
        self.texto = novo + self.texto[len(cab):]

    def log(self, msg):
        linha = f"- {agora():%Y-%m-%d %H:%M} · {msg}"
        if not self.texto.endswith("\n"):
            self.texto += self.nl
        if inicio_log(self.texto) is None:
            self.texto += "## Log" + self.nl
        self.texto += linha + self.nl

    def salvar(self):
        escrever(self.caminho, self.texto)

    def mover(self, pasta):
        dest = os.path.join(PASTAS[pasta], os.path.basename(self.caminho))
        self.salvar()
        shutil.move(self.caminho, dest)
        self.caminho = dest
        return dest


def tasks_em(pasta):
    out = []
    for f in sorted(os.listdir(PASTAS[pasta])):
        if f.endswith(".md") and f.upper().startswith("T-"):
            try:
                out.append(Task(os.path.join(PASTAS[pasta], f)))
            except Exception as e:
                print(f"  ! {f}: {e}")
    return out


# ---------- orçamento ----------
def orcamento():
    p = os.path.join(TOK, "ORCAMENTO.json")
    base = {"teto_semanal_tokens": None, "operador": 0.40, "agendado": 0.35, "folga": 0.25,
            "rodadas_por_dia": 10, "nota": "teto calibrado por medir-tokens.py --calibrar; sem teto, usa 7x a media diaria medida (input+cache novo+output)"}
    if os.path.exists(p):
        base.update(json.load(io.open(p, encoding="utf-8")))
    if not base["teto_semanal_tokens"]:
        sys.path.insert(0, FER)
        try:
            import importlib
            mt = importlib.import_module("medir-tokens") if False else None
        except Exception:
            mt = None
        # importa por caminho (nome com hífen)
        import importlib.util
        spec = importlib.util.spec_from_file_location("medir_tokens", os.path.join(FER, "medir-tokens.py"))
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        chamadas, _, _ = mod.ler(14)
        por_dia = {}
        for c in chamadas:
            por_dia[c["dia"]] = por_dia.get(c["dia"], 0) + c["uso"]["input_tokens"] + c["uso"]["cache_creation_input_tokens"] + c["uso"]["output_tokens"]
        media = sum(por_dia.values()) / max(1, len(por_dia))
        base["teto_semanal_tokens"] = int(media * 7)
        base["origem_teto"] = f"estimado: 7 x media diaria de {len(por_dia)} dias ({int(media)})"
    return base


def gasto_semana(desde=None, niveis=LLM):
    p = os.path.join(PASTAS["log"], "GASTO.jsonl")
    if not os.path.exists(p):
        return 0
    seg = desde or (agora() - datetime.timedelta(days=(agora().weekday() - 2) % 7)).date().isoformat()  # a semana do plano conta de quarta (o plano da assinatura zera na terça à noite): ajuste ao ciclo da assinatura
    tot = 0
    for l in io.open(p, encoding="utf-8"):
        try:
            o = json.loads(l)
        except ValueError:
            continue
        if o.get("dia", "") >= seg and o.get("nivel") in niveis:
            tot += int(o.get("tokens", 0))
    return tot


def gasto_hoje():
    return gasto_semana(desde=agora().date().isoformat())


def registrar_gasto(reg):
    reg["dia"] = agora().date().isoformat()
    reg["hora"] = agora().strftime("%H:%M")
    with io.open(os.path.join(PASTAS["log"], "GASTO.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(reg, ensure_ascii=False) + "\n")


# ---------- seleção ----------
def entregues():
    return {t.id for t in tasks_em("entregue")}


def cumpridas():
    """Dependência cumprida: entregue, ou N4/N5 já executada (em revisao/ ou decisao/).
    N4 e N5 nunca chegam a entregue/ pelo código (só N0 e N2 mecânico); sem isto, uma task N5 que
    depende de outra N5 esperaria para sempre."""
    feitas = entregues()
    for pasta in ("revisao", "decisao"):
        feitas |= {t.id for t in tasks_em(pasta) if t.get("nivel_minimo") in ("N4", "N5")}
    return feitas


def elegiveis(dry):
    feitas = cumpridas()
    out = []
    for t in tasks_em("fila"):
        motivos = []
        if t.get("tipo") == "entregavel":  # PLANO-PRODUCAO-DE-ENTREGAVEIS §4.5: é da rotina da nuvem
            motivos.append("tipo entregavel: é da rotina da nuvem")
        if t.get("estado", "pronta") not in ("pronta", "planejada"):
            motivos.append(f"estado={t.get('estado')}")
        if not t.pronto_quando:
            motivos.append("sem 'Pronto quando'")
        if t.get("nivel_minimo") not in NIVEIS:
            motivos.append("nivel_minimo inválido")
        if t.get("nivel_minimo") == "N1" and t.get("classe_dado") in ("C", "S"):
            motivos.append("classe C/S não pode em N1")
        if t.get("nivel_minimo") in LLM and not t.get("tools") and LE_CAPTURA.search(t.get("insumos")):
            motivos.append("lê captura de terceiro sem `tools:` próprio: o molde declara as ferramentas")
        dep = [d.strip() for d in t.get("depende_de").split(",") if d.strip()]
        falta = [d for d in dep if d not in feitas]
        if falta:
            motivos.append("depende de " + ",".join(falta))
        ag = t.get("agendada_para")
        if ag:
            try:
                if datetime.datetime.fromisoformat(ag).replace(tzinfo=TZ) > agora():
                    motivos.append(f"agendada para {ag}")
            except ValueError:
                motivos.append("agendada_para inválida")
        t.bloqueio = "; ".join(motivos)
        out.append(t)
    def chave(t):
        return (int(t.get("prioridade", "3") or 3), t.get("prazo") or "9999-12-31", t.id)
    return sorted(out, key=chave)


def escada(t):
    piso = t.get("nivel_minimo")
    lista = [n.strip() for n in t.get("escada", piso).split(",") if n.strip()] or [piso]
    return [n for n in NIVEIS if n in lista and NIVEIS.index(n) >= NIVEIS.index(piso)] or [piso]


# ---------- workers ----------
def rodar(cmd, timeout, entrada=None, shell=True, env=None):
    """subprocess.run com timeout que de fato mata. No Windows, o run(shell=True) mata só o cmd no timeout,
    o neto segura o pipe e o run fica pendurado (uma captura longa passou dos 30 min e travou a rodada).
    Aqui o timeout derruba a árvore inteira (taskkill /T /F). Devolve (código, saída); código None = timeout."""
    kw = dict(cwd=RAIZ, stdin=subprocess.PIPE if entrada is not None else subprocess.DEVNULL, stdout=subprocess.PIPE,
              stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", shell=shell)
    if os.name == "nt":
        kw["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    if env:
        kw["env"] = {**os.environ, **env}
    p = subprocess.Popen(cmd, **kw)
    try:
        out, err = p.communicate(input=entrada, timeout=timeout)
        return p.returncode, out, err
    except subprocess.TimeoutExpired:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
        else:
            p.kill()
        try:
            out, err = p.communicate(timeout=30)
        except Exception:
            out, err = "", ""
        return None, out or "", err or ""


def worker_n0(t):
    cmd = t.get("comando")
    if not cmd:
        return False, "N0 sem 'comando'", {}
    lim = int(t.get("timeout_min", "30") or 30)  # captura longa pede mais: `timeout_min:` no frontmatter
    rc, out, err = rodar(cmd, lim * 60)
    saida = (out + err)[-1500:]
    if rc is None:
        return False, f"timeout {lim} min (árvore do processo derrubada) · " + saida[-1200:], {}
    return rc == 0, saida, {}


def worker_n1(t):
    cli = os.path.join(FER, "freellmapi", "n1_cliente.py")
    if not os.path.exists(cli):
        return False, "n1_cliente.py não existe", {}
    prompt = montar_prompt(t, "N1")
    r = subprocess.run([sys.executable, cli, "--classe", t.get("classe_dado"), "--perfil", t.get("perfil", "auto:continuum-rapido"), prompt],
                       cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    if r.returncode != 0:
        return False, (r.stdout + r.stderr)[-1500:], {}
    escrever(os.path.join(RAIZ, t.get("saida")), r.stdout)
    return True, f"saída gravada em {t.get('saida')} ({len(r.stdout)} chars)", {}


def montar_prompt(t, nivel):
    rel = os.path.relpath(t.caminho, RAIZ)
    envio = ("não envie nada a ninguém, salvo aprovar na fila o que a alçada e o passo 4 do pedido permitem" if "aprovacao por ordem" in (t.get("alcada") or "")
             else "não envie nada a ninguém")
    return (f"Você é um worker de nível {nivel} da {{EMPRESA}}. Execute SOMENTE a task `{rel}` (leia-a inteira primeiro). "
            f"Pedido:\n{t.pedido}\n\nPronto quando:\n{t.pronto_quando}\n\n"
            f"Insumos: {t.get('insumos') or '—'}. Saída: `{t.get('saida')}`{'' if '+' in (t.get('saida') or '') else ' (um arquivo só)'}. "
            f"Alçada: {t.get('alcada') or 'nao envia; nao decide preco; nao escreve em DECISOES.md'}. "
            f"Regras: {envio}; não altere preço, política, data pactuada nem `00-core/`, salvo o que a alçada desta task autoriza por escrito; não rode git que altere estado; "
            "não leia pastas inteiras — só os insumos; escreva a saída no caminho indicado; ao terminar, acrescente ao `## Log` da task uma linha "
            "começando com `- RESULTADO:` dizendo em 2 linhas o que fez e o que ficou em dúvida. Responda no fim só com `OK` ou `FALHOU: motivo`.")


def worker_ruflo(t):
    """Worker opcional: Ruflo como processo externo para task N4 com `swarm: sim`.
    O comando vem de tokens/ORCAMENTO.json ("ruflo_comando", com {task} no lugar do caminho),
    por exemplo: "npx -y ruflo@3.57.1 swarm run --task {task}". Sem comando configurado,
    cai para o Opus (N4). Nunca entra como MCP da sessão (custo medido: >= 38 mil tokens/sessão)."""
    cmd = orcamento().get("ruflo_comando")
    if not cmd:
        return None
    cmd = cmd.replace("{task}", os.path.relpath(t.caminho, RAIZ))
    rc, out, err = rodar(cmd, 3600)
    if rc is None:
        return False, "ruflo: timeout 60 min", {}
    return rc == 0, (out + err)[-1500:], {}


def worker_claude(t, nivel):
    prompt = montar_prompt(t, nivel)
    tools = t.get("tools") or TOOLS_PADRAO
    cli = os.environ.get("WORKER_CLI")  # outro agente no lugar do Claude Code, ex.: 'codex exec --model {modelo} -' (prompt pelo stdin)
    if cli:
        import shlex
        cmd = shlex.split(cli.format(modelo=MODELO[nivel], nivel=nivel))
    else:
        cmd = ["claude", "-p", "--model", MODELO[nivel], "--output-format", "json", "--allowedTools", tools, "--max-turns", str(t.get("max_turns") or PASSOS[nivel])]
        if t.get("tools"):
            # Com o defaultMode do usuário em `auto`, o --allowedTools só pré-aprova: o resto vai ao classificador e
            # pode passar. `dontAsk` nega tudo o que não está na lista. `tools_negadas:` vira --disallowedTools
            # (a negação vence a lista: .py, .git/, repositorios.json dentro de uma pasta liberada).
            cmd[2:2] = ["--permission-mode", "dontAsk"]
            if t.get("tools_negadas"):
                cmd[-2:-2] = ["--disallowedTools", t.get("tools_negadas")]
    lim = min(240, int(t.get("timeout_min") or TEMPO_MIN[nivel]))
    # em claude -p a task é um turno só: N4/N5 podem ler até 40 arquivos sem ser barrados pelo gate de delegação (captura e transcrito seguem barrados)
    env = {"GATE_DELEGACAO_LIMITE": "40"} if nivel in ("N4", "N5") else None
    rc, out, err = rodar(cmd, lim * 60, entrada=prompt, shell=(os.name == "nt"), env=env)
    if rc is None:
        return False, f"timeout {lim} min", {}
    uso = {}
    resultado = out.strip()
    try:
        o = json.loads(resultado)
        resultado = o.get("result", resultado)
        u = o.get("usage") or {}
        uso = {"tokens": int(u.get("input_tokens", 0)) + int(u.get("cache_creation_input_tokens", 0)) + int(u.get("output_tokens", 0)),
               "cache_lido": int(u.get("cache_read_input_tokens", 0)), "custo_usd": o.get("total_cost_usd"), "sessao": o.get("session_id")}
    except ValueError:
        pass
    ok = rc == 0 and not resultado.strip().upper().startswith("FALHOU")
    return ok, (resultado or err)[-1500:], uso


def verificar(t):
    v = t.get("verificacao")
    if not v:
        return None, ""
    rc, out, err = rodar(v, 900)
    if rc is None:
        return False, "verificação: timeout 15 min"
    return rc == 0, (out + err)[-800:]


def destino_pos_execucao(t, nivel, verif):
    if verif is False:
        return "falhou"
    if nivel == "N0":
        return "entregue"
    if nivel == "N2" and t.get("carga") == "mecanica" and verif is True:
        return "entregue"
    if t.get("tipo_decisao"):
        return "decisao"
    return "revisao"


def recorrente(t):
    return t.get("recorrencia") in ("horaria", "diaria", "semanal") and t.get("estado") != "cancelada"


def deve_recorrer(t, destino):
    return recorrente(t) and destino in ("entregue", "revisao", "falhou", "decisao")


def adiar_por_orcamento(t, hoje, rodadas, rodada):
    intervalo = max(1, 24 // max(1, rodadas))
    prox = hoje.replace(minute=0, second=0, microsecond=0) + datetime.timedelta(hours=intervalo - hoje.hour % intervalo)
    if t.get("nivel_minimo") == "N5":
        prox = (hoje + datetime.timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    elif 2 <= prox.hour < 6:
        prox = prox.replace(hour=6)
    n = int(t.get("adiamentos_orcamento", "0")) + 1
    t.set("adiamentos_orcamento", str(n))
    t.set("agendada_para", prox.strftime("%Y-%m-%dT%H:%M"))
    msg = f"orçamento insuficiente, adiamento {n} para {prox:%Y-%m-%d %H:%M}"
    t.log(msg)
    t.salvar()
    rodada.append(f"- {t.id}: {msg}")


def agrupar_falha(t, destino, saida, verificacao):
    if not recorrente(t):
        return False
    if destino != "falhou":
        t.set("falhas_iguais", "0")
        t.set("assinatura_falha", "")
        return False
    texto = " ".join([saida or "", verificacao or ""]).casefold()
    texto = re.sub(r"\d+(?:[.:,/-]\d+)*", "#", texto)
    assinatura = hashlib.sha256(" ".join(texto.split()).encode()).hexdigest()
    n = int(t.get("falhas_iguais","0")) + 1 if assinatura == t.get("assinatura_falha") else 1
    t.set("assinatura_falha", assinatura)
    t.set("falhas_iguais", str(n))
    if n >= 3:
        t.log(f"{n} falhas iguais agrupadas. A recorrência continua na próxima janela.")
    return n >= 3


def recorrer(t):
    if not recorrente(t):
        return False
    rec = t.get("recorrencia")
    destino = os.path.join(PASTAS["fila"], os.path.basename(t.caminho))
    if os.path.exists(os.path.join(PASTAS["executando"], os.path.basename(destino))):
        return False
    novo = Task(t.caminho)
    if rec == "horaria":  # gerar-pdf-pendentes (PLANO-PRODUCAO-DE-ENTREGAVEIS §4.5)
        prox = (agora() + datetime.timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
    else:
        dias = 1 if rec == "diaria" else 7
        prox = (agora() + datetime.timedelta(days=dias)).replace(hour=5, minute=0, second=0, microsecond=0)
    novo.set("agendada_para", prox.strftime("%Y-%m-%dT%H:%M"))
    novo.set("estado", "pronta")
    corte = inicio_log(novo.texto)
    if corte is not None:
        novo.texto = novo.texto[:corte] + "## Log" + novo.nl
    try:
        # A execução anterior fica como prova no destino. Nunca substituir uma janela já viva.
        with io.open(destino, "x", encoding="utf-8", newline="") as arq:
            arq.write(novo.texto)
    except FileExistsError:
        return False
    return True


# ---------- rodada ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--max", type=int, default=5)  # contando só N2 a N5
    ap.add_argument("--so", default="", help="níveis, ex. N0,N2")
    ap.add_argument("--task", default="")
    ap.add_argument("--sem-sync", action="store_true")
    a = ap.parse_args()
    so = [s.strip() for s in a.so.split(",") if s.strip()]
    if a.sem_sync:   # vale também para os hooks do Claude Code nos workers, que herdam o ambiente
        os.environ["SINCRONIZAR_PULAR"] = "1"

    for p in PASTAS.values():
        os.makedirs(p, exist_ok=True)
    if os.path.exists(os.path.join(TAR, "PAUSA")):
        print("PAUSA presente: nada roda."); return 0
    if not a.dry_run and not a.task and 2 <= agora().hour < 6:
        print("fora da janela (02h-06h): nada roda."); return 0
    lock = os.path.join(TAR, ".lock")
    if os.path.exists(lock) and time.time() - os.path.getmtime(lock) < LOCK_H * 3600 and not a.dry_run:
        print("outro despachante em execução (.lock); saindo."); return 0

    orc = orcamento()
    gasto = gasto_semana()
    fatia_semana = int(orc["teto_semanal_tokens"] * orc["agendado"])
    hoje = agora()
    # fatia por dia, não por rodada; a semana do plano começa na quarta
    dias_restantes = 7 - (hoje.weekday() - 2) % 7
    rodadas_restantes = max(1, dias_restantes * orc["rodadas_por_dia"] - (hoje.hour // max(1, 24 // orc["rodadas_por_dia"])))
    saldo = max(0, fatia_semana - gasto)
    g_hoje = gasto_hoje()
    fatia_dia = (saldo + g_hoje) // dias_restantes
    fatia_rodada = min(saldo, max(saldo // rodadas_restantes, fatia_dia - g_hoje))
    saldo_n5 = max(0, int(orc.get("teto_semanal_n5_tokens", 5000000)) - gasto_semana(niveis=("N5",)))
    n5_na_rodada = 0
    print(f"# Rodada {hoje:%Y-%m-%d %H:%M} · teto semanal {orc['teto_semanal_tokens']:,} ({orc.get('origem_teto','ORCAMENTO.json')}) · "
          f"agendado {fatia_semana:,} · gasto na semana {gasto:,} · fatia do dia {fatia_dia:,} · fatia desta rodada {fatia_rodada:,} tokens · saldo N5 {saldo_n5:,}")

    cands = elegiveis(a.dry_run)
    if a.task:
        cands = [t for t in cands if t.id == a.task]
    print(f"\n| # | task | nível | classe | prio | prazo | est. tokens | situação |\n|---|---|---|---|---|---|---:|---|")
    for i, t in enumerate(cands, 1):
        print(f"| {i} | {t.id} · {t.get('titulo')[:50]} | {t.get('nivel_minimo')}→{','.join(escada(t))} | {t.get('classe_dado')} | {t.get('prioridade','3')} | {t.get('prazo') or '—'} | {t.get('estimativa_tokens','?')} | {t.bloqueio or 'elegível'} |")
    if a.dry_run:
        return 0

    escrever(lock, str(os.getpid()))
    rodada = [f"# RODADA {hoje:%Y-%m-%d %H:%M} · {maquina()}", "", f"fatia: {fatia_rodada:,} tokens · gasto semana antes: {gasto:,}", ""]
    falhas_seguidas = executadas = 0
    inicio_rodada = time.time()
    try:
        # Depois dos filtros e da trava, inclusive se a rodada atingir o limite de workers.
        for t in cands:
            if (not t.pronto_quando and t.get("estado", "pronta") == "pronta"
                    and t.get("tipo") not in ("retencao", "revisao_codigo", "entregavel")
                    and (not so or t.get("nivel_minimo") in so)):
                if os.path.exists(os.path.join(PASTAS["decisao"], os.path.basename(t.caminho))):
                    rodada.append(f"- {t.id}: decisão já existente, conferir conflito de cartões")
                    continue
                t.set("estado", "aguardando_operador")
                t.log("Sem 'Pronto quando'. Preencher o critério antes de devolver à fila.")
                t.mover("decisao")
                rodada.append(f"- {t.id}: para decisão por falta de 'Pronto quando'")
        for t in cands:
            if executadas >= a.max or falhas_seguidas >= 3:
                break
            if time.time() - inicio_rodada > RODADA_MAX_MIN * 60:
                rodada.append(f"- parou de iniciar tasks: rodada passou de {RODADA_MAX_MIN} min"); break
            if t.bloqueio:
                continue
            nivs = [n for n in escada(t) if not so or n in so]
            if not nivs:
                continue
            nivel = nivs[0]
            est = int(t.get("estimativa_tokens", "0") or 0)
            if nivel == "N5":
                # balde próprio do Fable: 1 N5 por rodada, só na rodada das 00h (as de 02h e 04h não existem), contra o saldo N5
                if n5_na_rodada or (hoje.hour >= 2 and not a.task):
                    continue
                if est > saldo_n5 and t.get("orcamento") != "isento":
                    if recorrente(t):
                        adiar_por_orcamento(t, hoje, orc["rodadas_por_dia"], rodada)
                        continue
                    rodada.append(f"- {t.id}: N5 fica (estimativa {est:,} > saldo N5 {saldo_n5:,})"); continue
            elif nivel in LLM and est > fatia_rodada and t.get("orcamento") != "isento":
                if recorrente(t):
                    adiar_por_orcamento(t, hoje, orc["rodadas_por_dia"], rodada)
                    continue
                # escada quando o orçamento bate. `orcamento: isento` (ordem direta do operador) ignora a fatia:
                # o limite é o do plano da assinatura, e a ordem é dele.
                if t.get("prazo") and t.get("prazo_duro", "nao") != "sim":
                    prox = (hoje + datetime.timedelta(hours=24 // orc["rodadas_por_dia"] + 1)).strftime("%Y-%m-%dT%H:%M")
                    t.set("agendada_para", prox); t.log(f"adiada: estimativa {est} > fatia {fatia_rodada}; nova janela {prox}"); t.salvar()
                    rodada.append(f"- {t.id}: adiada para {prox} (orçamento)")
                elif "N1" in nivs and t.get("classe_dado") in ("P", "I"):
                    nivel = "N1"
                elif est > fatia_dia:
                    t.set("estado", "aguardando_operador"); t.log(f"orçamento: estimativa {est} > fatia do dia {fatia_dia}; sem prazo adiável → decisão (usar a reserva ou esperar)")
                    t.mover("decisao"); rodada.append(f"- {t.id}: para decisão (orçamento)")
                else:
                    rodada.append(f"- {t.id}: fica na fila (estimativa {est:,} > fatia restante {fatia_rodada:,})")
                continue
            # executa
            if t.get("adiamentos_orcamento"):
                t.set("adiamentos_orcamento", "0")
            t.set("estado", "executando"); t.log(f"início · nível {nivel}"); t.mover("executando")
            cab0 = cabecalho(t.texto)
            ini = time.time()
            if nivel == "N0":
                ok, saida, uso = worker_n0(t)
            elif nivel == "N1":
                ok, saida, uso = worker_n1(t)
            else:
                res = worker_ruflo(t) if (nivel == "N4" and t.get("swarm") == "sim") else None
                ok, saida, uso = res if res else worker_claude(t, nivel)
            dur = int(time.time() - ini)
            mexeu = nivel in LLM and cab0 and restaurar_cabecalho(t.caminho, cab0)
            t = Task(t.caminho)  # recarrega: o worker pode ter escrito no Log
            if mexeu:
                t.log("o worker mexeu no cabeçalho da task: restaurado (comando, verificação e ferramentas não mudam por dentro)")
            verif, vsaida = (verificar(t) if ok else (False, "worker falhou"))
            dest = destino_pos_execucao(t, nivel, verif) if ok else "falhou"
            agrupar_falha(t, dest, saida, vsaida)
            t.log(f"fim · nível {nivel} · {dur}s · {'ok' if ok else 'FALHOU'} · tokens {uso.get('tokens','—')} · verificação: {verif if verif is not None else 'sem'} → {dest}")
            if saida:
                t.log("saída do worker: " + saida.replace("\r", "").replace("\n", " ⏎ ")[:600])
            if vsaida:
                t.log("verificação: " + vsaida.replace("\r", "").replace("\n", " ⏎ ")[:300])
            t.set("estado", {"entregue": "entregue", "revisao": "em_revisao", "decisao": "aguardando_operador", "falhou": "falhou"}[dest])
            t.mover(dest)
            if deve_recorrer(t, dest):
                agendada = recorrer(t)
                rodada.append(f"- {t.id}: " + ("próxima janela agendada" if agendada else "já existe instância viva"))
            registrar_gasto({"task": t.id, "nivel": nivel, "modelo": MODELO.get(nivel, nivel), "tokens": uso.get("tokens", 0),
                             "cache_lido": uso.get("cache_lido", 0), "custo_usd": uso.get("custo_usd"), "segundos": dur, "resultado": dest})
            if nivel in LLM:
                fatia_rodada -= uso.get("tokens", est)
            if nivel == "N5":
                n5_na_rodada += 1; saldo_n5 -= uso.get("tokens", est)
            executadas += 1 if nivel in LLM else 0  # o --max conta só N2 a N5
            falhas_seguidas = falhas_seguidas + 1 if dest == "falhou" else 0
            rodada.append(f"- {t.id} · {nivel} · {dur}s · {dest}")
    finally:
        if os.path.exists(lock):
            os.remove(lock)
    rodada.append(f"\nexecutadas: {executadas} · falhas seguidas: {falhas_seguidas}")
    escrever(os.path.join(PASTAS["log"], nome_rodada(hoje)), "\n".join(rodada) + "\n")
    print("\n".join(rodada))
    if not a.sem_sync and executadas:
        sync = os.path.join(FER, "sincronizar.py")
        if os.path.exists(sync):
            # sem timeout e com stdin herdado, o sync pendurava e o Agendador pulava toda rodada seguinte (instância ainda
            # "em execução"). Agora stdin fechado e 15 min no máximo.
            rc, _, _ = rodar([sys.executable, sync, "--hook"], 900, shell=False)
            if rc is None:
                print("sincronizar.py passou de 15 min e foi derrubado; a próxima rodada sincroniza")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
