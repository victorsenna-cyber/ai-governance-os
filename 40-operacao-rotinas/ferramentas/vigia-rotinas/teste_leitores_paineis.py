from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import patch

from leitores_paineis import PROJETO, projecao, secoes_financas

JANELA = datetime(2026, 11, 26, 15, tzinfo=timezone.utc)
INICIO = JANELA - timedelta(hours=1)
AGORA = JANELA + timedelta(minutes=4)
REV = "a" * 40
CHAVE = b"a" * 32


class Paineis(unittest.TestCase):
    def medir(self, ident, lado, payload, efetivo=JANELA):
        return list(projecao({"id": ident}, lado, payload, REV, INICIO, JANELA, AGORA, efetivo, CHAVE))

    def test_posicao_financeira_independe_da_ordem_e_do_formato_decimal(self):
        payload = dict(meta=dict(gerado_em=JANELA.isoformat(), commit=REV),
                       lancamentos=[dict(id="a", valor=2.45), dict(id="b", valor=10)], contas=[])
        remoto = dict(meta=dict(payload["meta"], commit=REV[:12]),
                      lancamentos=[dict(id="b", valor="10.00"), dict(id="a", valor="2.45")], contas=[])
        esperado, = self.medir("gha-financas-painel", "origem", payload)
        publicado, = self.medir("gha-financas-painel", "destino", remoto)
        self.assertEqual(esperado["versao"], publicado["versao"])
        remoto["lancamentos"][0]["valor"] = "10.01"
        divergente, = self.medir("gha-financas-painel", "destino", remoto)
        self.assertNotEqual(esperado["versao"], divergente["versao"])

    def test_leitura_financeira_mista_e_rejeitada(self):
        meta = dict(id=1, dados={}, atualizado_em=JANELA.isoformat())
        with patch("leitores_paineis.linhas_db", side_effect=[[meta], [], [],
                    [dict(meta, atualizado_em=AGORA.isoformat())]]):
            with self.assertRaisesRegex(ValueError, "mudou"):
                secoes_financas(object())

    def test_dia_publicado_e_projeto_sao_lidos_do_destino(self):
        conta = dict.fromkeys(PROJETO)
        conta.update(conta="Sintético", projeto="Plano", arquivos={"painel": "conta/painel"})
        d = dict(hoje="2026-11-26", contas=[conta])
        espera = self.medir("t-2026-10-28-016", "origem", d)
        atual = self.medir("t-2026-10-28-016", "destino", d)
        self.assertEqual([o["versao"] for o in espera], [o["versao"] for o in atual])
        self.assertNotIn("Sintético", str(atual))
        incoerente = dict(d, hoje="2026-11-25")
        antigo = self.medir("t-2026-10-28-016", "destino", incoerente)
        self.assertNotEqual([o["versao"] for o in espera], [o["versao"] for o in antigo])
        with self.assertRaisesRegex(ValueError, "data de referência"):
            self.medir("t-2026-10-28-016", "origem", incoerente)

    def test_publicacao_antes_do_acionamento_agendado_nao_atesta(self):
        payload = dict(hoje="2026-11-26", contas=[])
        self.assertEqual(self.medir("gha-projetos-painel", "destino", payload,
                                    JANELA - timedelta(seconds=1)), [])


if __name__ == "__main__":
    unittest.main()
