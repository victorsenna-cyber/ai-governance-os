"""Horários e recibo de uma call por indicação. Usa a ponte de agenda existente."""
import datetime as dt
import re
from pathlib import Path

import indicacao as ind

DISPONIBILIDADE = re.compile(r"\b(?:horario|horarios|agenda|disponivel|disponibilidade|livre|funciona|consigo|posso)\b")
ACEITE = re.compile(r"\b(?:confirmo|fechado|combinado|pode (?:ser|marcar|agendar)|funciona|consigo|posso)\b")
RECUSA = re.compile(r"\b(?:nao|talvez|se|acho)\b")
BRT = dt.timezone(dt.timedelta(hours=-3))


def _slot(inicio, fim):
    return dict(dia=inicio.date().isoformat(), inicio=inicio.strftime("%H:%M"), fim=fim.strftime("%H:%M"))


def rotulo(slot):
    dia = dt.date.fromisoformat(slot["dia"])
    return f'{dia:%d/%m/%Y} às {slot["inicio"]} (Brasília)'


def _periodo(ev):
    de = dt.date.fromisoformat(ev["dia"])
    ate = dt.date.fromisoformat(ev.get("dia_fim") or ev["dia"])
    if ev.get("dia_todo"):
        return dt.datetime.combine(de, dt.time.min), dt.datetime.combine(ate + dt.timedelta(days=1), dt.time.min)
    return (dt.datetime.combine(de, dt.time.fromisoformat(ev["inicio"])),
            dt.datetime.combine(ate, dt.time.fromisoformat(ev["fim"])))


def _livre(ini, fim, eventos):
    return all(fim <= a or ini >= b for a, b in map(_periodo, eventos))


def _eventos(chamar, de, ate):
    resposta = chamar(dict(acao="listar", de=de.isoformat(), ate=ate.isoformat()))
    if not isinstance(resposta.get("eventos"), list) or resposta.get("truncado"):
        raise RuntimeError("ponte sem confirmação da disponibilidade")
    return resposta["eventos"]


def _opcoes(t, cfg, chamar):
    dias = set(cfg["dias"])
    duracao = dt.timedelta(minutes=int(cfg["duracao_min"]))
    ini, fim = map(dt.time.fromisoformat, cfg["faixa"].split("-"))
    horizonte = int(cfg["horizonte_dias"])
    if duracao <= dt.timedelta(0) or fim <= ini or not 0 <= horizonte <= 31 or not dias <= set(range(7)):
        raise ValueError("duração, faixa ou horizonte da agenda inválidos")
    limite = t.date() + dt.timedelta(days=horizonte)
    ev = _eventos(chamar, t.date(), limite)
    opcoes = []
    for n in range((limite - t.date()).days + 1):
        dia = t.date() + dt.timedelta(days=n)
        if dia.weekday() not in dias:
            continue
        a = dt.datetime.combine(dia, ini)
        b = dt.datetime.combine(dia, fim)
        while a + duracao <= b:
            if a >= t + dt.timedelta(hours=2) and _livre(a, a + duracao, ev):
                opcoes.append(_slot(a, a + duracao))
                if len(opcoes) == 2:
                    return opcoes
            a += duracao
    return []


def _aceite(texto, opcoes):
    texto = ind.normal(texto)
    if not ACEITE.search(texto) or RECUSA.search(texto):
        return None
    numeros = {int(x) - 1 for x in re.findall(r"\bopcao\s*([12])\b", texto)}
    for i, slot in enumerate(opcoes):
        d = dt.date.fromisoformat(slot["dia"])
        data = rf"\b{d:%d/%m}(?:/{d:%Y})?\b"
        if re.search(data, texto) and re.search(r"\b" + re.escape(slot["inicio"].replace(":", "h")) + r"\b|\b"
                                               + re.escape(slot["inicio"]) + r"\b", texto):
            numeros.add(i)
    return next(iter(numeros)) if len(numeros) == 1 else None


def _prova(msg):
    return {k: msg.get(k) for k in ("id", "quando", "texto")}


def _combinou_por_dois(texto, nome):
    texto = ind.normal(texto)
    nome = ind.normal(nome)
    return bool(re.search(r"\b(?:ja combinei|combinei|confirmei|acertei) com " + re.escape(nome) + r"\b", texto)
                and re.search(r"\b(?:pelos dois|nos dois|para os dois|pros dois|vamos os dois)\b", texto))


def _apos(msg, quando):
    try:
        a, b = (dt.datetime.fromisoformat(q) for q in (msg["quando"], quando))
        return (a if a.tzinfo else a.replace(tzinfo=BRT)) > (b if b.tzinfo else b.replace(tzinfo=BRT))
    except (KeyError, ValueError, TypeError):
        return False


def _folha(caso, slot, raiz):
    arq = Path(caso["pasta"]) / "00 - roteiros calls" / (slot["dia"] + " - call")
    pdfs = sorted((Path(raiz) / arq).glob("*.pdf"))
    return {"estado": "disponivel", "caminho": pdfs[0].relative_to(raiz).as_posix()} if len(pdfs) == 1 else {
        "estado": "pendente", "caminho": arq.as_posix()}


