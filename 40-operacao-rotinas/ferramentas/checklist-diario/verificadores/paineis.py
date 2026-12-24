from datetime import timedelta
from pathlib import Path

from . import _fontes as f

RECIBOS = Path("/var/lib/publicacoes-casa")
PAINEIS = ("projetos-painel","financas-painel","agenda-pdfs","disparo-campanha")
DIA = timedelta(days=1)


def em_dia(doc):
    # A agenda só republica quando a origem muda: "sem_mudanca" recente sobre um sucesso já havido é rotina viva.
    if not doc["ultimo_sucesso"]:
        return False
    if f.agora()-f.instante(doc["ultimo_sucesso"]["em"]) <= DIA:
        return True
    return doc.get("estado")=="sem_mudanca" and f.agora()-f.instante(doc["em"]) <= DIA


def verificar(hoje, vencimentos):
    faltas, ilegivel = [], []
    for nome in PAINEIS:
        try:
            doc = f.ler(RECIBOS/(nome+".json"))
            if doc["rotina"] != nome:
                raise ValueError
            if doc.get("estado")=="desligado_por_decisao":
                continue
            if not em_dia(doc):
                motivo = doc.get("motivo") if doc.get("estado")=="erro" else None
                faltas.append(f"{nome} ({motivo})" if isinstance(motivo,str) and motivo else nome)
        except (OSError, ValueError, TypeError, KeyError):
            ilegivel.append(nome)
    if not faltas and not ilegivel:
        return []
    return [f.achado("recibos","Publicações sem sucesso confirmado em 24 horas.",nome="publicação dos painéis",
                     prova=f"Sem sucesso: {', '.join(faltas) or 'nenhum'}. Sem leitura: {', '.join(ilegivel) or 'nenhum'}.")]
