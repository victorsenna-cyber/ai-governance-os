from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from leitores_medicoes_locais import (AUTONOMIA, DECISOES, DERIVADOS, VOZ, captadas, esperado,
                                      fotografia_task, relatorio_lido)

JANELA = datetime(2026, 11, 26, 9, tzinfo=timezone.utc)
AGORA = JANELA + timedelta(minutes=10)
CHAVE = b"m" * 32
TAB = "| Indicador | Valor |\n|---|---|\n| x | 8 |\n"
REV = "a" * 40


class Medicoes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.arq = self.base / "saida.md"

    def test_autonomia_confere_tabela_da_data_e_da_janela(self):
        (self.base / "exemplo.jsonl").write_text("")
        log = self.base / "log"
        log.write_text("")
        m = SimpleNamespace(PROJ=self.base, LOG=log, medir=lambda n: n, relatorio=lambda n, d: TAB)
        self.arq.write_text("## Semana até 26/11/2026 (últimos 7 dias)\n" + TAB, encoding="utf-8")
        versao, provas = relatorio_lido(self.base, "", self.arq, AUTONOMIA, JANELA, CHAVE)
        self.assertEqual(versao, esperado(m, JANELA, AUTONOMIA, CHAVE))
        self.assertIn("relatorio_do_intervalo", provas)
        self.arq.write_text("## Semana até 26/11/2026 (últimos 6 dias)\n" + TAB, encoding="utf-8")
        self.assertIsNone(relatorio_lido(self.base, "", self.arq, AUTONOMIA, JANELA, CHAVE))

    def test_voz_exige_doze_semanas_e_mede_versao(self):
        m = SimpleNamespace(medir=lambda n: ({n: 1}, []), tabela=lambda v: TAB)
        self.arq.write_text("## Medição de 26/11/2026 (últimas 12 semanas)\n" + TAB, encoding="utf-8")
        versao, provas = relatorio_lido(self.base, "", self.arq, VOZ, JANELA, CHAVE)
        self.assertEqual(versao, esperado(m, JANELA, VOZ, CHAVE))
        self.assertIn("medicao_da_amostra", provas)

    def test_decisoes_hash_inclui_populacao(self):
        orig = "- Cartões nascidos no molde novo: 23\n- Janela: fecha com 10\n" + TAB
        m = SimpleNamespace(medir=lambda **kw: {}, relatorio=lambda r: orig)
        primeira = esperado(m, JANELA, DECISOES, CHAVE)
        self.arq.write_text("## Leitura de 26/11/2026 06:05\n" + orig.replace("23", "22"), encoding="utf-8")
        atual, _ = relatorio_lido(self.base, "", self.arq, DECISOES, JANELA, CHAVE)
        self.assertNotEqual(atual, primeira)

    def test_delta_com_itens_exige_task_vinculada(self):
        self.arq.write_text("# DELTA DA CASA PARA OS DERIVADOS — 26/11/2026 06:10\n"
                            "- **A portar:** 1 arquivo(s) · demais\n", encoding="utf-8")
        with patch("leitores_medicoes_locais.verificar_delta_tarefas", side_effect=[None, "a" * 64]):
            _, sem = relatorio_lido(self.base, "", self.arq, DERIVADOS, JANELA, CHAVE)
            _, com = relatorio_lido(self.base, "", self.arq, DERIVADOS, JANELA, CHAVE)
        self.assertEqual(set(sem), {"delta_por_versao"})
        self.assertEqual(set(com), {"delta_por_versao", "task_de_divergencia"})

    def test_cacadora_usa_ids_novos_da_fotografia(self):
        m = SimpleNamespace(CAB=re.compile(r"^(x)(y)([a-f0-9]+)$", re.M),
                            cacar=lambda dias: [dict(id="a", ts=JANELA.isoformat()),
                                                dict(id="b", ts=JANELA.isoformat())])
        with patch("leitores_medicoes_locais.historico", side_effect=["xya", '{"vistos":[]}']):
            novos = list(captadas(self.base, REV, "CAPTADAS.md", self.arq, "origem", JANELA, AGORA, CHAVE, m))
        self.assertEqual(len(novos), 1)
        self.assertNotEqual(novos[0]["id"], "b")

    def test_agenda_futura_nao_gera_obrigacao(self):
        caminho = f"40-operacao-rotinas/tarefas/fila/{AUTONOMIA.upper()}.md"
        card = f"---\nid: {AUTONOMIA.upper()}\nestado: pronta\nagendada_para: 2026-11-27T05:00\n---\n"
        with patch("leitores_medicoes_locais.validar_revisao"), patch(
                "leitores_medicoes_locais.git", side_effect=[(caminho + "\0").encode(), card.encode()]):
            self.assertFalse(fotografia_task(self.base, REV, AUTONOMIA, JANELA))


if __name__ == "__main__":
    unittest.main()
