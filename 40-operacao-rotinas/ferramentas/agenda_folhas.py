#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
agenda_folhas.py — call na agenda do operador sem a folha dele em PDF vira task, sem ninguém lembrar.

Por quê: a regra "toda call ganha a folha do operador em PDF (modelo 11), sem ele pedir" (`CLAUDE.md` §6) é só
texto enquanto ninguém abre a tarefa. "Call na agenda sem folha é tarefa aberta" precisa de quem a abra: este script.

O que faz: lê a agenda pelo `agenda.py` (Edge Function `agenda`), pega as reuniões das próximas N horas (link de
videochamada no evento, ou "call", "reunião", "semanal" no título; prazo, entrega e dia todo ficam fora) que não têm PDF
na descrição e, com --abrir-task, abre uma task N4 na fila por evento (sem duplicar: mesmo título em
triagem/fila/executando/revisao/decisao não reabre). Se a folha já existe em `clientes|parceiros/<Conta>/00 - roteiros
calls/<dia>*/` de uma conta cujo nome aparece no título, ou fora da pasta padrão como PDF "folha…" com a data do evento e
um nome próprio do título, a task pede só o caminho na descrição (é o que acende o botão PDF da tela Agenda). Não
convida nem avisa ninguém (item 3 da lista fechada).

Feito para rodar uma vez por dia, de madrugada, por uma task recorrente N0 (ex.: `Abrir a folha das calls sem PDF (diária)`).

  python3 agenda_folhas.py [--horas 48] [--abrir-task]
  python3 agenda_folhas.py --teste          # prova sem rede, em pasta temporária
"""
import argparse, datetime, glob, io, json, os, re, sys, tempfile, unicodedata
from pathlib import Path
from urllib.parse import urlsplit

RAIZ = Path(__file__).resolve().parents[2]
TAREFAS = RAIZ / "40-operacao-rotinas" / "tarefas"
PASTA_CALLS = "00 - roteiros calls"
EH_CALL = re.compile(r"\b(?:call|reuni[aã]o|semanal)\b", re.I)
MARCO = re.compile(r"\b(?:pront[oa]s?|prazos?|entregar|vence)\b", re.I)
VIDEO = ("meet.google.com", "zoom.us", "teams.microsoft.com", "teams.live.com", "webex.com", "meet.jit.si")
BSB = datetime.timezone(datetime.timedelta(hours=-3))


def _normal(s):
    return "".join(c for c in unicodedata.normalize("NFD", (s or "").lower()) if unicodedata.category(c) != "Mn")


GENERICAS = {"call", "reuniao", "semanal", "comercial", "folha", "com", "app"}


def folha_no_repo(ev, raiz=RAIZ):
    """PDF numa pasta `00 - roteiros calls/<dia>*/` de conta cujo nome aparece no título do evento."""
    titulo = _normal(ev.get("titulo"))
    for base in ("clientes", "parceiros"):
        for pasta in sorted(glob.glob(str(Path(raiz) / base / "*" / PASTA_CALLS / f'{ev.get("dia", "")}*'))):
            conta = Path(pasta).parents[1].name
            palavras = [p for p in re.split(r"[^a-z0-9]+", _normal(conta).replace("prospect", "")) if len(p) >= 3]
            if palavras and any(p in titulo for p in palavras):
                pdfs = sorted(glob.glob(os.path.join(pasta, "*.pdf")))
                if pdfs:
                    return Path(pdfs[0]).relative_to(raiz).as_posix()
    return _folha_por_nome(ev, titulo, raiz)


def _folha_por_nome(ev, titulo, raiz):
    """Folha fora da pasta padrão (entregáveis, prospect): PDF "folha…" com a data do evento e um nome próprio do título."""
    dia = ev.get("dia") or ""
    if len(dia) != 10:
        return None
    datas = (dia, f"{dia[8:]}-{dia[5:7]}")
    nomes = {_normal(p) for p in re.findall(r"[A-ZÀ-Ý][a-zà-ÿ]{2,}", ev.get("titulo") or "")} - GENERICAS
    for base in ("clientes", "parceiros", "networking", "30-comercial/assessoria-prospects"):
        for nivel in ("*", "*/*", "*/*/*"):
            for pdf in sorted(glob.glob(str(Path(raiz) / base / nivel / "[Ff]olha*.pdf"))):
                arquivo = _normal(Path(pdf).stem)
                palavras = set(re.split(r"[^a-z0-9]+", arquivo))
                if nomes & palavras and (any(d in arquivo for d in datas) or Path(pdf).parent.name.startswith(dia)):
                    return Path(pdf).relative_to(raiz).as_posix()
    return None


def calls_sem_folha(eventos, raiz=RAIZ):
    """[(evento, folha_no_repo ou None)] das calls sem PDF na descrição."""
    faltam = []
    for ev in eventos:
        titulo = ev.get("titulo") or ""
        if ev.get("dia_todo") or MARCO.search(titulo):
            continue
        link = urlsplit(ev.get("link_call") or "")
        host = (link.hostname or "").rstrip(".")
        video = link.scheme in ("http","https") and any(host == d or host.endswith("."+d) for d in VIDEO)
        if ev.get("pdfs") or not (video or EH_CALL.search(titulo)):
            continue
        faltam.append((ev, folha_no_repo(ev, raiz)))
    return faltam


def titulo_task(ev):
    return f'Folha da call em PDF (modelo 11): {ev.get("titulo")} · {ev.get("dia")} {ev.get("inicio") or ""}'.rstrip()


def task_ja_aberta(titulo, tarefas=TAREFAS):
    alvo = "titulo: " + titulo
    for pasta in ("triagem", "fila", "executando", "revisao", "decisao"):
        for p in glob.glob(str(Path(tarefas) / pasta / "*.md")):
            with io.open(p, encoding="utf-8", errors="replace") as f:
                if alvo in f.read(4096).split("\n---\n", 1)[0].splitlines():
                    return os.path.basename(p)
    return None


def abrir_task(ev, existente, tarefas=TAREFAS, tid=None):
    titulo = titulo_task(ev)
    ja = task_ja_aberta(titulo, tarefas)
    if ja:
        return f"já aberta: {ja}"
    hoje = datetime.datetime.now(BSB).date().isoformat()
    if tid is None:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import tarefa_id
        tid = tarefa_id.proximo(dia=hoje, tarefas=str(tarefas))
    if existente:
        pedido = (f"A folha já existe no repo (`{existente}`), mas a descrição do evento não aponta para ela, e sem isso o botão "
                  f"PDF da tela Agenda não acende. Confira que a folha é desta call e ponha o caminho na descrição: "
                  f"`python3 40-operacao-rotinas/ferramentas/agenda.py editar {ev.get('id')} --descricao \"...\"`, mantendo o que já está lá.")
    else:
        pedido = (f"Call na agenda sem a folha do operador. Produza a folha (PDF **modelo 11**, "
                  f"`90-templates/pdf-noturno/modelo-folha-de-call.html`, pelo `90-templates/pdf-noturno/gerar_pdf.py`) em "
                  f"`clientes/<Conta>/{PASTA_CALLS}/{ev.get('dia')} - call/`, carregando a conta inteira (`STATUS.md`, "
                  f"`DECISOES.md`, `PAINEL.md`, a última destilação), e ponha o caminho na descrição do evento "
                  f"(`python3 40-operacao-rotinas/ferramentas/agenda.py editar {ev.get('id')} --descricao \"...\"`, mantendo o que já está lá). "
                  f"Não convide nem avise ninguém (item 3).")
    corpo = f"""---
