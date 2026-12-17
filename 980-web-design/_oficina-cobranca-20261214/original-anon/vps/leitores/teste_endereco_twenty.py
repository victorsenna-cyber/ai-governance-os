"""Aceite da fila do endereço (endereco_twenty.py) com banco e CRM em memória: sucesso, erro, A/B, resposta
incerta reconciliada, sem duplicar, dois consumidores, timeout de 20 s e a forma do PATCH no Twenty.
A fila simulada segue a regra da 0014 (reservar com token, confirmar condicionado a token e versão); a função
SQL de verdade se prova no supabase/tests/teste_endereco_0014.cjs. Nenhum dado real.
   uso: python3 -B teste_endereco_twenty.py"""
import io
import json
import os
import sys
import unittest
import urllib.error
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import endereco_twenty as e  # noqa: E402

PESSOA = "11111111-2222-4333-8444-555555555555"
EMPRESA = "66666666-7777-4888-8999-000000000000"


class Fila:
    """public.cliente_endereco_reservar/confirmar em memória (a parte que o serviço depende)."""

    def __init__(self):
        self.linhas, self.seq, self.log = {}, 0, []

    def tela(self, cliente, id_crm, tipo, **campos):
        l = self.linhas.setdefault(cliente, {"cliente_id": cliente, "id_crm": id_crm, "tipo_crm": tipo, "versao": 0,
                                             "tentativas": 0, "token": None, "estado": "pendente"})
        l.update(campos=dict(campos), versao=l["versao"] + 1)
        if l["estado"] != "enviando":
            l.update(estado="pendente", tentativas=0)

    def reservar(self):
        for l in sorted(self.linhas.values(), key=lambda x: x["cliente_id"]):
            if l["estado"] in ("pendente",) or (l["estado"] == "erro" and l.get("liberado")):
                self.seq += 1
                l.update(estado="enviando", token=f"tk{self.seq}", liberado=False)
                return [{"cliente_id": l["cliente_id"], "id_crm": l["id_crm"], "tipo_crm": l["tipo_crm"],
                         "versao": l["versao"], "envio_token": l["token"],
                         "campos": {**l["campos"], "tentativas": l["tentativas"]}}]
        return []

    def confirmar(self, item, ok, erro=None):
        l = self.linhas[item["cliente_id"]]
        if l["token"] != item["envio_token"]:
            return {"ignorado": "token"}
        l["token"] = None
        if ok:
            l["estado"] = "espelhado" if l["versao"] == item["versao"] else "pendente"
            l["tentativas"], l["erro"] = 0, None
        elif l["versao"] == item["versao"]:
            l.update(estado="erro", tentativas=l["tentativas"] + 1, erro=erro)
        else:
            l.update(estado="pendente", tentativas=0, erro=None)
        self.log.append((item["cliente_id"], item["versao"], ok, erro))
        return {"ok": True, "estado": l["estado"]}


class CRM:
    def __init__(self):
        self.registros, self.gravacoes, self.leituras = {}, [], 0
        self.falhar_antes = self.falhar_depois = 0
        self.durante = None

    def ler(self, item):
        self.leituras += 1
        return dict(self.registros.get(item["id_crm"], {}))

    def gravar(self, item, quero):
        if self.falhar_antes:
            self.falhar_antes -= 1
            raise e.FalhaTwenty("CRM recusou (HTTP 500)")
        if self.durante:
            self.durante(); self.durante = None
        self.registros[item["id_crm"]] = dict(quero)
        self.gravacoes.append((item["id_crm"], e.caminho(item)[1], dict(quero)))
        if self.falhar_depois:                      # o Twenty aceitou, a resposta se perdeu
            self.falhar_depois -= 1
            raise e.FalhaTwenty("sem resposta do CRM")


CAMPOS = dict(linha1="Rua Exemplo, 1", linha2="Fundos · Centro", cidade="PONTES E LACERDA", uf="MT",
              cep="78250000", lat=-15.21, lng=-59.34)


