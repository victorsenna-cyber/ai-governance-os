"""Fundo do mapa de clientes servido pelo próprio portal (28/11/2026, D4 do plano do mapa).

O navegador só fala com o sistema (a CSP do Caddy não muda): o portal busca o tile no OpenStreetMap,
guarda em disco e devolve. Limites, na ordem em que agem (revisão do Astra, achado "tiles podem ocupar
o portal"):

  1. z/x/y inteiros e dentro da faixa ANTES de tocar o cache: zoom 4 a 7 só tiles que tocam o Brasil,
     8 a 18 só os que tocam MT + RO (lat -19..-7, lng -67..-50); fora → 204, sem disco e sem rede;
  2. cache em disco (MAPA_CACHE_DIR, fora do repositório), teto de 500 MB: sai o mais antigo;
  3. falta no cache: no máximo 2 buscas ao OSM em voo (quem não consegue vaga em 1 s recebe 503 rápido),
     pedidos do mesmo tile em voo se juntam (um busca, os outros esperam o mesmo resultado);
  4. a busca: origem fixa https://tile.openstreetmap.org, sem seguir redirecionamento, sem cookie,
     User-Agent identificado, 8 s, teto de 256 KB, assinatura PNG conferida antes de gravar, gravação
     por arquivo temporário + os.replace;
  5. 429 ou 5xx do OSM → 60 s sem buscar (o cache segue servindo; o resto responde 503 na hora).

O portal é um ThreadingHTTPServer (uma thread por pedido): a espera de um tile ocupa só a thread dele,
nunca a lista nem a ficha. Só biblioteca padrão.
"""
import http.client
import math
import os
import tempfile
import threading
import time

ORIGEM_HOST = "tile.openstreetmap.org"           # fixo: o pedido nunca escolhe o host
ZOOM_MIN, ZOOM_MAX, ZOOM_REGIAO = 4, 18, 8
CAIXA_BRASIL = (-34.0, 6.0, -74.0, -28.0)         # lat_min, lat_max, lng_min, lng_max
CAIXA_REGIAO = (-19.0, -7.0, -67.0, -50.0)        # MT + RO
EM_VOO = 2
ESPERA_VAGA = 1.0
TEMPO = 8.0
TETO_TILE = 256 * 1024
PAUSA = 60.0
TETO_DISCO = 500 * 1024 * 1024
PNG = b"\x89PNG\r\n\x1a\n"


def caixa_do_tile(z, x, y):
    """(lat_min, lat_max, lng_min, lng_max) do tile z/x/y (Web Mercator, o esquema do OSM)."""
    n = 2 ** z
    lng_min, lng_max = x / n * 360.0 - 180.0, (x + 1) / n * 360.0 - 180.0
    lat = lambda t: math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * t / n))))
    return lat(y + 1), lat(y), lng_min, lng_max


def na_faixa(z, x, y):
    """O tile existe no esquema e toca a caixa do zoom dele. Só inteiros entram (a rota já filtra)."""
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in (z, x, y)):
        return False
    if not ZOOM_MIN <= z <= ZOOM_MAX or not (0 <= x < 2 ** z and 0 <= y < 2 ** z):
        return False
    a_min, a_max, o_min, o_max = caixa_do_tile(z, x, y)
    c_amin, c_amax, c_omin, c_omax = CAIXA_REGIAO if z >= ZOOM_REGIAO else CAIXA_BRASIL
    return a_max > c_amin and a_min < c_amax and o_max > c_omin and o_min < c_omax


class _EmVoo:
    __slots__ = ("pronto", "dado")

    def __init__(self):
        self.pronto, self.dado = threading.Event(), None