id: {tid}
titulo: {titulo}
criada: {hoje}
prazo: {ev.get('dia')}
prazo_duro: sim
conta: casa
arvore: OPERACAO
carga: julgamento
classe_dado: C
nivel_minimo: N4
escada: N4
swarm: nao
comando:
verificacao:
insumos: CLAUDE.md; 00-core/roteador/ARVORE-OPERACAO.md; 90-templates/CATALOGO-PDF.md
saida: clientes/<Conta>/{PASTA_CALLS}/{ev.get('dia')} - call/
alcada: produz a folha e edita a descricao do evento; nao convida nem avisa ninguem; nao envia nada
estimativa_tokens: 60000
depende_de:
tipo_decisao:
prioridade: 1
recorrencia:
estado: pronta
agendada_para:
---
# {titulo}

## Pedido
{pedido}

Evento `{ev.get('id')}` · {ev.get('dia')} {ev.get('inicio') or ''}–{ev.get('fim') or ''} · {ev.get('titulo')}

Regra: `CLAUDE.md` §6, *toda call ganha a folha dele em PDF (modelo 11), sem ele pedir*. Aberta por `agenda_folhas.py --abrir-task`.

## Pronto quando
O PDF existe na pasta da call e a descrição do evento aponta para ele (`agenda.py listar` mostra `PDF:` no evento).