class Servico(unittest.TestCase):
    def setUp(self):
        self.fila, self.crm = Fila(), CRM()

    def test_sucesso_pessoa_com_ponto(self):
        self.fila.tela(1, PESSOA, "pessoa", **CAMPOS)
        self.assertEqual(e.drenar(self.fila, self.crm), (1, 0))
        self.assertEqual(self.fila.linhas[1]["estado"], "espelhado")
        self.assertEqual(self.crm.gravacoes, [(PESSOA, "endereco", {
            "addressStreet1": "Rua Exemplo, 1", "addressStreet2": "Fundos · Centro", "addressCity": "PONTES E LACERDA",
            "addressState": "MT", "addressPostcode": "78250000", "addressLat": -15.21, "addressLng": -59.34})])
        self.assertEqual(self.crm.leituras, 0, "primeira tentativa não precisa reconciliar")

    def test_empresa_vai_em_address_e_sem_ponto_vai_nulo(self):
        self.fila.tela(2, EMPRESA, "empresa", linha1="Rod. Exemplo, km 1", cidade="JAURU", lat=None, lng=None)
        e.drenar(self.fila, self.crm)
        _, campo, quero = self.crm.gravacoes[0]
        self.assertEqual((campo, quero["addressLat"], quero["addressLng"], quero["addressStreet2"]), ("address", None, None, ""))

    def test_erro_fica_na_fila_com_a_mensagem(self):
        self.crm.falhar_antes = 1
        self.fila.tela(1, PESSOA, "pessoa", **CAMPOS)
        with patch("builtins.print"):
            self.assertEqual(e.drenar(self.fila, self.crm), (0, 1))
        l = self.fila.linhas[1]
        self.assertEqual((l["estado"], l["tentativas"], l["erro"]), ("erro", 1, "CRM recusou (HTTP 500)"))
        self.assertEqual(self.crm.gravacoes, [])

    def test_resposta_incerta_reconciliada_sem_duplicar(self):
        self.crm.falhar_depois = 1
        self.fila.tela(1, PESSOA, "pessoa", **CAMPOS)
        with patch("builtins.print"):
            self.assertEqual(e.drenar(self.fila, self.crm), (0, 1))
        self.assertEqual(self.fila.linhas[1]["estado"], "erro")
        self.fila.linhas[1]["liberado"] = True        # passou a proxima_tentativa
        self.assertEqual(e.drenar(self.fila, self.crm), (1, 0))
        self.assertEqual(self.fila.linhas[1]["estado"], "espelhado")
        self.assertEqual((len(self.crm.gravacoes), self.crm.leituras), (1, 1), "leu, viu que já estava, só confirmou")

    def test_reconciliacao_que_nao_bate_grava(self):
        self.crm.falhar_antes = 1
        self.fila.tela(1, PESSOA, "pessoa", **CAMPOS)
        with patch("builtins.print"):
            e.drenar(self.fila, self.crm)
        self.fila.linhas[1]["liberado"] = True
        e.drenar(self.fila, self.crm)
        self.assertEqual((len(self.crm.gravacoes), self.crm.leituras, self.fila.linhas[1]["estado"]), (1, 1, "espelhado"))

    def test_edicao_b_durante_o_envio_de_a(self):
        self.fila.tela(1, PESSOA, "pessoa", **CAMPOS)
        b = {**CAMPOS, "linha1": "Rua Nova, 2"}
        self.crm.durante = lambda: self.fila.tela(1, PESSOA, "pessoa", **b)
        self.assertEqual(e.drenar(self.fila, self.crm), (2, 0))
        self.assertEqual([g[2]["addressStreet1"] for g in self.crm.gravacoes], ["Rua Exemplo, 1", "Rua Nova, 2"])
        self.assertEqual(self.fila.linhas[1]["estado"], "espelhado")
        self.assertEqual([x[1] for x in self.fila.log], [1, 2], "A confirmou como A (voltou a pendente), B depois")

    def test_token_velho_e_ignorado(self):
        self.fila.tela(1, PESSOA, "pessoa", **CAMPOS)
        primeiro = self.fila.reservar()[0]
        self.fila.linhas[1]["token"] = "tk-outro-consumidor"   # lease vencido, outro consumidor reservou
        self.assertEqual(self.fila.confirmar(primeiro, True), {"ignorado": "token"})
        self.assertEqual(self.fila.linhas[1]["estado"], "enviando")

    def test_um_cliente_por_reserva(self):
        chamadas = []
        fila = Fila()
        fila.tela(1, PESSOA, "pessoa", **CAMPOS)
        fila.tela(2, EMPRESA, "empresa", **CAMPOS)
        real = fila.reservar
        fila.reservar = lambda: chamadas.append(1) or real()
        self.assertEqual(e.drenar(fila, self.crm), (2, 0))
        self.assertEqual(len(chamadas), 3, "uma reserva por cliente (lease novo a cada um) e a vazia")

    def test_teto_por_rodada(self):
        fila = Fila()
        for i in range(5):
            fila.tela(i + 1, PESSOA, "pessoa", **CAMPOS)
        self.assertEqual(e.drenar(fila, self.crm, maximo=3), (3, 0))

    def test_igual_tolera_vazio_e_arredondamento(self):
        quero = e.desejado({"linha1": "Rua", "lat": -15.2, "lng": -59.3})
        self.assertTrue(e.igual({"addressStreet1": "Rua ", "addressStreet2": None, "addressCity": "",
                                 "addressLat": -15.2000004, "addressLng": -59.3}, quero))
        self.assertFalse(e.igual({"addressStreet1": "Rua", "addressLat": None, "addressLng": None}, quero))


