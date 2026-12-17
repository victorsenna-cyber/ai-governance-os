"""Fundo do mapa pelo portal (mapa_tile.py + rota /api/mapa/tile): faixa, cache, junção, concorrência, OSM lento,
429, PNG inválido, redirecionamento, tamanho, disco e sessão. Sem rede: o OSM é simulado.
   uso: python3 -B teste_mapa_tile.py"""
import http.client
import json
import os
import tempfile
import threading
import time
import unittest
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer

import apoio_teste_mapa as a
from apoio_teste_mapa import OSM, PNG_OK, Relogio, Resposta, mapa_tile

PONTES = (8, 85, 138)   # tile de zoom 8 sobre Pontes e Lacerda (MT)
SP_8 = (8, 94, 145)     # zoom 8 sobre São Paulo: fora da caixa MT+RO
SP_5 = (5, 11, 18)      # zoom 5 sobre São Paulo: dentro do Brasil


def tiles(osm=None, relogio=None):
    return mapa_tile.Tiles(tempfile.mkdtemp(), "QxfabeSistema/1.0 (+https://qxfabeqxmolds.com.br/)",
                           conexao=osm or OSM(), relogio=relogio or time.monotonic)


def arquivos(pasta):
    return [os.path.join(r, n) for r, _, ns in os.walk(pasta) for n in ns]


class Faixa(unittest.TestCase):
    def test_faixa_por_zoom(self):
        self.assertTrue(mapa_tile.na_faixa(*PONTES))
        self.assertTrue(mapa_tile.na_faixa(*SP_5), "zoom 4–7: o Brasil inteiro")
        self.assertFalse(mapa_tile.na_faixa(*SP_8), "zoom 8–18: só MT + RO")
        self.assertFalse(mapa_tile.na_faixa(5, 16, 10), "zoom 5 sobre a Europa")
        self.assertFalse(mapa_tile.na_faixa(3, 2, 4), "zoom abaixo de 4")
        self.assertFalse(mapa_tile.na_faixa(19, 0, 0), "zoom acima de 18")
        self.assertFalse(mapa_tile.na_faixa(8, 256, 137), "x fora do esquema")
        self.assertFalse(mapa_tile.na_faixa(8, -1, 137), "negativo")
        self.assertFalse(mapa_tile.na_faixa(8, "85", 137), "só inteiros")
        self.assertFalse(mapa_tile.na_faixa(True, 85, 137), "bool não é inteiro aqui")

    def test_fora_da_faixa_nao_toca_cache_nem_rede(self):
        osm = OSM()
        t = tiles(osm)
        self.assertEqual(t.servir(*SP_8), (204, b""))
        self.assertEqual((osm.pedidos, arquivos(t.pasta)), ([], []))


class Cache(unittest.TestCase):
    def test_cache_sem_chamada_externa(self):
        osm = OSM()
        t = tiles(osm)
        destino = t.caminho(*PONTES)
        os.makedirs(os.path.dirname(destino))
        with open(destino, "wb") as f:
            f.write(PNG_OK)
        self.assertEqual(t.servir(*PONTES), (200, PNG_OK))
        self.assertEqual((t.buscas, osm.pedidos), (0, []))

    def test_busca_grava_atomico_e_depois_serve_do_disco(self):
        osm = OSM()
        t = tiles(osm)
        self.assertEqual(t.servir(*PONTES), (200, PNG_OK))
        self.assertEqual(t.servir(*PONTES), (200, PNG_OK))
        self.assertEqual(t.buscas, 1, "segunda vez vem do cache")
        self.assertEqual(arquivos(t.pasta), [t.caminho(*PONTES)], "sem temporário sobrando")
        pedido = osm.pedidos[0]
        self.assertEqual(pedido["caminho"], "/8/85/138.png")
        self.assertIn("qxfabeqxmolds.com.br", pedido["cab"]["User-Agent"])
        self.assertNotIn("Cookie", pedido["cab"])

    def test_origem_fixa_https_8s(self):
        conexao = mapa_tile.Tiles(tempfile.mkdtemp(), "x").conexao()
        self.assertIsInstance(conexao, http.client.HTTPSConnection)
        self.assertEqual((conexao.host, conexao.port, conexao.timeout), ("tile.openstreetmap.org", 443, 8.0))

    def test_teto_de_disco_sai_o_mais_antigo(self):
        t = tiles()
        velho = mapa_tile.TETO_DISCO
        mapa_tile.TETO_DISCO = 3 * len(PNG_OK) + 10
        try:
            caminhos = []
            for i, y in enumerate((137, 138, 139, 140)):
                t.servir(8, 85, y)
                caminhos.append(t.caminho(8, 85, y))
                os.utime(caminhos[-1], (1000 + i, 1000 + i))
            t.servir(8, 86, 137)
        finally:
            mapa_tile.TETO_DISCO = velho
        restantes = arquivos(t.pasta)
        self.assertNotIn(caminhos[0], restantes, "o mais antigo saiu")
        self.assertIn(t.caminho(8, 86, 137), restantes, "o novo ficou")
        self.assertLessEqual(sum(os.path.getsize(c) for c in restantes), 3 * len(PNG_OK) + 10)


