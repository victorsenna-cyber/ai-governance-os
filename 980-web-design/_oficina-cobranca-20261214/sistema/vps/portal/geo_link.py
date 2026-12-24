"""Extrai um ponto de texto ou de um link de mapa, sem acesso à rede."""

import re
from urllib.parse import parse_qs, unquote, urlsplit


_HOSTS_GOOGLE_MAPS = {"maps.google.com", "maps.google.com.br"}
_HOSTS_GOOGLE = _HOSTS_GOOGLE_MAPS | {
    "google.com", "www.google.com", "google.com.br", "www.google.com.br",
}
_HOSTS_CURTOS = {"maps.app.goo.gl", "goo.gl"}
_HOSTS_WAZE = {"waze.com", "www.waze.com"}
# A lista única de hosts de mapa: o validador de localização do portal (localizacao_da) e o
# resolvedor de link curto (clientes_mapa) leem esta, e só esta (M2, 28/11/2026).
HOSTS_MAPA = frozenset(_HOSTS_GOOGLE | _HOSTS_CURTOS | _HOSTS_WAZE)

_NUMERO = r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)"
_PAR = re.compile(rf"\s*({_NUMERO})\s*,\s*({_NUMERO})\s*")
_PINO_GOOGLE = re.compile(rf"!3d({_NUMERO})!4d({_NUMERO})(?=[!/]|$)")


class CoordenadaInvalida(ValueError):
    """O ponto informado está fora da faixa aceita para o Brasil."""


def _url_mapa(texto):
    if not texto or re.search(r"[\s\\\x00-\x1f\x7f]", texto):
        return None
    try:
        url = urlsplit(texto)
    except ValueError:
        return None

    if url.scheme != "https":
        return None

    host = url.netloc.lower()
    topo = "/" + url.path.lstrip("/").split("/", 1)[0]
    if host in _HOSTS_WAZE:
        return url if topo == "/ul" else None
    if host == "maps.app.goo.gl":
        return url if url.path.strip("/") else None
    if host in _HOSTS_GOOGLE or host == "goo.gl":
        if topo == "/maps" or host in _HOSTS_GOOGLE_MAPS and topo == "/":
            return url
    return None


def eh_link_mapa(texto: str) -> bool:
    """Verifica esquema, host e rota segundo a validação do portal."""
    return isinstance(texto, str) and _url_mapa(texto.strip()) is not None


def _coordenada_do_link(url):
    host = url.netloc.lower()
    if host in _HOSTS_CURTOS:
        return None

    consulta = parse_qs(url.query)
    if host in _HOSTS_WAZE:
        parametros = ("ll",)
    else:
        caminho = unquote(url.path)
        pino = _PINO_GOOGLE.search(caminho)
        if pino:
            return pino
        # Um par no caminho do lugar é explícito. O segmento @ é a câmera.
        partes = caminho.split("/")
        if partes[:3] == ["", "maps", "place"] and len(partes) > 3:
            lugar = _PAR.fullmatch(partes[3])
            if lugar:
                return lugar
        parametros = ("query", "q", "destination")

    for chave in parametros:
        for valor in consulta.get(chave, ()):
            par = _PAR.fullmatch(valor)
            if par:
                return par
    return None


def extrair_coordenada_validada(texto: str) -> tuple[float, float] | None:
    """Retorna o ponto ou None. Um par explícito fora da faixa gera erro."""
    if not isinstance(texto, str):
        return None
    texto = texto.strip()
    par = _PAR.fullmatch(texto)
    if par is None:
        url = _url_mapa(texto)
        if url is None:
            return None
        par = _coordenada_do_link(url)
        if par is None:
            return None

    lat, lng = map(float, par.groups())
    # Caixa aproximada, incluindo o litoral e as ilhas oceânicas.
    if not (-34 <= lat <= 6 and -74 <= lng <= -28):
        raise CoordenadaInvalida("coordenada fora da faixa do Brasil; confira latitude e longitude")
    return lat, lng


def extrair_coordenada(texto: str) -> tuple[float, float] | None:
    """Retorna o ponto aceito ou None."""
    try:
        return extrair_coordenada_validada(texto)
    except CoordenadaInvalida:
        return None
