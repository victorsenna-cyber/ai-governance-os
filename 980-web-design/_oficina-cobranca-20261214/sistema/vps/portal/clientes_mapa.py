"""Área Clientes: mapa, lista, ficha e endereço (28/11/2026, M2 do mapa de clientes, migração 0014).

Rotas (todas exigem sessão; o portal.py só encaminha para cá):
  GET  /api/clientes/mapa                 bolhas por cidade, pinos exatos, sem cidade, não reconhecidas
  GET  /api/clientes?pagina&cidade_ibge&q lista paginada (Cliente · Cidade · Origem · Última compra)
  GET  /api/clientes/<id>                 ficha com o endereço e a versão lida
  POST /api/clientes/<id>/endereco        grava o endereço com a versão lida (200 · 409 · 403 · 503)
  GET  /api/mapa/tile/<z>/<x>/<y>.png     fundo do mapa (mapa_tile.py)

Regras:
  * quem vê: dono, gestão, vendas, financeiro (pode "clientes"); quem edita: dono, gestão, vendas, fora do
    só leitura (pode "clientes:endereco"). A leitura vai com o login da pessoa (RLS da 0014); a escrita, pela
    RPC public.cliente_endereco_gravar com a chave de serviço, DEPOIS de o portal conferir quem pediu;
  * o autor da edição é o id da sessão, nunca o corpo do pedido;
  * bandeiras do servidor, lidas a cada pedido: CLIENTES_MAPA=0 → só a lista (sem bolha, sem pino, sem tile);
    CLIENTES_EDICAO=0 → o POST responde 503 e a tela esconde o botão. Padrão: ligadas;
  * nenhuma chave nova: o Twenty nunca é chamado daqui. A ida ao CRM é do serviço (leitores/endereco_twenty.py).
  * no registro.jsonl vai só o e-mail de quem editou e o id do cliente; endereço nunca.
"""
import hashlib
import http.client
import json
import os
import re
import threading
import time
import unicodedata
from urllib.parse import parse_qs, urljoin, urlsplit

import geo_link
import mapa_tile

POR_PAGINA = 50
CACHE_BASE_SEG = 15
SALTOS, TEMPO_CURTO = 3, 5.0
HOSTS_CURTOS = {"maps.app.goo.gl", "goo.gl"}
ROTA_TILE = re.compile(r"/api/mapa/tile/([0-9]{1,2})/([0-9]{1,6})/([0-9]{1,6})\.png")
ROTA_FICHA = re.compile(r"/api/clientes/([1-9][0-9]{0,17})")
ROTA_ENDERECO = re.compile(r"/api/clientes/([1-9][0-9]{0,17})/endereco")
UUID_OK = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
UF_OK = re.compile(r"^[A-Z]{2}$")
AGENTE = os.environ.get("MAPA_UA", "QxfabeSistema/1.0 (+https://qxfabeqxmolds.com.br/)")

# Colunas lidas. A visão com.cliente_mapa (0014, security_invoker) junta cliente, endereço e município.
SEL_CLIENTE = "id,nome,cidade,ultima_compra,id_crm,codigo_erp,tipo_crm"
SEL_MAPA = "cliente_id,codigo_ibge,municipio,municipio_uf,lat,lng,precisao"
SEL_FICHA = ("cliente_id,linha1,linha2,uf,cep,lat_exato,lng_exato,estado,versao,erro,endereco_em,"
             "codigo_ibge,municipio,municipio_uf,lat,lng,precisao")


def bandeira(nome):
    valor = os.environ.get(nome)
    return valor is None or valor.strip().lower() not in {"0", "false", "off", "nao", "não", "no"}


def bandeiras():
    return {"mapa": bandeira("CLIENTES_MAPA"), "edicao": bandeira("CLIENTES_EDICAO")}


class _Portal:
    """Acesso ao portal pelo dicionário vivo dele (globals()): o que o teste troca, vale aqui também."""

    def __init__(self, g):
        self.__dict__["_g"] = g

    def __getattr__(self, nome):
        return self._g[nome]


# ── leitura da base (com o login da pessoa) ─────────────────────────────────────────────────────
_base_cache = {}
_base_trava = threading.Lock()


