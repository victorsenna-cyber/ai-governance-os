from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from leitores_entregas_locais import (MEDICAO, N0, PRODUCAO, desfecho, medicao_entregue,
                                       medicao_esperada, n0_devidos)
from leitores_fila_local import TAREFAS
from coletar_controles import conciliar

ID = "T-2026-11-26-100"
JANELA = datetime(2026, 11, 26, 9, tzinfo=timezone.utc)
AGORA = JANELA + timedelta(minutes=2)
CHAVE = b"t" * 32
REV = "a" * 40


class EntregasLocais(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.rel = "artefatos/teste.md"
        self.saida = self.repo / self.rel
        self.saida.parent.mkdir()
        self.gravar(self.saida, "artefato sintético")

    def gravar(self, caminho, texto):
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(texto, encoding="utf-8")
        os.utime(caminho, (AGORA.timestamp(), AGORA.timestamp()))

    def resultado(self, pasta, nivel="N0", verificado="True"):
        return (f"---\nid: {ID}\nsaida: {self.rel}\n---\n\n## Log\n"
                f"- 2026-11-26 06:01 · fim · nível {nivel} · 3s · ok · tokens — · verificação: {verificado} → {pasta}\n")

    def test_n0_exige_verificacao_quando_declarada(self):
        card = {"id": ID, "saida": self.rel, "verificacao": "teste"}
        arq = self.repo / TAREFAS / "entregue" / (ID + ".md")
        self.gravar(arq, self.resultado("entregue", verificado="sem"))
        self.assertIsNone(desfecho(self.repo, card, N0, JANELA, AGORA, CHAVE))
        self.gravar(arq, self.resultado("entregue"))
        self.assertEqual(set(desfecho(self.repo, card, N0, JANELA, AGORA, CHAVE)[1]),
                         {"artefato_da_task", "revisao_validada"})

    def test_entregavel_precisa_artigo_real_e_etapa_registrada(self):
        card = {"id": ID, "saida": self.rel}
        arq = self.repo / TAREFAS / "revisao" / (ID + ".md")
        self.gravar(arq, self.resultado("revisao", "N4", "sem"))
        self.assertTrue(desfecho(self.repo, card, PRODUCAO, JANELA, AGORA, CHAVE))
        self.saida.write_text("")
        self.assertIsNone(desfecho(self.repo, card, PRODUCAO, JANELA, AGORA, CHAVE))

    def test_agenda_e_dependencias_de_n0(self):
        base = dict(id=ID, nivel_minimo="N0", estado="pronta", comando="teste", depende_de="ANTERIOR")
        with patch("leitores_entregas_locais.fotografia", side_effect=[{ID: base}, {}, {ID: base}, {"ANTERIOR": {}}]):
            self.assertEqual(list(n0_devidos(self.repo, REV, JANELA)), [])
            self.assertEqual(list(n0_devidos(self.repo, REV, JANELA)), [base])

    def test_medicao_usa_os_numeros_e_verificacao_da_mesma_rodada(self):
        med = SimpleNamespace(CAMPOS=("in", "novo", "lido", "out"),
                              ler=lambda dias: ([{"uso": {"in": 10, "novo": 20, "lido": 30, "out": 40}}], {}, None))
        with patch("leitores_entregas_locais.modulo", side_effect=[med, SimpleNamespace(medir=lambda _: {"total": 345})]):
            esperado = medicao_esperada(self.repo)
        self.gravar(self.repo / "40-operacao-rotinas/tokens/SEMANA-2026-S48.md",
                    "# TOKENS — 14 dias até 26/11/2026 06:01\n"
                    "| **total** | 1 | 10 | 20 | 30 | 40 | **100** |\n"
                    "**total: 345 caracteres (~98 tokens)**\n")
        task = self.repo / TAREFAS / "entregue" / (MEDICAO.upper() + ".md")
        self.gravar(task, self.resultado("entregue", verificado="sem"))
        self.assertIsNone(medicao_entregue(self.repo, JANELA, AGORA, CHAVE))
        self.gravar(task, self.resultado("entregue"))
        valores, _, provas = medicao_entregue(self.repo, JANELA, AGORA, CHAVE)
        self.assertEqual(valores, esperado)
        self.assertEqual(set(provas), {"medicao_de_contexto", "teto_confirmado"})
        perfil = Path(__file__).with_name("perfis-coleta-lote-4.json")
        alternativas = [set(p) for p in json.loads(perfil.read_text("utf-8"))[MEDICAO]]
        self.assertFalse(conciliar({"id":"v"}, {"id":("v",provas)}, alternativas, "sim"))
        self.assertTrue(conciliar({"id":"v"}, {"id":("v",{})}, alternativas, "sim"))
        self.gravar(task, self.resultado("entregue").replace("06:01","03:00"))
        self.assertIsNone(medicao_entregue(self.repo, JANELA, AGORA, CHAVE))


if __name__ == "__main__":
    unittest.main()
