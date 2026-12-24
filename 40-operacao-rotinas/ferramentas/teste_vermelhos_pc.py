"""Entrega e recorrência locais do brief diário e da segurança."""
import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import despachar as d
import verificar_rotina_local as v


class RotinasLocais(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.agora = dt.datetime(2026, 11, 26, 6, 15, tzinfo=v.BRT)

    def test_segurança_valida_data_brasilia_e_itens(self):
        caminho = self.pasta / "seguranca" / "SINAIS.json"
        caminho.parent.mkdir()
        for em, itens, esperado in (
            ("2026-11-26T02:59:59+00:00", [{"id": "sinal", "estado": "ok"}], "fora da data"),
            ("2026-11-26T09:00:00+00:00", [], "sem itens"),
            ("2026-11-26T09:00:00+00:00", [{"id": "sinal", "estado": "nao_conferido"}], ""),
            ("2026-11-26T10:00:00+00:00", [{"id": "sinal", "estado": "ok"}], "fora da data"),
        ):
            with self.subTest(em=em, itens=itens):
                caminho.write_text(json.dumps(dict(em=em, itens=itens)), encoding="utf-8")
                falha = v.conferir_seguranca(self.pasta, self.agora)
                if esperado:
                    self.assertIn(esperado, falha)
                else:
                    self.assertEqual(falha, "")

    def test_brief_requer_arquivo_do_dia_ordem_e_fecho(self):
        pasta = self.pasta / "rotinas"
        pasta.mkdir()
        secoes = [f"## {n}. {b}" for n, b in enumerate(v.BLOCOS, 1)]
        antigo = pasta / "BRIEF-2026-11-25.md"
        antigo.write_text("\n".join([*secoes, v.CALENDAR]), encoding="utf-8")
        with self.assertRaises(FileNotFoundError):
            v.conferir_brief(self.pasta, self.agora)
        caminho = pasta / "BRIEF-2026-11-26.md"
        caminho.write_text(antigo.read_text(encoding="utf-8"), encoding="utf-8")
        self.assertEqual(v.conferir_brief(self.pasta, self.agora), "")
        caminho.write_text("\n".join(secoes[::-1]), encoding="utf-8")
        self.assertIn("seis blocos", v.conferir_brief(self.pasta, self.agora))
        caminho.write_text("\n".join(secoes), encoding="utf-8")
        self.assertIn("Calendar", v.conferir_brief(self.pasta, self.agora))

    def test_cartoes_de_seguranca_e_brief_preservam_proxima_recorrencia(self):
        tar = self.pasta / "tarefas"
        pastas = {nome: str(tar / nome) for nome in d.PASTAS}
        for p in pastas.values():
            Path(p).mkdir(parents=True)
        with patch.multiple(d, PASTAS=pastas, agora=lambda: self.agora, cumpridas=lambda: {"T-2026-10-28-016"}):
            for id_, nivel in (("T-2026-11-16-038", "N0"), ("T-2026-10-27-002", "N3")):
                arq = Path(pastas["fila"]) / f"{id_}.md"
                arq.write_text(f"---\nid: {id_}\nnivel_minimo: {nivel}\nrecorrencia: diaria\n"
                               "estado: pronta\nverificacao: python3 verificar_rotina_local.py\n---\n"
                               "## Pronto quando\nProva local.\n", encoding="utf-8")
                t = d.Task(arq)
                self.assertTrue(t.pronto_quando)
                self.assertIn("verificar_rotina_local.py", t.get("verificacao"))
                self.assertEqual(t.get("nivel_minimo"), nivel)
                t.caminho = str(arq)
                t.set("agendada_para", self.agora.isoformat(timespec="minutes"))
                t.salvar()
                self.assertTrue(d.deve_recorrer(t, "falhou"))
                self.assertTrue(d.deve_recorrer(t, "revisao"))
                t.mover("revisao")
                d.recorrer(t)
                self.assertEqual(d.Task(arq).get("agendada_para"), "2026-11-27T05:00")
            self.assertFalse(d.deve_recorrer({}, "falhou"))
            self.assertFalse(d.deve_recorrer({}, "entregue"))


if __name__ == "__main__":
    unittest.main()