def _sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFD", t or "") if not unicodedata.combining(c)).casefold()


def _num(v):
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


def origem_de(c):
    crm, erp = bool(c.get("id_crm")), bool(c.get("codigo_erp"))
    return "CRM e ERP" if crm and erp else "CRM" if crm else "ERP" if erp else ""


def base(P, token):
    """[{id, nome, cidade, cidade_tela, origem, ultima_compra, codigo_ibge, municipio, uf, lat, lng,
    precisao}] de toda a base que a pessoa vê. Cache curto por login (a lista pagina sobre a mesma leitura)."""
    chave = hashlib.sha256((token or "").encode()).hexdigest()
    agora = time.monotonic()
    with _base_trava:
        guardado = _base_cache.get(chave)
        if guardado and guardado[0] > agora:
            return guardado[1]
    clientes = P.rest_todas("com", f"cliente?select={SEL_CLIENTE}&order=id", token)
    mapa = {m["cliente_id"]: m for m in P.rest_todas("com", f"cliente_mapa?select={SEL_MAPA}&order=cliente_id", token)}
    saida = []
    for c in clientes:
        m = mapa.get(c["id"]) or {}
        cidade = " ".join((c.get("cidade") or "").split())
        codigo = m.get("codigo_ibge")
        saida.append({
            "id": c["id"], "nome": c.get("nome") or "(sem nome)", "cidade": cidade,
            "cidade_tela": m.get("municipio") or cidade.title(), "origem": origem_de(c),
            "ultima_compra": c.get("ultima_compra"), "codigo_ibge": codigo, "municipio": m.get("municipio"),
            "uf": m.get("municipio_uf"), "lat": _num(m.get("lat")), "lng": _num(m.get("lng")),
            "precisao": m.get("precisao")})
    with _base_trava:
        if len(_base_cache) > 50:
            _base_cache.clear()
        _base_cache[chave] = (agora + CACHE_BASE_SEG, saida)
    return saida


def esquecer_base():
    with _base_trava:
        _base_cache.clear()


def resumo_mapa(linhas, com_mapa=True):
    """Bolha = município com clientes (n conta todos os de lá, com ou sem ponto exato); o centro vem das linhas
    de precisão 'cidade' (a visão põe nelas o centro do município). Cidade em que todos têm ponto exato: a
    média dos pontos. Pino = ponto exato."""
    cidades, exatos, nao, sem = {}, {}, {}, 0
    for l in linhas:
        if not l["cidade"]:
            sem += 1
        elif l["codigo_ibge"] is None:
            nao[l["cidade"]] = nao.get(l["cidade"], 0) + 1
        else:
            c = cidades.setdefault(l["codigo_ibge"], {"codigo_ibge": l["codigo_ibge"], "nome": l["municipio"],
                                                       "uf": l["uf"], "lat": None, "lng": None, "n": 0})
            c["n"] += 1
            if l["precisao"] == "cidade" and l["lat"] is not None:
                c["lat"], c["lng"] = l["lat"], l["lng"]
            elif l["precisao"] == "exato" and l["lat"] is not None:
                exatos.setdefault(l["codigo_ibge"], []).append((l["lat"], l["lng"]))
    for codigo, pts in exatos.items():
        c = cidades[codigo]
        if c["lat"] is None:
            c["lat"] = round(sum(p[0] for p in pts) / len(pts), 6)
            c["lng"] = round(sum(p[1] for p in pts) / len(pts), 6)
    pontos = [{"id": l["id"], "nome": l["nome"], "lat": l["lat"], "lng": l["lng"]}
              for l in linhas if l["precisao"] == "exato" and l["lat"] is not None]
    cidades = sorted((c for c in cidades.values() if c["lat"] is not None), key=lambda c: (-c["n"], c["nome"] or ""))
    return {"cidades": cidades if com_mapa else [], "pontos": pontos if com_mapa else [], "sem_cidade": sem,
            "nao_reconhecidas": [{"cidade": k, "n": v} for k, v in sorted(nao.items(), key=lambda x: (-x[1], x[0]))]}


