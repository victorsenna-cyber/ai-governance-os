"""promessa.py: a regra única da promessa a cliente com data.

Por que existe: promessa com data se perde quando a produção cai e ninguém repete, quando a mesma fala vira duas tarefas
ou quando o item fica escondido no resto de uma lista. A regra diz o que é promessa, quando ela vence, quando está
encerrada e quando duas tarefas são a mesma promessa.

Quem liga a regra: o registro de entregáveis (uma promessa, uma tarefa), o despachante (produz no dia) e o aviso antes de
vencer. Só funções puras, sobre qualquer tarefa com get(), id e pasta.
"""
from datetime import date
import re
import unicodedata

# Prazo anterior a este dia é pilha antiga e não dispara aviso avulso. Ajuste para o dia em que a regra entra em vigor aqui.
INICIO = date(2026, 12, 16)
DESFECHOS = ("substituida", "cancelada", "interna", "absorvida")   # tarefa com um destes desfechos está encerrada
# Entrega ao próprio operador não é promessa a cliente. Ele pode aparecer pelo nome ou pela palavra "operador".
DONOS = ("{{OPERADOR}}", "operador")


def data(valor):
    try:
        return date.fromisoformat(str(valor or "").strip(" '\"")[:10])
    except ValueError:
        return None


def normal(texto):
    sem = unicodedata.normalize("NFKD", str(texto or "").casefold())
    return " ".join("".join(c for c in sem if not unicodedata.combining(c)).split())


def prazo(t):
    """O dia dito ao cliente. O `prazo:` é o nosso, e pode ser antes."""
    return data(t.get("prometido_para"))


def promessa(t):
    return (t.get("tipo") == "entregavel" and prazo(t) is not None
            and not any(re.match(re.escape(normal(d)) + r"\b", normal(t.get("destinatario"))) for d in DONOS))


def encerrada(t, pasta=None):
    """Só com registro: envio, entrega ou desfecho escrito. Estar pronta não encerra."""
    return bool((t.get("enviado_em") or "").strip() or t.get("desfecho") in DESFECHOS
                or t.get("estado") in ("entregue", "cancelada") or (pasta or getattr(t, "pasta", "")) == "entregue")


def do_dia(t, hoje):
    """Prometida para hoje, ou vencida depois que a regra entrou em vigor: produz agora."""
    p = prazo(t) if promessa(t) and not encerrada(t) else None
    return p is not None and INICIO <= p <= hoje


def marcas(fonte):
    """Horas e IDs da fonte: é por eles que duas tarefas mostram vir da mesma fala."""
    fonte = str(fonte or "")
    horas = {f"{int(h):02d}:{m}" for h, m in re.findall(r"(?<![\d:/])(\d{1,2})[:h](\d\d)(?::\d\d)?(?![\d/])", fonte)
             if int(h) < 24 and int(m) < 60}
    return horas | set(re.findall(r"\bP-[A-Z]{1,4}-\d+\b", fonte))


def mesma(a, b):
    """A mesma promessa em duas tarefas: ligação escrita, ou mesma conta, data, forma e fala."""
    if a.get("mesma_promessa") == b.id or b.get("mesma_promessa") == a.id:
        return True
    return (normal(a.get("conta")) == normal(b.get("conta")) and prazo(a) == prazo(b)
            and normal(a.get("forma")) == normal(b.get("forma"))
            and bool(marcas(a.get("fonte")) & marcas(b.get("fonte"))))


def agrupar(tarefas):
    """Uma lista por promessa. Se uma das tarefas tem o envio registrado, a promessa inteira está encerrada."""
    grupos = []
    for t in sorted((t for t in tarefas if promessa(t)), key=lambda t: t.id):
        iguais = [g for g in grupos if any(mesma(t, o) for o in g)]
        for g in iguais:
            grupos.remove(g)
        grupos.append([o for g in iguais for o in g] + [t])
    return [sorted(g, key=lambda t: t.id) for g in grupos if not any(encerrada(t) for t in g)]
