"""Leitura local do subconjunto de iCalendar usado nos avisos de call."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
import re
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from dateutil.rrule import rruleset, rrulestr
from dateutil.tz import datetime_exists


BRASILIA = ZoneInfo("America/Sao_Paulo")
LINHA_ICAL = re.compile(r'((?:[^:"]|"[^"]*")*):(.*)')
PARAMETROS = re.compile(r';(?=(?:[^"]*"[^"]*")*[^"]*$)')
LINK = re.compile(r'https?://[^\s<>"\\]+', re.I)
ROTULO_LINK = re.compile(r"^(?:link (?:de|da) reuni[aã]o|join meeting|meeting link)\s*:", re.I)
SENHA = re.compile(r"^(?:senha(?: da sala)?|código de acesso|passcode|password)\s*:\s*(.+)$", re.I)
SERVICOS = (
    "meet.google.com", "zoom.us", "zoomgov.com", "teams.microsoft.com", "teams.live.com",
    "webex.com", "whereby.com", "meet.jit.si", "meet.goto.com", "bluejeans.com",
)
CAMPOS_CONFERENCIA = (
    "CONFERENCE", "X-GOOGLE-CONFERENCE", "X-MICROSOFT-SKYPETEAMSMEETINGURL",
    "X-MICROSOFT-ONLINEMEETINGCONFLINK", "X-APPLE-CONFERENCE",
)


@dataclass(frozen=True)
class Propriedade:
    valor: str
    parametros: dict


@dataclass(frozen=True)
class Call:
    uid: str
    inicio: datetime
    nome: str
    convidados: tuple[str, ...]
    objetivo: str
    link: str | None
    senha_sala: str | None


def componentes(bytes_ical):
    linhas = re.sub(rb"\r?\n[ \t]", b"", bytes_ical).decode("utf-8-sig").splitlines()
    pilha, eventos = [], []
    abriu = False
    for linha in linhas:
        if not linha.strip():
            continue
        partes = LINHA_ICAL.fullmatch(linha)
        if partes is None:
            raise ValueError("linha iCalendar sem propriedade")
        cabecalho, valor = partes.groups()
        nome, *params = PARAMETROS.split(cabecalho)
        nome = nome.upper()
        if nome == "BEGIN":
            tipo = valor.upper()
            if not pilha:
                if abriu or tipo != "VCALENDAR":
                    raise ValueError("esperado um único VCALENDAR")
                abriu = True
            if tipo == "VEVENT" and pilha == ["VCALENDAR"]:
                eventos.append(defaultdict(list))
            pilha.append(tipo)
        elif nome == "END":
            if not pilha or pilha.pop() != valor.upper():
                raise ValueError("componente iCalendar mal fechado")
        elif not pilha:
            raise ValueError("propriedade fora do VCALENDAR")
        elif pilha == ["VCALENDAR", "VEVENT"]:
            parametros = {}
            for param in params:
                chave, sep, conteudo = param.partition("=")
                if not sep:
                    raise ValueError("parâmetro iCalendar inválido")
                parametros[chave.upper()] = conteudo.strip('"')
            eventos[-1][nome].append(Propriedade(valor, parametros))
    if pilha or not abriu:
        raise ValueError("VCALENDAR vazio ou truncado")
    return eventos


def valor(propriedades, nome, padrao=""):
    campo = propriedades.get(nome)
    return campo[0].valor if campo else padrao


def texto(valor_ical):
    return re.sub(r"\\([nN\\,;])", lambda m: "\n" if m[1].lower() == "n" else m[1], valor_ical)


def data(campo, fuso=BRASILIA):
    cru = campo.valor
    if campo.parametros.get("VALUE", "").upper() == "DATE" or re.fullmatch(r"\d{8}", cru):
        datetime.strptime(cru, "%Y%m%d")
        return None
    if campo.parametros.get("VALUE", "DATE-TIME").upper() != "DATE-TIME":
        raise ValueError("esperado DATE-TIME")
    if cru.endswith("Z"):
        return datetime.strptime(cru, "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
    if "TZID" in campo.parametros:
        fuso = ZoneInfo(campo.parametros["TZID"])
    return datetime.strptime(cru, "%Y%m%dT%H%M%S").replace(tzinfo=fuso)


def instantes(propriedades, nome, fuso):
    for campo in propriedades.get(nome, []):
        for item in campo.valor.split(","):
            instante = data(Propriedade(item, campo.parametros), fuso)
            if instante is None:
                raise ValueError("recorrência com tipo diferente de DTSTART")
            yield instante


def ocorrencias(propriedades, inicio, de, ate):
    regras = rruleset()
    regras.rdate(inicio)
    for campo in propriedades.get("RRULE", []):
        regra = campo.valor.upper()
        if not re.search(r"(?:^|;)FREQ=(?:HOURLY|DAILY|WEEKLY|MONTHLY|YEARLY)(?:;|$)", regra):
            raise ValueError("frequência de recorrência não suportada")
        regras.rrule(rrulestr(regra, dtstart=inicio))
    if propriedades.get("EXRULE"):
        raise ValueError("EXRULE não suportada")
    for instante in instantes(propriedades, "RDATE", inicio.tzinfo):
        regras.rdate(instante)
    for instante in instantes(propriedades, "EXDATE", inicio.tzinfo):
        regras.exdate(instante)
    return regras.between(de, ate, inc=True)


def link_em(linha, *, explicito=False):
    for achado in LINK.finditer(linha):
        url = achado[0].rstrip(".,;)]}")
        try:
            host = urlsplit(url).hostname or ""
        except ValueError:
            continue
        if host and (explicito or any(host == base or host.endswith("." + base) for base in SERVICOS)):
            return url
    return None


def dados_call(propriedades):
    nome = " ".join(texto(valor(propriedades, "SUMMARY")).split()) or "Call"
    participantes = propriedades.get("ATTENDEE", [])
    convidados = tuple(dict.fromkeys(
        cn for p in participantes if (cn := " ".join(p.parametros.get("CN", "").split()))
    ))
    descricao = [linha.strip() for linha in texto(valor(propriedades, "DESCRIPTION")).splitlines()]
    candidatos = [(texto(c.valor), True) for k in CAMPOS_CONFERENCIA for c in propriedades.get(k, [])]
    candidatos.extend((texto(valor(propriedades, k)), False) for k in ("URL", "LOCATION"))
    candidatos.extend((linha, bool(ROTULO_LINK.match(linha))) for linha in descricao)
    link = next((url for linha, explicito in candidatos if (url := link_em(linha, explicito=explicito))), None)
    if not participantes and not link:
        return None
    senha = next((m[1].strip() for linha in descricao if (m := SENHA.match(linha))), None)
    objetivo = next((linha for linha in descricao if linha and not
                     (SENHA.match(linha) or ROTULO_LINK.match(linha) or LINK.search(linha))), nome)
    return nome, convidados, " ".join(objetivo.split()), link, senha


def seleciona(eventos):
    return max(enumerate(eventos), key=lambda x: (int(valor(x[1], "SEQUENCE", "0")), x[0]))[1]


def cancelado(evento):
    return valor(evento, "STATUS").upper() == "CANCELLED"


def chamadas(bytes_ical, de, ate):
    por_uid = defaultdict(list)
    for evento in componentes(bytes_ical):
        uid = texto(valor(evento, "UID")).strip()
        if not uid:
            raise ValueError("evento sem UID")
        por_uid[uid].append(evento)
    lista = []
    for uid, eventos in por_uid.items():
        bases = [p for p in eventos if "RECURRENCE-ID" not in p]
        base = seleciona(bases) if bases else {}
        if cancelado(base):
            continue
        inicio = data(base["DTSTART"][0]) if base else None
        fuso = inicio.tzinfo if inicio else BRASILIA
        excecoes = defaultdict(list)
        for p in eventos:
            if "RECURRENCE-ID" not in p:
                continue
            campo = p["RECURRENCE-ID"][0]
            if "RANGE" in campo.parametros:
                raise ValueError("RECURRENCE-ID com RANGE não suportado")
            original = data(campo, fuso)
            if original is not None:
                excecoes[original.astimezone(UTC)].append(p)
        dados = dados_call(base)
        if inicio is not None and dados:
            for dt in ocorrencias(base, inicio, de, ate):
                utc = dt.astimezone(UTC)
                if utc not in excecoes and datetime_exists(dt):
                    lista.append(Call(uid, utc, *dados))
        for opcoes in excecoes.values():
            p = seleciona(opcoes)
            if cancelado(p):
                continue
            dt = data(p["DTSTART"][0], fuso)
            if dt is not None and datetime_exists(dt) and de <= dt.astimezone(UTC) <= ate:
                dados = dados_call(base | p)
                if dados:
                    lista.append(Call(uid, dt.astimezone(UTC), *dados))
    return sorted(lista, key=lambda c: (c.inicio, c.uid))