def lista(linhas, q):
    pagina = (q.get("pagina") or ["1"])[0]
    if not re.fullmatch(r"[1-9][0-9]{0,5}", pagina):
        raise ValueError("Página inválida")
    pagina = int(pagina)
    cidade = (q.get("cidade_ibge") or [""])[0].strip()
    if cidade and not re.fullmatch(r"[0-9]{7}", cidade):
        raise ValueError("Cidade inválida")
    busca = (q.get("q") or [""])[0].strip()
    if len(busca) > 120:
        raise ValueError("Busca inválida")
    termo = _sem_acento(busca)
    filtradas = [l for l in linhas
                 if (not cidade or str(l["codigo_ibge"] or "") == cidade)
                 and (not termo or termo in _sem_acento(l["nome"]) or termo in _sem_acento(l["cidade_tela"]))]
    filtradas.sort(key=lambda l: (_sem_acento(l["nome"]), l["id"]))
    inicio = (pagina - 1) * POR_PAGINA
    itens = [{"id": l["id"], "nome": l["nome"], "cidade": l["cidade_tela"], "origem": l["origem"],
              "ultima_compra": l["ultima_compra"], "codigo_ibge": l["codigo_ibge"], "precisao": l["precisao"]}
             for l in filtradas[inicio:inicio + POR_PAGINA]]
    return {"itens": itens, "pagina": pagina, "por_pagina": POR_PAGINA, "total": len(filtradas),
            "mais": inicio + POR_PAGINA < len(filtradas)}


def ficha(P, token, ident):
    clientes, _ = P.rest_ler("com", f"cliente?id=eq.{ident}&select={SEL_CLIENTE}", token)
    if not clientes:
        raise P.Falha(404, "Cliente indisponível")
    c = clientes[0]
    mapas, _ = P.rest_ler("com", f"cliente_mapa?cliente_id=eq.{ident}&select={SEL_FICHA}", token)
    m = (mapas or [{}])[0]
    crm = None
    if c.get("id_crm") and re.fullmatch(r"[0-9a-f-]{36}", c["id_crm"]):
        crm = f"{P.CRM_SITE}/object/{'company' if c.get('tipo_crm') == 'empresa' else 'person'}/{c['id_crm']}"
    return {"id": c["id"], "nome": c.get("nome") or "(sem nome)", "origem": origem_de(c),
            "ultima_compra": c.get("ultima_compra"), "crm": crm,
            "endereco": {"linha1": m.get("linha1") or "", "linha2": m.get("linha2") or "",
                         "cidade": c.get("cidade") or "", "uf": m.get("uf") or "", "cep": m.get("cep") or "",
                         "lat": _num(m.get("lat_exato")), "lng": _num(m.get("lng_exato")),
                         "estado": m.get("estado"), "erro": m.get("erro"), "atualizado_em": m.get("endereco_em")},
            "municipio": ({"codigo_ibge": m["codigo_ibge"], "nome": m.get("municipio"), "uf": m.get("municipio_uf")}
                          if m.get("codigo_ibge") else None),
            "lat": _num(m.get("lat")), "lng": _num(m.get("lng")),     # posição no mapa (exata ou centro da cidade)
            "precisao": m.get("precisao"), "versao": int(m.get("versao") or 0)}


# ── localização: coordenada colada, link longo, link curto resolvido aqui ───────────────────────
def _conexao_https(host):
    return http.client.HTTPSConnection(host, 443, timeout=TEMPO_CURTO)


def resolver_curto(url, conexao=None, relogio=time.monotonic):
    """Link curto (maps.app.goo.gl, goo.gl/maps) → o link longo, ou None. Só HTTPS, no máximo 3 saltos, 5 s
    no total, sem cookie; para no primeiro salto para host fora da lista única (geo_link.HOSTS_MAPA)."""
    conexao = conexao or _conexao_https
    limite = relogio() + TEMPO_CURTO
    atual = url
    for _ in range(SALTOS):
        if not geo_link.eh_link_mapa(atual) or relogio() > limite:
            return None
        partes = urlsplit(atual)
        if partes.netloc.lower() not in HOSTS_CURTOS:
            return atual
        c = conexao(partes.netloc.lower())
        try:
            c.request("GET", (partes.path or "/") + ("?" + partes.query if partes.query else ""),
                      headers={"User-Agent": AGENTE, "Accept": "text/html", "Connection": "close"})
            r = c.getresponse()
            destino = r.getheader("Location") if r.status in (301, 302, 303, 307, 308) else None
        except (OSError, http.client.HTTPException):
            return None
        finally:
            try:
                c.close()
            except Exception:
                pass
        if not destino:
            return None
        atual = urljoin(atual, destino.strip())
    return atual if geo_link.eh_link_mapa(atual) and urlsplit(atual).netloc.lower() not in HOSTS_CURTOS else None