class Resposta:
    def __init__(self, corpo):
        self.corpo = json.dumps(corpo).encode()

    def read(self):
        return self.corpo

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class TwentyHTTP(unittest.TestCase):
    def test_patch_e_timeout_20s(self):
        pedidos = []

        def abrir(pedido, timeout):
            pedidos.append((pedido.get_method(), pedido.full_url, json.loads(pedido.data or b"null"), timeout,
                            pedido.headers))
            return Resposta({"data": {"updatePerson": {"id": PESSOA}}})
        t = e.Twenty("chave-teste", abrir=abrir)
        t.gravar({"id_crm": PESSOA, "tipo_crm": "pessoa"}, e.desejado(CAMPOS))
        metodo, url, corpo, tempo, cab = pedidos[0]
        self.assertEqual((metodo, url.rsplit("/", 2)[-2:], tempo), ("PATCH", ["people", PESSOA], 20))
        self.assertEqual(set(corpo), {"endereco"})
        self.assertEqual(corpo["endereco"]["addressLat"], -15.21)
        self.assertTrue(url.startswith(e.CRM + "/"))

    def test_ler_empresa(self):
        t = e.Twenty("k", abrir=lambda p, timeout: Resposta({"data": {"company": {"address": {"addressCity": "JAURU"}}}}))
        self.assertEqual(t.ler({"id_crm": EMPRESA, "tipo_crm": "empresa"}), {"addressCity": "JAURU"})

    def test_erro_sem_resposta_bruta(self):
        def abrir(p, timeout):
            raise urllib.error.HTTPError(p.full_url, 500, "x", {}, io.BytesIO(b'{"nome":"Fulano Sigiloso"}'))
        t = e.Twenty("k", abrir=abrir)
        with self.assertRaises(e.FalhaTwenty) as erro:
            t.gravar({"id_crm": PESSOA, "tipo_crm": "pessoa"}, e.desejado(CAMPOS))
        self.assertEqual(str(erro.exception), "CRM recusou (HTTP 500)")

        def nao_achou(p, timeout):
            raise urllib.error.HTTPError(p.full_url, 404, "x", {}, io.BytesIO(b""))
        with self.assertRaisesRegex(e.FalhaTwenty, "não encontrado"):
            e.Twenty("k", abrir=nao_achou).ler({"id_crm": PESSOA, "tipo_crm": "pessoa"})

    def test_timeout_vira_falha_curta(self):
        def lento(p, timeout):
            raise TimeoutError
        with self.assertRaisesRegex(e.FalhaTwenty, "sem resposta"):
            e.Twenty("k", abrir=lento).ler({"id_crm": PESSOA, "tipo_crm": "pessoa"})


class Rodada(unittest.TestCase):
    def test_0014_ausente_nao_derruba_o_ligar(self):
        with patch.object(e, "Banco", return_value=type("B", (), {"url": "https://x.invalid/rest/v1/", "cab": {}})()), \
             patch.object(e, "http", side_effect=RuntimeError("POST cliente_endereco_reservar: HTTP 404")), \
             patch("builtins.print"):
            self.assertEqual(e.rodar("k"), 0)

    def test_banco_fora_conta_falha(self):
        with patch.object(e, "Banco", return_value=type("B", (), {"url": "https://x.invalid/rest/v1/", "cab": {}})()), \
             patch.object(e, "http", side_effect=RuntimeError("POST x: sem resposta")), \
             patch("builtins.print"):
            self.assertEqual(e.rodar("k"), 1)

    def test_rpcs_com_os_nomes_da_0014(self):
        chamadas = []

        def http(metodo, url, cab, corpo=None, tentativas=4):
            chamadas.append((url.rsplit("/", 1)[-1], corpo, tentativas))
            if url.endswith("reservar"):
                return ([{"cliente_id": 1, "id_crm": PESSOA, "tipo_crm": "pessoa", "versao": 4, "envio_token": "t",
                          "campos": {**CAMPOS, "tentativas": 0}}] if len(chamadas) == 1 else []), {}
            return {"ok": True}, {}
        crm = CRM()
        with patch.object(e, "http", side_effect=http):
            fila = e.Fila(type("B", (), {"url": "https://x.invalid/rest/v1/", "cab": {}})())
            self.assertEqual(e.drenar(fila, crm), (1, 0))
        self.assertEqual(chamadas[0], ("cliente_endereco_reservar", {"p_limite": 1}, 1))
        self.assertEqual(chamadas[1][0:2], ("cliente_endereco_confirmar",
                         {"p_cliente": 1, "p_versao": 4, "p_token": "t", "p_ok": True, "p_erro": None}))


if __name__ == "__main__":
    unittest.main(verbosity=2)
