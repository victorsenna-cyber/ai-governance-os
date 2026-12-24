"""Repescagem da rotina de entregas: rodada que nem começa, que morre no meio e que ainda está rodando."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import rodada_entregas as r


def h(texto):
    return datetime.fromisoformat(texto).replace(tzinfo=timezone.utc)


class Rodada(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)

    def registro(self, hora, fechada=True):
        arq = self.pasta / f"VARREDURA-{h(hora):%Y-%m-%d-%H%M}.md"
        arq.write_text("# VARREDURA\n" + (r.FECHO + "x\n" if fechada else ""), encoding="utf-8")
        return arq

    def estado(self, agora, publicou=None):
        return r.situacao(h(agora), self.pasta, lambda _: publicou and h(publicou))[0]

    def test_rodada_que_nem_comeca_e_refeita_na_repescagem(self):
        """O caso de 16/12: o limite de uso recusou a rodada no primeiro passo, sem deixar registro."""
        self.registro("2026-12-20T07:31")
        self.assertEqual(self.estado("2026-12-20T10:31"), "DEVIDA")     # a própria rodada das 07h30 BSB segue
        self.assertEqual(self.estado("2026-12-20T12:31"), "DEVIDA")     # não houve: a repescagem faz
        self.registro("2026-12-20T12:31")
        self.assertEqual(self.estado("2026-12-20T12:50"), "FEITA")
        self.assertEqual(self.estado("2026-12-20T16:31"), "DEVIDA")     # a das 13h30 BSB é outra rodada
        self.assertEqual(self.estado("2026-12-20T18:31"), "DEVIDA")

    def test_rodada_que_morre_no_meio_e_retomada_e_a_viva_nao(self):
        arq = self.registro("2026-12-20T10:31", fechada=False)
        self.assertEqual(self.estado("2026-12-20T12:31", "2026-12-20T10:50"), "RETOMAR")
        self.assertEqual(self.estado("2026-12-20T12:31"), "RETOMAR")
        self.assertEqual(self.estado("2026-12-20T12:31", "2026-12-20T12:10"), "EM CURSO")
        r.fechar(h("2026-12-20T12:55"), self.pasta)
        self.assertIn(r.FECHO, arq.read_text(encoding="utf-8"))
        self.assertEqual(self.estado("2026-12-20T12:56"), "FEITA")

    def test_fechar_cria_registro_e_nao_repete(self):
        for _ in range(2):
            arq = r.fechar(h("2026-12-20T16:40"), self.pasta)
        self.assertEqual(arq.read_text(encoding="utf-8").count(r.FECHO), 1)
        self.assertEqual(len(list(self.pasta.iterdir())), 1)

    def test_perdida_so_depois_da_repescagem(self):
        self.registro("2026-12-20T07:31")
        self.assertEqual(r.perdidas(h("2026-12-20T13:00"), self.pasta, timedelta(hours=6)), [])
        self.assertEqual(r.perdidas(h("2026-12-20T13:20"), self.pasta, timedelta(hours=6)), [h("2026-12-20T10:30")])
        self.registro("2026-12-20T16:31", fechada=False)                # morreu no meio não conta como feita
        self.assertEqual(r.perdidas(h("2026-12-20T19:20"), self.pasta, timedelta(hours=10)),
                         [h("2026-12-20T16:30"), h("2026-12-20T10:30")])
        self.registro("2026-12-20T18:31")                               # rodada posterior varre tudo e cobre as duas
        self.assertEqual(r.perdidas(h("2026-12-20T19:20"), self.pasta, timedelta(hours=10)), [])

    def test_o_dia_16_de_verdade(self):
        """Com os registros reais: em 16/12 só a primeira rodada existiu; em 17/12, as três."""
        reais = {f"{hora:%d %H%M}" for hora, _, _ in r.registros() if hora.year == 2026 and hora.month == 12 and hora.day in (16, 17)}
        self.assertIn("16 0731", reais)
        self.assertFalse({"16 1031", "16 1631"} & reais)
        self.assertLessEqual({"17 0731", "17 1031", "17 1631"}, reais)
        self.assertEqual(r.perdidas(h("2026-12-16T19:20"), desde=timedelta(hours=9)),
                         [])                                            # as de 17/12 já as cobriram
        for nome in ("2026-12-16-0731",):
            (self.pasta / f"VARREDURA-{nome}.md").write_text("# V\n", encoding="utf-8")
        self.assertEqual(r.perdidas(h("2026-12-16T19:20"), self.pasta, timedelta(hours=9)),
                         [h("2026-12-16T16:30"), h("2026-12-16T10:30")])


if __name__ == "__main__":
    unittest.main()