def ponto_de(texto, resolver=None):
    """(lat, lng) ou None. Coordenada fora do Brasil → geo_link.CoordenadaInvalida (a tela mostra a frase)."""
    texto = (texto or "").strip()
    if not texto:
        return None
    if geo_link.eh_link_mapa(texto) and urlsplit(texto).netloc.lower() in HOSTS_CURTOS:
        texto = (resolver or resolver_curto)(texto)
        if not texto:
            return None
    return geo_link.extrair_coordenada_validada(texto)


def _texto(P, j, campo, teto, nome):
    v = j.get(campo)
    if v is not None and not isinstance(v, str):
        raise P.Falha(400, "confira " + nome)
    return P.texto_da(v, teto, nome, False)


def gravar_endereco(P, acesso, token, ident, j, resolver=None):
    if not isinstance(j.get("versao"), int) or isinstance(j.get("versao"), bool) or j["versao"] < 0:
        raise P.Falha(400, "Atualize a ficha para editar")
    if not UUID_OK.match(acesso.get("id") or ""):
        raise P.Falha(403, "sessão sem identidade; entre de novo")
    campos = {"linha1": _texto(P, j, "linha1", 200, "a linha 1"), "linha2": _texto(P, j, "linha2", 200, "a linha 2"),
              "cidade": _texto(P, j, "cidade", 120, "a cidade"), "uf": _texto(P, j, "uf", 2, "a UF").upper(),
              "cep": re.sub(r"[.\s-]", "", _texto(P, j, "cep", 10, "o CEP"))}
    if campos["uf"] and not UF_OK.match(campos["uf"]):
        raise P.Falha(400, "UF: duas letras")
    if campos["cep"] and not re.fullmatch(r"[0-9]{8}", campos["cep"]):
        raise P.Falha(400, "CEP: 8 números")
    clientes, _ = P.rest_ler("com", f"cliente?id=eq.{ident}&select=id", token)      # a pessoa vê este cliente?
    if not clientes:
        raise P.Falha(404, "Cliente indisponível")
    atuais, _ = P.rest_ler("com", f"cliente_mapa?cliente_id=eq.{ident}&select=versao,lat_exato,lng_exato", token)
    atual = (atuais or [{}])[0]
    if int(atual.get("versao") or 0) != j["versao"]:
        raise P.Falha(409, "alguém alterou este endereço; recarregue")
    aviso = None
    try:
        if "lat" in j or "lng" in j:                          # clique no mapa
            if not all(isinstance(j.get(k), (int, float)) and not isinstance(j.get(k), bool) for k in ("lat", "lng")):
                raise P.Falha(400, "confira a localização")
            ponto = geo_link.extrair_coordenada_validada(f"{j['lat']},{j['lng']}")
        elif "localizacao" in j:                              # coordenada ou link colado; vazio tira o ponto
            local = _texto(P, j, "localizacao", 500, "a localização")
            ponto = ponto_de(local, resolver)
            if local and not ponto:
                aviso = "Endereço salvo sem ponto no mapa: a localização não trouxe coordenada."
        else:                                                 # campo ausente: o ponto que já havia fica
            ponto = ((_num(atual["lat_exato"]), _num(atual["lng_exato"]))
                     if atual.get("lat_exato") is not None else None)
    except geo_link.CoordenadaInvalida as erro:
        raise P.Falha(400, str(erro))
    r = P.rpc("cliente_endereco_gravar", {
        "p_cliente": ident, "p_versao_lida": j["versao"], "p_linha1": campos["linha1"] or None,
        "p_linha2": campos["linha2"] or None, "p_cidade": campos["cidade"] or None, "p_uf": campos["uf"] or None,
        "p_cep": campos["cep"] or None, "p_lat": ponto[0] if ponto else None, "p_lng": ponto[1] if ponto else None,
        "p_por": acesso["id"]})
    r = r if isinstance(r, dict) else {}
    if r.get("conflito"):
        return 409, {"conflito": True, "versao": r.get("versao"), "erro": "alguém alterou este endereço; recarregue"}
    if not r.get("ok"):
        raise P.Falha(502, "o banco não confirmou a gravação")
    esquecer_base()
    try:                                                      # acorda o serviço do CRM (o timer cobre a falha)
        with open(os.path.join(P.BASE, "ligar", "acordar"), "ab"):
            pass
    except OSError:
        pass
    P.registrar(acesso["email"], "cliente-endereco", str(ident))
    resposta = {"versao": r["versao"], "estado": r.get("estado"),
                "ponto": {"lat": ponto[0], "lng": ponto[1]} if ponto else None}
    if aviso:
        resposta["aviso"] = aviso
    return 200, resposta