def _descricao(caso, ag):
    provas = [p for p in (ag["aceites"].get("indicado"), ag["aceites"].get("indicador")) if p]
    registros = ", ".join(f"{p['id']} ({p['quando']})" for p in provas)
    return (f"Pauta verificada: {caso['pedido']['texto']}\n"
            f"Fuso dos horários aceitos: Brasília (UTC−03:00). Fuso local das contrapartes ainda não informado.\n"
            f"Fonte: WhatsApp / {caso['instancia']} / cartão {caso['cartao_id']} / pedido {caso['pedido']['id']} "
            f"({caso['pedido']['hora']}). Aceites: {registros}.\n"
            f"Folha de call (modelo 11): {ag['folha']['estado']} · {ag['folha']['caminho']}\n")


def avancar(caso, turno, t, cfg, chamar, salvar, *, raiz, oferta=None, origem=()):
    """Uma reserva persistida vai para o calendário uma vez. Ausência de retorno pede conciliação pelo ID."""
    ag = caso.setdefault("agenda", {})
    if ag.get("evento"):
        return {"estado": "confirmada", "slot": ag["slot"], "evento": ag["evento"]}
    msgs = turno.get("mensagens") or ()
    if (not ag and not any(DISPONIBILIDADE.search(ind.normal(m["texto"])) for m in msgs)
            and not any(ACEITE.search(ind.normal(m["texto"])) for m in msgs)):
        return None
    if not ag.get("opcoes"):
        try:
            opcoes = _opcoes(t, cfg, chamar)
        except (Exception, SystemExit):  # agenda.py usa SystemExit para erro HTTP e credencial ausente
            return {"estado": "indisponivel"}
        if len(opcoes) != 2:
            return {"estado": "indisponivel"}
        ag.update(opcoes=opcoes, aceites={})
        salvar(caso)
        return {"estado": "ofertar", "opcoes": opcoes}
    if ag.get("criando"):
        slot = ag["slot"]
        dia = dt.date.fromisoformat(slot["dia"])
        try:
            encontrados = [e for e in _eventos(chamar, dia, dia) if e.get("id") == ag["criando"]]
        except (Exception, SystemExit):
            return {"estado": "conciliando"}
        if len(encontrados) != 1 or _periodo(encontrados[0]) != _periodo(slot):
            return {"estado": "conciliando"}
        ag["evento"] = encontrados[0]["id"]
        salvar(caso)
        return {"estado": "confirmada", "slot": slot, "evento": ag["evento"]}
    if not ag.get("oferta_fila"):
        return {"estado": "ofertar", "opcoes": ag["opcoes"]}
    if not oferta or oferta.get("estado") != "enviado" or not oferta.get("resposta_id"):
        return {"estado": "aguardando"}
    q = oferta["enviado_em"]
    for papel, registros in (("indicado", msgs), ("indicador", origem)):
        for m in registros:
            if _apos(m, q) and (i := _aceite(m["texto"], ag["opcoes"])) is not None:
                ag["aceites"][papel] = {**_prova(m), "opcao": i}
                if papel == "indicado" and _combinou_por_dois(m["texto"], caso["indicador"]["nome"]):
                    ag["aceites"]["indicador"] = {**_prova(m), "opcao": i, "representado": True}
    salvar(caso)
    aceita = ag["aceites"].get("indicado")
    outro = ag["aceites"].get("indicador")
    if not aceita or not outro or aceita["opcao"] != outro["opcao"]:
        return {"estado": "aguardando"}
    slot = ag["opcoes"][aceita["opcao"]]
    a, b = _periodo(slot)
    try:
        ev = _eventos(chamar, a.date(), b.date())
        livre = a > t and _livre(a, b, ev)
        if not livre:
            opcoes = _opcoes(t, cfg, chamar)
            if len(opcoes) != 2:
                return {"estado": "indisponivel"}
            caso["agenda"] = {"opcoes": opcoes, "aceites": {}}
            salvar(caso)
            return {"estado": "ofertar", "opcoes": opcoes}
    except (Exception, SystemExit):
        return {"estado": "indisponivel"}
    evento_id = ind.digest([caso["chave"], "agenda", slot])
    ag.update(criando=evento_id, slot=slot, folha=_folha(caso, slot, raiz))
    salvar(caso)
    try:
        resp = chamar(dict(acao="criar", id_reserva=evento_id, **slot, titulo=f"Call · {caso['nome']}",
                           descricao=_descricao(caso, ag)))
    except (Exception, SystemExit):
        return {"estado": "conciliando"}
    evento = resp.get("evento") or {}
    if evento.get("id") != evento_id:
        return {"estado": "conciliando"}
    ag["evento"] = evento_id
    salvar(caso)
    return {"estado": "confirmada", "slot": slot, "evento": evento_id}