class Rede(unittest.TestCase):
    def test_png_invalido_nao_grava(self):
        t = tiles(OSM(lambda c: Resposta(200, b"GIF89a" + b"\0" * 50)))
        self.assertEqual(t.servir(*PONTES)[0], 503)
        self.assertEqual(arquivos(t.pasta), [])

    def test_maior_que_256kb_nao_grava(self):
        t = tiles(OSM(lambda c: Resposta(200, PNG_OK + b"\0" * (256 * 1024))))
        self.assertEqual(t.servir(*PONTES)[0], 503)
        self.assertEqual(arquivos(t.pasta), [])

    def test_redirecionamento_nao_se_segue(self):
        osm = OSM(lambda c: Resposta(301, b"", {"Location": "https://outro.invalid/x.png"}))
        t = tiles(osm)
        self.assertEqual(t.servir(*PONTES)[0], 503)
        self.assertEqual(len(osm.pedidos), 1, "uma ida só, ao host fixo")

    def test_429_pausa_60s_e_cache_segue(self):
        relogio = Relogio()
        estado = {"codigo": 429}
        osm = OSM(lambda c: Resposta(estado["codigo"], PNG_OK))
        t = tiles(osm, relogio)
        destino = t.caminho(8, 86, 137)
        os.makedirs(os.path.dirname(destino))
        with open(destino, "wb") as f:
            f.write(PNG_OK)
        self.assertEqual(t.servir(*PONTES)[0], 503)
        estado["codigo"] = 200
        self.assertEqual(t.servir(8, 85, 138)[0], 503, "em pausa: 503 na hora")
        self.assertEqual(t.buscas, 1, "nenhuma busca durante a pausa")
        self.assertEqual(t.servir(8, 86, 137), (200, PNG_OK), "o cache segue servindo")
        relogio.t += 61
        self.assertEqual(t.servir(*PONTES), (200, PNG_OK), "depois de 60 s volta a buscar")

    def test_5xx_tambem_pausa(self):
        relogio = Relogio()
        t = tiles(OSM(lambda c: Resposta(502)), relogio)
        t.servir(*PONTES)
        self.assertGreater(t.pausa_ate, relogio.t + 59)

    def test_pedidos_iguais_se_juntam(self):
        osm = OSM(atraso=0.4)
        t = tiles(osm)
        with ThreadPoolExecutor(6) as ex:
            res = list(ex.map(lambda _: t.servir(*PONTES), range(6)))
        self.assertEqual({r[0] for r in res}, {200})
        self.assertEqual(t.buscas, 1, "um busca, os outros esperam o mesmo resultado")

    def test_no_maximo_2_em_voo_e_503_rapido(self):
        osm = OSM(atraso=2.5)
        t = tiles(osm)
        inicio = time.monotonic()
        with ThreadPoolExecutor(5) as ex:
            futuros = [ex.submit(lambda y=y: (t.servir(8, 85, y)[0], time.monotonic() - inicio)) for y in range(137, 142)]
            res = [f.result() for f in futuros]
        self.assertEqual(osm.max_abertas, 2)
        recusados = [d for c, d in res if c == 503]
        self.assertEqual(len(recusados), 3)
        self.assertTrue(all(d < 1.8 for d in recusados), f"503 em ~1 s: {recusados}")


