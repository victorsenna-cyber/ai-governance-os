"""Lê a referência confirmada pelo publicador. A prova material fica nos leitores."""
import argparse
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re

from leitores_vigia import ler_json
from vigia_rotinas import instante

ALIASES = {
    "gha-projetos-painel": "projetos-painel",
    "gha-projetos-push": "projetos-painel",
    "gha-financas-painel": "financas-painel",
    "gha-financas-push": "financas-painel",
    "gha-agenda-pdfs": "agenda-pdfs",
    "gha-disparo-campanha": "disparo-campanha",
}
REV = re.compile(r"[a-f0-9]{40}|[a-f0-9]{64}")
DESLIGADO = "desligado_por_decisao"


@dataclass(frozen=True)
class Referencia:
    revisao: str | None
    revisao_anterior: str | None
    em: datetime
    estado: str
    ultimo_sucesso: str | None
    anterior_do_sucesso: str | None
    sucesso_em: datetime | None

    def publicada(self):
        if self.estado not in {"ok", "sem_mudanca"} or self.ultimo_sucesso is None:
            raise ValueError("recibo não confirma a referência publicada")
        return self.ultimo_sucesso

    def base_pdfs(self):
        if self.ultimo_sucesso == self.revisao and self.anterior_do_sucesso != self.revisao:
            return self.anterior_do_sucesso
        return None


@contextmanager
def checkout_do_publicador(pasta):
    # O timer toma LOCK_EX antes de atualizar a fonte e os recibos.
    import fcntl
    with (pasta / "publicacoes.lock").open("rb") as arq:
        fcntl.flock(arq, fcntl.LOCK_SH | fcntl.LOCK_NB)
        yield pasta / "fonte"


def utc(texto):
    d = instante(texto)
    if d.utcoffset() != timedelta():
        raise ValueError("marca do publicador fora de UTC")
    return d


def revisao(valor):
    if not isinstance(valor, str) or not REV.fullmatch(valor):
        raise ValueError("revisão do publicador inválida")
    return valor


def opcional(valor):
    return None if valor is None else revisao(valor)


def ler_referencia(pasta, alias, inicio, agora):
    rotina = ALIASES[alias]
    doc = ler_json(pasta / (rotina + ".json"))
    em = utc(doc["em"])
    estado = doc["estado"]
    if (doc["rotina"] != rotina or not isinstance(estado, str) or not estado
            or not inicio < em <= agora):
        raise ValueError("recibo do publicador fora do escopo ou da janela")
    atual = opcional(doc["revisao"])
    anterior = opcional(doc["revisao_anterior"])
    if atual is None and estado not in {DESLIGADO, "erro"}:
        raise ValueError("revisão inspecionada ausente")
    ultimo = doc["ultimo_sucesso"]
    if ultimo is None:
        if estado in {"ok", "sem_mudanca"} and rotina != ALIASES["gha-disparo-campanha"]:
            raise ValueError("publicação sem histórico de sucesso")
        return Referencia(atual, anterior, em, estado, None, None, None)
    sucesso_em = utc(ultimo["em"])
    if sucesso_em > em:
        raise ValueError("último sucesso posterior ao recibo")
    sucesso = revisao(ultimo["revisao"])
    base = opcional(ultimo["revisao_anterior"])
    if rotina != ALIASES["gha-disparo-campanha"]:
        if estado == "ok" and (atual, anterior, em) != (sucesso, base, sucesso_em):
            raise ValueError("o ato do último sucesso diverge do recibo")
        if estado == "sem_mudanca" and anterior != sucesso:
            raise ValueError("sem mudança sem vínculo à última publicação")
    return Referencia(atual, anterior, em, estado, sucesso, base, sucesso_em)


def main():
    p = argparse.ArgumentParser(description="Inspeciona a situação do alias de campanha sem executar disparo")
    p.add_argument("--publicador", type=Path, default=Path("/var/lib/publicacoes-casa"))
    p.add_argument("--desde", required=True, type=instante)
    p.add_argument("--rotina", choices=("gha-disparo-campanha",), required=True)
    a = p.parse_args()
    try:
        ref = ler_referencia(a.publicador, a.rotina, a.desde, datetime.now(timezone.utc))
        print(json.dumps(dict(rotina=a.rotina, estado=ref.estado, revisao=ref.revisao,
                              em=ref.em.isoformat())))
    except (OSError, ValueError, KeyError, TypeError):
        p.exit(1, "recibo da campanha indisponível\n")


if __name__ == "__main__":
    main()
