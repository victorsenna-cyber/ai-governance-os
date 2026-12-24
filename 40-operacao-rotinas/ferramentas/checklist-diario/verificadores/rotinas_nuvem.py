"""Só histórico local. O vigia externo não deixa registro de execução no clone."""
from datetime import datetime, timedelta, timezone
import re

from . import _fontes as f, _provas as p


def verificar(hoje, vencimentos):
    agora = f.agora()
    saida = []
    try:
        carimbo = p.git("log","-1","--format=%ct","--regexp-ignore-case",
                        "--grep=^finan[cç]as[- :]*gmail", "refs/remotes/origin/main")
        if not carimbo:
            raise ValueError
        if agora.timestamp()-int(carimbo)>86400:
            saida.append(f.achado("gmail","Sem registro de finanças pelo Gmail nas últimas 24 horas.",
                                  nome="finanças pelo Gmail"))
    except p.ERROS:
        saida += f.falha("finanças pelo Gmail")
    try:
        em, doc = p.ultima("producao-entregaveis")
        if agora-em > timedelta(days=1) or doc["itens"]:
            raise ValueError
    except p.ERROS:
        saida.append(f.achado("entregas","Sem prova completa da produção em 24 horas.",nome="produção de entregas"))
    try:   # 17/12: uma rodada boa no dia escondia as que o limite de uso recusou (16/12, 07h30 e 13h30)
        perdidas = f.ferramenta("rodada_entregas").perdidas(agora, f.FERRAMENTAS.parent/"tarefas/triagem")
        if perdidas:
            horas = ", ".join(f"{m.astimezone(f.BRT):%d/%m %Hh%M}" for m in reversed(perdidas))
            saida.append(f.achado("rodada-entregas", f"Rodada de entregas sem registro, nem na repescagem: {horas}.",
                                  nome="rodadas de entregas", ato="Ver no histórico da rotina da nuvem por que não rodou e rodar de novo."))
    except p.ERROS + (ImportError,):
        saida += f.falha("rodadas de entregas")
    try:
        texto = (f.FERRAMENTAS/"vigia-meta/LOG-NUVEM.md").read_text(encoding="utf-8-sig")
        registros = re.findall(r"(?m)^- (\d{4}-\d\d-\d\d \d\d:\d\d) UTC · (.*)$",texto)
        data, estado = max(registros)
        em = datetime.fromisoformat(data).replace(tzinfo=timezone.utc)
        if "pausada" not in estado.casefold() and agora-em > timedelta(days=1):
            raise ValueError
    except p.ERROS:
        saida.append(f.achado("campanha","Campanha sem prova recente ou pausa registrada.",nome="campanha na Meta"))
    return saida