class Rota(unittest.TestCase):
    def setUp(self):
        a.cm._tiles = tiles(OSM())

    def test_sem_sessao_401(self):
        c, _, _ = a.chamar("GET", "/api/mapa/tile/8/85/137.png")
        self.assertEqual(c, 401)

    def test_papel_sem_clientes_403(self):
        c, _, _ = a.chamar("GET", "/api/mapa/tile/8/85/137.png", quem="tk-log")
        self.assertEqual(c, 403)

    def test_png_pela_rota(self):
        c, corpo, r = a.chamar("GET", "/api/mapa/tile/8/85/137.png", quem="tk-fin")
        cab = dict(r.saida)
        self.assertEqual((c, corpo, cab["Content-Type"]), (200, PNG_OK, "image/png"))
        self.assertEqual(cab["X-Content-Type-Options"], "nosniff")

    def test_caminho_nao_inteiro_nao_chega_ao_cache(self):
        for caminho in ("/api/mapa/tile/8/a/137.png", "/api/mapa/tile/8/85/137.5.png", "/api/mapa/tile/8/../137.png",
                        "/api/mapa/tile/8/85/137.jpg", "/api/mapa/tile/999/1/1.png"):
            with self.subTest(caminho=caminho):
                c, _, _ = a.chamar("GET", caminho, quem="tk-dono")
                self.assertIn(c, (204, 404))
        self.assertEqual(a.cm._tiles.buscas, 0)
        self.assertEqual(arquivos(a.cm._tiles.pasta), [])

    def test_fora_da_caixa_204(self):
        c, _, _ = a.chamar("GET", "/api/mapa/tile/8/94/146.png", quem="tk-dono")
        self.assertEqual(c, 204)

    def test_bandeira_mapa_desligada(self):
        os.environ["CLIENTES_MAPA"] = "0"
        try:
            c, _, _ = a.chamar("GET", "/api/mapa/tile/8/85/137.png", quem="tk-dono")
        finally:
            del os.environ["CLIENTES_MAPA"]
        self.assertEqual(c, 503)
        self.assertEqual(a.cm._tiles.buscas, 0, "modo só lista não pede tile")


class OsmLento(unittest.TestCase):
    """Portal real (ThreadingHTTPServer) com o OSM simulado lento: a lista responde enquanto os tiles esperam."""

    def test_lista_responde_em_menos_de_500ms(self):
        a.B.clientes = {i: {"id": i, "nome": f"Cliente {i}", "cidade": "CIDADE A", "ultima_compra": None,
                            "id_crm": None, "codigo_erp": None, "tipo_crm": "pessoa"} for i in range(1, 301)}
        a.cm.esquecer_base()
        osm = OSM(atraso=4.0)
        a.cm._tiles = tiles(osm)
        servidor = ThreadingHTTPServer(("127.0.0.1", 0), a.p.Porta)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{servidor.server_address[1]}"

        def pedir(caminho):
            req = urllib.request.Request(base + caminho, headers={"Cookie": "gs_acesso=tk-ven"})
            try:
                with urllib.request.urlopen(req, timeout=15) as r:
                    return r.status, r.read()
            except urllib.error.HTTPError as e:
                with e:
                    return e.code, e.read()
        try:
            with ThreadPoolExecutor(8) as ex:
                tiles_futuros = [ex.submit(pedir, f"/api/mapa/tile/8/{x}/137.png") for x in range(84, 90)]
                time.sleep(0.3)                       # os tiles já estão esperando o OSM
                tempos = []
                for caminho in ("/api/clientes?pagina=1", "/api/clientes/mapa", "/api/clientes/1"):
                    t0 = time.monotonic()
                    c, corpo = pedir(caminho)
                    tempos.append((caminho, c, time.monotonic() - t0))
                ainda = sum(1 for f in tiles_futuros if not f.done())
                codigos = sorted(f.result()[0] for f in tiles_futuros)
        finally:
            servidor.shutdown()
            servidor.server_close()
        for caminho, c, dt in tempos:
            print(f"    {caminho}: {c} em {dt * 1000:.0f} ms (tiles esperando o OSM: {ainda} no fim da medida)")
            self.assertEqual(c, 200)
            self.assertLess(dt, 0.5, caminho)
        self.assertGreater(ainda, 0, "a medida aconteceu com tiles em espera")
        self.assertEqual(osm.max_abertas, 2)
        self.assertEqual(codigos.count(200), 2)
        self.assertEqual(codigos.count(503), 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