class Tiles:
    """Um por processo. Testes criam o seu com diretório, conexão e relógio falsos."""

    def __init__(self, pasta, agente, conexao=None, relogio=time.monotonic):
        self.pasta = pasta
        self.agente = agente
        self.conexao = conexao or (lambda: http.client.HTTPSConnection(ORIGEM_HOST, 443, timeout=TEMPO))
        self.relogio = relogio
        self.vagas = threading.BoundedSemaphore(EM_VOO)
        self.trava = threading.Lock()
        self.em_voo = {}
        self.pausa_ate = 0.0
        self.bytes_disco = None        # medido no primeiro uso
        self.buscas = 0                # quantas vezes o OSM foi chamado (os testes conferem)

    # ── disco ──────────────────────────────────────────────────────────────────────
    def caminho(self, z, x, y):
        return os.path.join(self.pasta, str(z), str(x), f"{y}.png")

    def do_cache(self, z, x, y):
        arquivo = self.caminho(z, x, y)
        try:
            with open(arquivo, "rb") as f:
                dado = f.read(TETO_TILE + 1)
        except OSError:
            return None
        if not dado.startswith(PNG) or len(dado) > TETO_TILE:
            return None
        try:
            os.utime(arquivo)          # o mais usado não é o mais antigo
        except OSError:
            pass
        return dado

    def _medir(self):
        total = 0
        for raiz, _, nomes in os.walk(self.pasta):
            for nome in nomes:
                try:
                    total += os.path.getsize(os.path.join(raiz, nome))
                except OSError:
                    pass
        return total

    def _aparar(self):
        """Teto de disco: sai o tile de mtime mais antigo até caber em 90% do teto."""
        arquivos = []
        for raiz, _, nomes in os.walk(self.pasta):
            for nome in nomes:
                c = os.path.join(raiz, nome)
                try:
                    s = os.stat(c)
                except OSError:
                    continue
                arquivos.append((s.st_mtime, s.st_size, c))
        total = sum(a[1] for a in arquivos)
        for _, tamanho, c in sorted(arquivos):
            if total <= TETO_DISCO * 0.9:
                break
            try:
                os.remove(c)
                total -= tamanho
            except OSError:
                pass
        self.bytes_disco = total

    def gravar(self, z, x, y, dado):
        destino = self.caminho(z, x, y)
        try:
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            fd, temporario = tempfile.mkstemp(dir=os.path.dirname(destino), prefix=".tile-", suffix=".tmp")
        except OSError:
            return                     # disco cheio ou sem permissão: o tile vai ao navegador, só não fica
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(dado)
            os.replace(temporario, destino)
        except OSError:
            try:
                os.remove(temporario)
            except OSError:
                pass
            return
        with self.trava:
            if self.bytes_disco is None:
                self.bytes_disco = self._medir()
            else:
                self.bytes_disco += len(dado)
            if self.bytes_disco > TETO_DISCO:
                self._aparar()

    # ── rede ───────────────────────────────────────────────────────────────────────
    def buscar(self, z, x, y):
        """Uma ida ao OSM. Devolve os bytes do PNG ou None. Nunca segue redirecionamento."""
        self.buscas += 1
        limite = self.relogio() + TEMPO
        conexao = self.conexao()
        try:
            conexao.request("GET", f"/{z}/{x}/{y}.png", headers={
                "User-Agent": self.agente, "Accept": "image/png", "Connection": "close"})
            resposta = conexao.getresponse()
            if resposta.status == 429 or resposta.status >= 500:
                self.pausa_ate = self.relogio() + PAUSA
                return None
            if resposta.status != 200:        # 3xx inclusive: não se segue
                return None
            partes, total = [], 0
            while True:
                if self.relogio() > limite:
                    return None
                bloco = resposta.read(16384)
                if not bloco:
                    break
                total += len(bloco)
                if total > TETO_TILE:
                    return None
                partes.append(bloco)
            dado = b"".join(partes)
            return dado if dado.startswith(PNG) else None
        except (OSError, http.client.HTTPException):
            return None
        finally:
            try:
                conexao.close()
            except Exception:
                pass

    # ── a rota ─────────────────────────────────────────────────────────────────────
    def servir(self, z, x, y):
        """(código, bytes). 204 fora da faixa · 200 com o PNG · 503 sem tile agora."""
        if not na_faixa(z, x, y):
            return 204, b""
        dado = self.do_cache(z, x, y)
        if dado:
            return 200, dado
        if self.relogio() < self.pausa_ate:
            return 503, b""
        chave = (z, x, y)
        with self.trava:
            voo = self.em_voo.get(chave)
            lider = voo is None
            if lider:
                voo = self.em_voo[chave] = _EmVoo()
        if not lider:
            voo.pronto.wait(TEMPO + ESPERA_VAGA + 1)
            return (200, voo.dado) if voo.dado else (503, b"")
        try:
            if not self.vagas.acquire(timeout=ESPERA_VAGA):
                return 503, b""
            try:
                if self.relogio() < self.pausa_ate:
                    return 503, b""
                voo.dado = self.buscar(z, x, y)
            finally:
                self.vagas.release()
            if voo.dado:
                self.gravar(z, x, y, voo.dado)
                return 200, voo.dado
            return 503, b""
        finally:
            with self.trava:
                self.em_voo.pop(chave, None)
            voo.pronto.set()
