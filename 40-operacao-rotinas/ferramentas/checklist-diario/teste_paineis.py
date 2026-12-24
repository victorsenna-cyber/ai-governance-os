"""Recibos do publicador da casa: agenda em "sem_mudanca" e motivo do erro na prova (T-2026-12-16-529)."""
from datetime import datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from verificadores import _fontes as f, paineis

T = datetime(2026,12,16,20,5,tzinfo=f.BRT)
VELHO = T-timedelta(days=2)


class Paineis(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.raiz = Path(d.name)
        for alvo in (patch.object(paineis,"RECIBOS",self.raiz), patch.object(f,"agora",lambda:T)):
            alvo.start()
            self.addCleanup(alvo.stop)
        for n in paineis.PAINEIS:
            self.escrever(n,estado="ok",em=T.isoformat(),ultimo_sucesso=dict(em=T.isoformat()))

    def escrever(self,n,**doc):
        (self.raiz/(n+".json")).write_text(json.dumps(dict(rotina=n,**doc)),encoding="utf-8")

    def achados(self):
        return paineis.verificar(T.date(),None)

    def test_agenda_sem_mudanca_recente_e_rotina_viva(self):
        self.escrever("agenda-pdfs",estado="sem_mudanca",em=T.isoformat(),ultimo_sucesso=dict(em=VELHO.isoformat()))
        self.assertEqual(self.achados(),[])

    def test_sem_mudanca_velha_cobra(self):
        self.escrever("agenda-pdfs",estado="sem_mudanca",em=VELHO.isoformat(),ultimo_sucesso=dict(em=VELHO.isoformat()))
        self.assertIn("Sem sucesso: agenda-pdfs.",self.achados()[0]["prova"])

    def test_sem_mudanca_sem_sucesso_algum_cobra(self):
        self.escrever("agenda-pdfs",estado="sem_mudanca",em=T.isoformat(),ultimo_sucesso=None)
        self.assertIn("Sem sucesso: agenda-pdfs.",self.achados()[0]["prova"])

    def test_erro_leva_o_motivo_a_prova(self):
        for n in ("projetos-painel","financas-painel"):
            self.escrever(n,estado="erro",em=T.isoformat(),motivo="credencial_do_publicador_ausente",ultimo_sucesso=None)
        self.assertIn("Sem sucesso: projetos-painel (credencial_do_publicador_ausente), "
                      "financas-painel (credencial_do_publicador_ausente). Sem leitura: nenhum.",self.achados()[0]["prova"])

    def test_campanha_desligada_nao_cobra(self):
        self.escrever("disparo-campanha",estado="desligado_por_decisao",em=T.isoformat(),ultimo_sucesso=None)
        self.assertEqual(self.achados(),[])


if __name__ == "__main__":
    unittest.main()