## Log
"""
    destino = Path(tarefas) / "fila" / f"{tid}.md"
    with io.open(destino, "x", encoding="utf-8", newline="\n") as f:
        f.write(corpo)
    return f"task aberta: {destino.name}"


def teste():
    falhas = []

    def confere(nome, ok):
        print(("ok    " if ok else "FALHA ") + nome)
        if not ok:
            falhas.append(nome)
    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        tarefas = raiz / "tarefas"
        for p in ("fila", "executando", "revisao", "triagem", "decisao"):
            (tarefas / p).mkdir(parents=True)
        pasta = raiz / "clientes" / "Conta Teste" / PASTA_CALLS / "2026-12-01 - call"
        pasta.mkdir(parents=True)
        (pasta / "Folha-call-Teste.pdf").write_bytes(b"%PDF-1.4")
        evs = [
            {"id": "a", "titulo": "Call · Fulano", "dia": "2026-12-01", "inicio": "10:00", "fim": "11:00", "dia_todo": False, "pdfs": []},
            {"id": "b", "titulo": "Call · Conta Teste", "dia": "2026-12-01", "inicio": "14:00", "fim": "15:00", "dia_todo": False},
            {"id": "c", "titulo": "Call · Beltrano", "dia": "2026-12-01", "inicio": "16:00", "fim": "17:00", "dia_todo": False,
             "pdfs": [{"nome": "Folha.pdf"}]},
            {"id": "d", "titulo": "Dentista", "dia": "2026-12-01", "inicio": "08:00", "fim": "09:00", "dia_todo": False},
            {"id": "e", "titulo": "Alinhamento", "dia": "2026-12-01", "inicio": "18:00", "fim": "19:00", "dia_todo": False,
             "link_call": "https://meet.google.com/x"},
            {"id": "f", "titulo": "Call dia todo", "dia": "2026-12-01", "dia_todo": True},
        ]
        faltam = calls_sem_folha(evs, raiz)
        ids = [e["id"] for e, _ in faltam]
        confere("call sem PDF entra (título 'Call')", "a" in ids)
        confere("call com link de Meet sem PDF entra", "e" in ids)
        confere("call com PDF na descrição fica fora", "c" not in ids)
        confere("evento que não é call fica fora", "d" not in ids)
        confere("dia todo fica fora", "f" not in ids)
        existente = dict((e["id"], x) for e, x in faltam).get("b")
        confere("folha no repo achada pelo nome da conta no título", bool(existente) and existente.endswith("Folha-call-Teste.pdf"))
        solta = raiz / "30-comercial" / "assessoria-prospects" / "ana-prospect"
        solta.mkdir(parents=True)
        (solta / "Folha-call-Ana-01-12.pdf").write_bytes(b"%PDF-1.4")
        ana = {"titulo": "Call com Ana Souza", "dia": "2026-12-01"}
        confere("folha fora da pasta padrão achada por nome e data", bool(folha_no_repo(ana, raiz)))
        confere("folha de outro dia não serve", folha_no_repo({**ana, "dia": "2026-12-02"}, raiz) is None)
        confere("folha de outra pessoa não serve", folha_no_repo({**ana, "titulo": "Call com Bia Souza"}, raiz) is None)
        confere("sem folha no repo, nenhum caminho", dict((e["id"], x) for e, x in faltam).get("a") is None)
        r1 = abrir_task(evs[0], None, tarefas, tid="T-2026-12-01-001")
        r2 = abrir_task(evs[0], None, tarefas, tid="T-2026-12-01-002")
        confere("abre a task na fila", r1.startswith("task aberta") and (tarefas / "fila" / "T-2026-12-01-001.md").exists())
        confere("não duplica a task do mesmo evento", r2.startswith("já aberta") and not (tarefas / "fila" / "T-2026-12-01-002.md").exists())
        t1 = (tarefas / "fila" / "T-2026-12-01-001.md").read_text(encoding="utf-8")
        confere("task pede o modelo 11 e proíbe convite", "modelo 11" in t1 and "item 3" in t1 and "estado: pronta" in t1)
        r3 = abrir_task(evs[1], existente, tarefas, tid="T-2026-12-01-003")
        t3 = (tarefas / "fila" / "T-2026-12-01-003.md").read_text(encoding="utf-8")
        confere("folha existente: a task pede só o caminho na descrição", r3.startswith("task aberta") and "já existe no repo" in t3)
    print(json.dumps({"falhas": falhas}, ensure_ascii=False))
    return 1 if falhas else 0


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(description="call na agenda sem folha em PDF → task")
    ap.add_argument("--horas", type=int, default=48)
    ap.add_argument("--abrir-task", action="store_true")
    ap.add_argument("--teste", action="store_true")
    a = ap.parse_args()
    if a.teste:
        return teste()
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import agenda
    agora = datetime.datetime.now(BSB)
    fim = agora + datetime.timedelta(hours=a.horas)
    r = agenda.chamar({"acao": "listar", "de": agora.date().isoformat(), "ate": (fim.date() + datetime.timedelta(days=1)).isoformat()})
    agora_s, fim_s = agora.strftime("%Y-%m-%d %H:%M"), fim.strftime("%Y-%m-%d %H:%M")
    futuros = [ev for ev in r["eventos"] if agora_s <= f'{ev["dia"]} {ev.get("inicio") or "00:00"}' <= fim_s]
    faltam = calls_sem_folha(futuros)
    print(f"{len(faltam)} call(s) sem folha nas próximas {a.horas} h")
    for ev, existente in faltam:
        print(agenda.linha(ev) + (f"\n{'':>11}folha no repo, falta o caminho na descrição: {existente}" if existente else ""))
        if a.abrir_task:
            print(f"{'':>11}{abrir_task(ev, existente)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