# ── tile ────────────────────────────────────────────────────────────────────────────────────────
_tiles = None
_tiles_trava = threading.Lock()


def tiles():
    global _tiles
    with _tiles_trava:
        if _tiles is None:
            _tiles = mapa_tile.Tiles(os.environ.get("MAPA_CACHE_DIR", "/var/cache/qxfabe-mapa"), AGENTE)
        return _tiles


def responder_tile(porta, codigo, dado):
    porta.send_response(codigo)
    if codigo == 200:
        porta.send_header("Content-Type", "image/png")
        porta.send_header("Cache-Control", "private, max-age=86400")
        porta.send_header("X-Content-Type-Options", "nosniff")
    else:
        porta.send_header("Cache-Control", "no-store")
    porta.send_header("Content-Length", str(len(dado)))
    porta.end_headers()
    if dado:
        porta.wfile.write(dado)


# ── as rotas ────────────────────────────────────────────────────────────────────────────────────
def rotear(porta, metodo, caminho, g):
    """Chamado pelo portal.py para /api/clientes* e /api/mapa/*. Devolve True se atendeu."""
    P = _Portal(g)
    if metodo == "GET":
        t = ROTA_TILE.fullmatch(caminho)
        if t:
            porta.exigir("clientes")
            if not bandeira("CLIENTES_MAPA"):
                raise P.Falha(503, "o mapa está desligado; a lista continua")
            responder_tile(porta, *tiles().servir(*(int(v) for v in t.groups())))
            return True
        if caminho == "/api/clientes/mapa":
            a = porta.exigir("clientes")
            b = bandeiras()
            linhas = base(P, porta.cookies().get("gs_acesso"))
            porta.responder(200, {**resumo_mapa(linhas, b["mapa"]), "bandeiras": b,
                                  "pode_editar": b["edicao"] and P.pode(a, "clientes:endereco")})
            return True
        if caminho == "/api/clientes":
            a = porta.exigir("clientes")
            b = bandeiras()
            try:
                pagina = lista(base(P, porta.cookies().get("gs_acesso")), parse_qs(porta.path.partition("?")[2]))
            except ValueError as erro:
                raise P.Falha(400, str(erro))
            porta.responder(200, {**pagina, "bandeiras": b, "pode_editar": b["edicao"] and P.pode(a, "clientes:endereco")})
            return True
        f = ROTA_FICHA.fullmatch(caminho)
        if f:
            a = porta.exigir("clientes")
            b = bandeiras()
            porta.responder(200, {**ficha(P, porta.cookies().get("gs_acesso"), int(f.group(1))), "bandeiras": b,
                                  "pode_editar": b["edicao"] and P.pode(a, "clientes:endereco")})
            return True
        return False
    e = ROTA_ENDERECO.fullmatch(caminho)
    if metodo == "POST" and e:
        a = porta.exigir("clientes:endereco")
        if not bandeira("CLIENTES_EDICAO"):
            raise P.Falha(503, "a edição de endereço está desligada no momento")
        codigo, corpo = gravar_endereco(P, a, porta.cookies().get("gs_acesso"), int(e.group(1)), porta.corpo_json())
        porta.responder(codigo, corpo)
        return True
    return False
