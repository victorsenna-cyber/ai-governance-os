"""Recorrências do despachante. Todos os arquivos e resultados são fictícios."""
from contextlib import ExitStack
from datetime import datetime, timedelta
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import despachar as d


class Recorrencia(unittest.TestCase):
    def setUp(self):
        self.pilha = ExitStack()
        self.addCleanup(self.pilha.close)
        self.raiz = Path(self.pilha.enter_context(TemporaryDirectory()))
        self.pastas = {nome: self.raiz/nome for nome in d.PASTAS}
        for pasta in self.pastas.values():
            pasta.mkdir()
        self.agora = datetime(2026,12,16,10,tzinfo=d.TZ)
        self.worker = Mock(return_value=(False,"falha fictícia às 08:10",{}))
        self.pilha.enter_context(patch.dict(os.environ,{}))
        self.pilha.enter_context(patch.multiple(d, PASTAS=self.pastas, TAR=str(self.raiz), agora=lambda:self.agora,
            maquina=lambda:"teste", marcar_vigia=Mock(return_value=None), registrar_gasto=Mock(),
            gasto_semana=Mock(return_value=0), gasto_hoje=Mock(return_value=0), worker_n0=self.worker,
            worker_claude=self.worker, orcamento=lambda:dict(teto_semanal_tokens=100000,agendado=1,rodadas_por_dia=10)))
        self.nome = "T-2026-12-16-001.md"

    def criar(self, pasta="fila", rec="diaria", estado="pronta", nivel="N0", corpo=None, extra=""):
        if corpo is None:
            corpo = "## Pedido\nExemplo\n\n## Pronto quando\nProva gravada.\n"
        arq = self.pastas[pasta]/self.nome
        arq.write_text(f"---\nid: {arq.stem}\ntitulo: Teste\nestado: {estado}\nnivel_minimo: {nivel}\n"
                       f"recorrencia: {rec}\n{extra}---\n{corpo}",encoding="utf-8",newline="")
        return d.Task(arq)

    def rodar(self,*args):
        with patch.object(sys,"argv",["despachar","--sem-sync",*args]):
            self.assertEqual(d.main(),0)

    def test_falhas_agrupadas_mantem_uma_janela_e_sucesso_zera(self):
        self.criar()
        for i in range(1,5):
            self.worker.return_value=(False,f"falha fictícia às 08:{i:02d}",{})
            self.rodar()
            viva,=d.tasks_em("fila")
            historico,=d.tasks_em("falhou")
            self.assertEqual(viva.get("estado"),"pronta")
            self.assertEqual(historico.get("estado"),"falhou")
            self.assertEqual(viva.get("falhas_iguais"),str(i))
            self.assertEqual(historico.get("falhas_iguais"),str(i))
            self.assertEqual(viva.get("agendada_para"),(self.agora+timedelta(days=1)).strftime("%Y-%m-%dT05:00"))
            self.assertNotIn("FALHOU",viva.texto)
            if i>=3:
                self.assertIn(f"{i} falhas iguais agrupadas",historico.texto)
            self.rodar()
            self.assertEqual(self.worker.call_count,i)
            self.agora+=timedelta(days=1)
        self.worker.return_value=(False,"outra saída",{})
        self.rodar()
        self.assertEqual(d.tasks_em("fila")[0].get("falhas_iguais"),"1")
        self.agora+=timedelta(days=1)
        self.worker.return_value=(True,"feito",{})
        self.rodar()
        self.assertEqual(d.tasks_em("fila")[0].get("falhas_iguais"),"0")

    def test_revisao_sem_flag_e_repeticao_idempotente(self):
        self.criar(nivel="N3",rec="semanal")
        self.worker.return_value=(True,"fim",{})
        self.rodar()
        prova,=d.tasks_em("revisao")
        self.assertTrue(d.deve_recorrer(prova,"revisao"))
        self.assertFalse(d.recorrer(prova))
        viva,=d.tasks_em("fila")
        self.assertEqual(viva.get("agendada_para"),"2026-12-23T05:00")
        self.assertFalse(d.tasks_em("executando"))

    def test_cancelada_desligada_e_outra_execucao_nao_duplicam(self):
        for rec,estado in (("diaria","cancelada"),("","falhou"),("desligada","falhou")):
            t=self.criar("falhou",rec,estado)
            self.assertFalse(d.deve_recorrer(t,"falhou"))
            self.assertFalse(d.recorrer(t))
        self.criar("executando",estado="executando")
        self.assertFalse(d.recorrer(self.criar("revisao",estado="em_revisao")))
        self.assertFalse(d.tasks_em("fila"))

    def test_pronto_quando_ausente_dry_run_filtro_e_destino_unico(self):
        self.criar(corpo="## Pedido\nA fazer\n## Pronto quando\n<!-- preencher -->\n")
        self.rodar("--dry-run")
        self.rodar("--task","T-2026-12-16-002")
        self.rodar("--so","N3")
        self.assertFalse(d.tasks_em("decisao"))
        self.rodar()
        self.rodar()
        self.worker.assert_not_called()
        self.assertFalse(d.tasks_em("fila"))
        falta,=d.tasks_em("revisao")   # 16/12: sem item da lista fechada é trabalho da casa
        self.assertEqual(falta.get("estado"),"em_revisao")
        self.assertEqual(falta.texto.count("Sem 'Pronto quando'"),1)

    def test_planejada_sem_criterio_espera_na_fila(self):
        self.criar(estado="planejada",corpo="## Pedido\nA fazer\n## Pronto quando\n<!-- preencher -->\n")
        self.rodar()
        self.assertFalse(d.tasks_em("decisao"))
        viva,=d.tasks_em("fila")
        self.assertEqual(viva.get("estado"),"planejada")

    def test_log_citado_nao_corta_pedido_ou_criterio(self):
        corpo=("## Pedido\r\nEscreva em ## Log e preserve o texto.\r\n> ## Log\r\n"
               "~~~md\r\n## Log\r\n~~~\r\n## Logística\r\nTexto.\r\n"
               "## Pronto quando\r\nProva gravada.\r\n")
        self.criar(corpo=corpo,rec="horaria",extra="recorrer_em_falha: false\n")
        self.rodar()
        t,=d.tasks_em("fila")
        self.assertEqual(t.pronto_quando,"Prova gravada.")
        self.assertIn(corpo,t.texto)
        self.assertTrue(t.texto.endswith("## Log"+t.nl))
        self.assertNotIn("falha fictícia",t.texto)
        self.assertEqual(t.get("agendada_para"),"2026-12-16T11:00")

    def test_agendamento_no_cabecalho_nao_substitui_exemplo_no_corpo(self):
        t=self.criar("falhou",estado="falhou",corpo="## Pedido\nagendada_para: exemplo\n## Log\n- anterior\n")
        d.escrever(t.caminho,t.texto.replace("\n","\r\n"))
        self.assertTrue(d.recorrer(d.Task(t.caminho)))
        nova,=d.tasks_em("fila")
        self.assertEqual(nova.get("agendada_para"),"2026-12-17T05:00")
        self.assertIn("agendada_para: exemplo\r\n",nova.corpo)
        self.assertNotIn("anterior",nova.corpo)


if __name__=="__main__":
    unittest.main()
