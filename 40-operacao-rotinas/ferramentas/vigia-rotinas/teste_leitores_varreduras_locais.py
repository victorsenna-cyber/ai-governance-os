from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from leitores_medicoes_locais import modulo
from leitores_varreduras_locais import RADAR, alvo_legenda, ler_janela, obter_fila, provas_radar, varredura

JANELA = datetime(2026, 11, 26, 9, tzinfo=timezone.utc)
AGORA = JANELA + timedelta(minutes=1)
CHAVE = b"r" * 32
VID = "a" * 11


class Varreduras(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.canais = [dict(handle="@canal", lidos=1, itens=[dict(id=VID, outlier=True, multiplo=7)])]

    def gravar(self, rel, txt):
        p = self.repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(txt, encoding="utf-8")
        os.utime(p, (AGORA.timestamp(), AGORA.timestamp()))

    def test_radar_so_le_a_watchlist_quando_o_card_vence_na_janela(self):
        nome = f"40-operacao-rotinas/tarefas/fila/{RADAR.upper()}.md"
        inicio = JANELA - timedelta(days=1)
        cenarios = (
            ("2026-11-20", "", False),
            ("2026-11-26", "", True),
            ("2026-11-20", "2026-11-25T05:00", False),
            ("2026-11-20", "2026-11-26T05:00", True),
            ("2026-11-20", "2026-11-27T05:00", False),
        )
        for criada, agendada, devido in cenarios:
            texto = (f"---\nid: {RADAR.upper()}\ncriada: {criada}\nrecorrencia: semanal\n"
                     f"estado: pronta\nagendada_para: {agendada}\n---\n")
            for lado in ("origem", "destino"):
                with self.subTest(lado=lado, criada=criada, agendada=agendada), patch(
                        "leitores_medicoes_locais.validar_revisao"), patch(
                        "leitores_medicoes_locais.git", side_effect=[(nome + "\0").encode(), texto.encode()]), patch(
                        "leitores_varreduras_locais.chave_local", return_value=CHAVE) as chave, patch(
                        "leitores_varreduras_locais.radar", return_value=[{}]) as radar:
                    resultado = list(ler_janela(self.repo, "a" * 40, RADAR, lado, inicio, JANELA, AGORA))
                    self.assertEqual(resultado, [{}] if devido else [])
                    self.assertEqual(radar.call_count, int(devido))
                    self.assertEqual(chave.call_count, int(devido))

    def test_radar_exige_legenda_quando_devida(self):
        esperado = list(provas_radar(self.repo, self.canais, set(), {}, "origem", JANELA, AGORA, CHAVE))
        destino = list(provas_radar(self.repo, self.canais, set(), {}, "destino", JANELA, AGORA, CHAVE))
        self.assertEqual(len(esperado), 2)
        self.assertNotIn("legenda_se_devida", destino[-1]["provas"])
        self.gravar(alvo_legenda("canal", VID), f"# canal · {VID} · prova\n\nlegenda sintética")
        destino = list(provas_radar(self.repo, self.canais, set(), {}, "destino", JANELA, AGORA, CHAVE))
        self.assertIn("legenda_se_devida", destino[-1]["provas"])
        self.assertEqual(destino[-1]["versao"], esperado[-1]["versao"])
        self.assertEqual(obter_fila(self.canais, set(), {VID: ["um", "dois"]}), set())

    def test_canal_com_erro_nao_produz_vazio_valido(self):
        self.canais[0]["erro"] = "502"
        with self.assertRaisesRegex(ValueError, "cobertura"):
            obter_fila(self.canais, set(), {})

    def test_varredura_usa_prova_por_destino_e_versao(self):
        row = {"id": "a" * 64, "versao": "b" * 64}
        with patch("leitores_varreduras_locais.modulo"), patch("leitores_varreduras_locais.inventario_publico",
                                                                  return_value=[row]):
            esperado, = varredura(self.repo, "origem", JANELA, AGORA)
        p = "40-operacao-rotinas/tarefas/log/VARREDURA-PUBLICO.md"
        self.gravar(p, "Nada achado.\n")
        with self.assertRaisesRegex(ValueError, "sem versão"):
            list(varredura(self.repo, "destino", JANELA, AGORA))
        self.gravar(p, "Nada achado.\n<!-- VIGIA-PUBLICO " + json.dumps([row]) + " -->\n")
        atual, = varredura(self.repo, "destino", JANELA, AGORA)
        self.assertEqual(esperado["versao"], atual["versao"])

    def test_produtor_e_inventario_canonicalizam_as_mesmas_refs(self):
        m = modulo(Path(__file__).resolve().parents[3], "varrer-publico")
        ref = "f" * 40
        remoto = f"{ref}\trefs/heads/main\n".encode()
        copia = f"{ref} refs/heads/main\n".encode()
        self.assertEqual(m.versao_refs(remoto), m.versao_refs(copia))
        self.assertIsNone(m.versao_refs(b"incompleto"))


if __name__ == "__main__":
    unittest.main()
