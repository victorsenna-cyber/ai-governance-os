"""Contrato A. Somente entradas inventadas e executores locais trocados por funções falsas."""
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import checklist as m
FERRAMENTAS = m.PASTA.parent
so_clone = unittest.skipUnless((FERRAMENTAS / "despachar.py").is_file(), "integração exclusiva do clone")
import cruzado as c
import reparo
import vigia_computador as pc
from verificadores import rotinas_catalogo as catalogo, rotinas_vps as vps, rotinas_pc as tarefas

AGORA = datetime(2026, 12, 16, 10, 0, tzinfo=m.BRT)
TS = int(AGORA.timestamp())
TAREFA = [12345, TS-300, 0, TS+300, 300]
SINAL = dict(rodou_em=AGORA.isoformat(), enviado_em=AGORA.isoformat(), entregue_em=AGORA.isoformat())
TABELA = """## 2. Tabela
| id | a | b | c | d | e | Estado |
|---|---|---|---|---|---|---|
| motor | a | b | c | d | e | em código |
| um | a | b | c | d | e | no ar |
| dois | a | b | c | d | e | desenhado |
## 3. Outra coisa
| nada |
"""


class LoteA(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name)
        self.t = self.p / "tabela.md"
        self.t.write_text(TABELA, encoding="utf-8")

    def test_tabela_ativa_inativa_e_divergencias(self):
        fn = Mock(return_value=[])
        reg = m.selecionar(m.tabela(self.t), {"dois": fn, "tres": fn})
        itens, _ = m.verificar(AGORA.date(), None, reg)
        self.assertEqual({a["chave"] for a in itens}, {"um", "tres"})
        fn.assert_not_called()
        self.assertEqual(m.selecionar(m.tabela(self.t), {"um": fn, "dois": fn}), {"um": fn})

    def test_tabela_ilegivel_ou_ausente(self):
        canal = Mock(return_value=(201, {"id":"teste"}))
        for arquivo in (self.p / "ausente", self.t):
            self.t.write_text(TABELA.replace("no ar", "talvez"), encoding="utf-8")
            with patch.object(m, "TABELA", arquivo), patch.object(m, "procurar_recibo", return_value=None):
                self.assertEqual(m.rodada(AGORA, self.p, None, enviar=canal), 1)
                self.assertEqual(c.ler(self.p / "ultima.json")["erro"], "tabela_invalida")
        canal.assert_called_once()
        self.assertIn("A lista do checklist está com defeito", canal.call_args.args[0])

    def inventario(self, estado="active", segundos=30, codigo=0):
        hora = (datetime(2026, 12, 16, 13) - timedelta(seconds=segundos)).strftime("Wed %Y-%m-%d %H:%M:%S UTC")
        return {"checklist-teste.timer": dict(Id="checklist-teste.timer", ActiveState=estado,
                TimersMonotonic="{ OnUnitActiveSec=1min ; next_elapse=0 }"),
                "checklist-teste.service": dict(Id="checklist-teste.service", ExecMainExitTimestamp=hora,
                ExecMainStatus=str(codigo), Result="success" if not codigo else "exit-code")}

    def test_timers_repetidos_e_fuso(self):
        prop = vps.propriedades("Id=l4-vigia.timer\nTimersMonotonic={ OnUnitActiveUSec=5s ; next_elapse=tempo }\n"
                               "TimersMonotonic={ OnBootUSec=30s ; next_elapse=tempo }\n")
        self.assertEqual(vps.intervalo(prop["l4-vigia.timer"]), 5)
        prop = vps.propriedades("Id=teste.timer\nTimersCalendar={ OnCalendar=*-*-* 07..21:05,35:00 America/Sao_Paulo ; }\n"
                               "TimersCalendar={ OnCalendar=*-*-* *:05:00 ; }\n")
        with patch.object(vps, "comando",return_value="Next elapse: Wed 2026-12-16 10:05:00 UTC\n"
                          "Iteration #2: Wed 2026-12-16 10:35:00 UTC\n") as cmd:
            self.assertEqual(vps.intervalo(prop["teste.timer"]),1800)
            self.assertEqual(cmd.call_count,2)
            self.assertIn("America/Sao_Paulo", cmd.call_args_list[0].args[-1])

    def test_publicacoes_erro_sem_diario_e_tolerancia(self):
        inv = self.inventario(segundos=960)
        self.assertFalse(list(vps.inspecionar(inv, TS))[0][-1])
        inv = {n.replace("checklist-teste","publicacoes-casa"): p for n,p in self.inventario(codigo=1).items()}
        with patch.object(vps,"comando",return_value="-- No entries --"):
            saida = vps.conferir(inv,{},TS)
        self.assertEqual(saida[0]["nome"],"publicação dos painéis")
        self.assertIn("sem execução boa registrada",saida[0]["prova"])
        self.assertIn("sem execução boa registrada",m.mensagem(AGORA.date(),saida))

    def test_janela_futura_e_intervalo_ilegivel_unico(self):
        inv = self.inventario()
        inv["checklist-teste.service"]["ExecMainExitTimestamp"] = ""
        inv["checklist-teste.timer"]["NextElapseUSecRealtime"] = "Wed 2026-12-16 14:00:00 UTC"
        self.assertFalse(vps.conferir(inv, {}, TS))
        inv["checklist-teste.timer"]["TimersMonotonic"] = "OnBootUSec=5s"
        inv.update({n.replace("checklist-teste","teste"):p for n,p in inv.items()})
        self.assertEqual([a["chave"] for a in vps.conferir(inv,{},TS)],["intervalos"])

    def test_catalogo_baixa_posterior_e_sequencia_atual(self):
        linha={"horario":"*/5"}
        caixa="01:00 · FALTOU · x\n01:10 · FALTOU · x\n01:15 · FALTOU · x"
        self.assertIsNone(catalogo.sequencia("01:20 · ENTREGUE · ok", "3 FALTOU, 2 ENTREGUE",linha,caixa))
        self.assertIsNone(catalogo.sequencia("01:10 · FALTOU · x", "2 FALTOU, 1 ENTREGUE",linha,caixa,ate=65))
        seq=catalogo.sequencia("01:20 · EM JANELA · x", "3 FALTOU, 1 ENTREGUE, 1 EM JANELA",linha,caixa)
        self.assertEqual(seq,(70,75,"FALTOU",False))
        self.assertIsNone(catalogo.sequencia("01:25 · EM JANELA · x","3 FALTOU, 2 ENTREGUE, 1 EM JANELA",linha,caixa))

    def test_catalogo_antigo_nao_reabre_e_pc_sem_leitura(self):
        self.caixa("aberto")
        (self.p/"estado/PAINEL-2026-01-02.md").write_text("| ficticia | dono | 1 ENTREGUE | 06:00 · ENTREGUE · x |",
                                                        encoding="utf-8")
        self.assertFalse(catalogo.conferir(self.p,datetime(2026,1,2).date()))
        with patch.object(tarefas,"ARQUIVO",self.p/"ausente"):
            self.assertEqual([a["chave"] for a in tarefas.verificar(None,None)],["primeira"])

    def test_vps_viva(self):
        self.assertFalse(list(vps.inspecionar(self.inventario(), TS))[0][-1])
        with patch.object(vps, "comando", return_value="Next elapse: Wed 2026-12-16 11:00:00 UTC\n"
                         "Iteration #2: Wed 2026-12-16 11:05:00 UTC"):
            self.assertEqual(vps.intervalo({"TimersCalendar":"{ OnCalendar=*:0/5 ; next_elapse=0 }"}), 300)

    def test_vps_parada_atrasada_falha_excecao(self):
        with patch.object(vps, "comando", return_value=""):
            for inv in (self.inventario("inactive"), self.inventario(segundos=961), self.inventario(codigo=1)):
                self.assertTrue(list(vps.inspecionar(inv, TS))[0][-1])
        inv = self.inventario(codigo=1)
        inv = {n.replace("checklist-teste","vigia-entregas"): p for n, p in inv.items()}
        self.assertFalse(list(vps.inspecionar(inv, TS))[0][-1])

    def test_espera_oneshot_e_le_falha_final(self):
        (self.p/"prova.service").touch()
        inicio = "Id=prova.service\nType=oneshot\nActiveState=activating\nResult=success"
        fim = "Id=prova.service\nType=oneshot\nActiveState=failed\nResult=exit-code"
        dormir = Mock()
        with patch.object(vps, "comando", side_effect=[inicio, fim]):
            inv = vps.inventario(self.p, dormir=dormir)
        dormir.assert_called_once_with(5)
        self.assertEqual(inv["prova.service"]["Result"], "exit-code")

    def test_75_so_acende_por_idade_da_ultima_boa(self):
        with patch.object(vps, "ultimo_sucesso", side_effect=[TS-900, TS-961]):
            self.assertFalse(vps.conferir(self.inventario(codigo=75), {}, TS))
            self.assertTrue(vps.conferir(self.inventario(codigo=75), {}, TS))

    def test_vps_ilegivel(self):
        with patch.object(vps, "comando", side_effect=OSError):
            self.assertTrue(vps.verificar(None, None))

    def test_reparo_lista_fechada_e_unico(self):
        arquivo = self.p / "pedido"
        executar = Mock()
        for nome in ("comercial-nao-para", "vigia-entregas.service", "../arquivo", "checklist-diario"):
            m.gravar(arquivo, dict(dia="hoje", unidades=["l4-sinal", nome]))
            with self.assertRaises(ValueError):
                reparo.solicitar(arquivo, self.p, "hoje", executar)
        executar.assert_not_called()
        m.gravar(arquivo, dict(dia="hoje", unidades=["l4-sinal", "l4-sinal"]))
        for _ in range(2):
            reparo.solicitar(arquivo, self.p, "hoje", executar)
            reparo.retomar(self.p, 1000000, executar)
        self.assertEqual([chamada.args[0][-1] for chamada in executar.call_args_list],
                         ["l4-sinal.timer", "l4-sinal.service", "checklist-diario.timer", "checklist-diario.service"])
        executar.reset_mock()
        reparo.retomar(self.p, 1000000 + 1499, executar)
        executar.assert_not_called()
        reparo.retomar(self.p, 1000000 + 1500, executar)   # segunda queda no mesmo dia também religa
        self.assertEqual(executar.call_count, 2)

    def caixa(self, situacao):
        (self.p / "estado").mkdir()
        pasta = self.p / "caixas" / "ficticio"
        pasta.mkdir(parents=True)
        banco = sqlite3.connect(self.p / "estado/vigia.sqlite3")
        with banco:
            banco.execute("CREATE TABLE incidentes(rotina TEXT,dia TEXT,inicio TEXT)")
            banco.execute("INSERT INTO incidentes VALUES('ficticia','2026-01-01','hora')")
        banco.close()
        (pasta / "2026-01-01--ficticia.md").write_text("Situação: " + situacao + "\n06:00 · FALTOU · simulação", encoding="utf-8")
        (self.p / "estado/PAINEL-2026-01-01.md").write_text("| ficticia | dono | 1 FALTOU | 06:00 · FALTOU · ensaio |", encoding="utf-8")

    def test_catalogo_vivo(self):
        self.caixa("regularizado")
        self.assertFalse(catalogo.conferir(self.p, datetime(2026,1,1).date()))

    def test_catalogo_parado_sem_limite(self):
        self.caixa("aberto")
        for _ in range(2):
            self.assertEqual(catalogo.conferir(self.p, datetime(2026,1,1).date())[0]["chave"], "ficticia")

    def test_catalogo_ilegivel(self):
        with patch.object(catalogo, "BASE", self.p):
            self.assertTrue(catalogo.verificar(None, None))

    def test_pc_vivo(self):
        m.gravar(self.t, dict(em=TS, tarefas=[TAREFA]))
        self.assertFalse(tarefas.conferir(self.t, AGORA))

    def test_pc_parado(self):
        for idade, resultado, atraso in [(10801, 0, 0), (86401, 0, 0), (0, 1, 0), (0, 0, 900)]:
            m.gravar(self.t, dict(em=TS-idade, tarefas=[[1, TS-atraso, resultado, TS+30, 300]]))
            self.assertTrue(tarefas.conferir(self.t, AGORA))

    def test_pc_ilegivel(self):
        with patch.object(tarefas, "ARQUIVO", self.t):
            self.assertTrue(tarefas.verificar(None, None))

    @so_clone
    def test_controle_fechado(self):
        sys.path.insert(0, str(FERRAMENTAS / "vigia-rotinas"))
        from transportar_observacao_pc import encaminhar_checklist
        for pedido in ({"checklist":1, "texto":"abc"}, {"checklist":2, "unidade":"abc"},
                       {"checklist":3, "caminho":"abc"}, {"checklist":True}, {"checklist":4},
                       {"checklist":1, "tarefas":[["texto",1,2,3,4]]}):
            with self.assertRaises(ValueError):
                c.atender(json.dumps(pedido).encode(), AGORA, self.p)
            with self.assertRaises(ValueError):
                encaminhar_checklist(json.dumps(pedido).encode())

    def test_janela_uma_tentativa_repeticao_e_retorno(self):
        enviar = Mock(return_value=True)
        estado = {}
        for minutos in (0, 5, 179, 180, 185, 190):
            agora = AGORA + timedelta(minutes=minutos)
            if minutos >= 185:
                m.gravar(self.p / "ultima.json", dict(SINAL, rodou_em=agora.isoformat()))
            def trocar(doc):
                return c.atender(json.dumps(doc).encode(), agora, self.p, enviar)
            pc.passo(agora, estado, trocar, lambda:[TAREFA], self.fail)
        self.assertTrue((self.p / "retomar.json").exists())
        self.assertEqual(enviar.call_count, 3)
        self.assertIn("voltou", enviar.call_args.args[0])
        self.assertFalse(estado["aberto"])

    def test_queda_que_dura_pede_religamento_a_cada_leitura_sem_nova_mensagem(self):
        enviar = Mock(return_value=True)
        pedido = self.p / "retomar.json"
        c.atender(b'{"checklist":1}', AGORA, self.p, enviar)
        self.assertFalse(pedido.exists())
        c.atender(b'{"checklist":2}', AGORA, self.p, enviar)
        pedido.unlink()
        c.atender(b'{"checklist":1}', AGORA + timedelta(minutes=5), self.p, enviar)
        self.assertTrue(pedido.exists())
        enviar.assert_called_once()

    @so_clone
    def test_arquivo_canonico_da_casa_e_valido(self):
        estados = m.tabela(m.TABELA)   # em 16/12 um estado inventado no .md derrubou a passada
        self.assertFalse(getattr(estados, "invalida", False))

    def test_tres_quedas_fallback_e_retorno(self):
        estado, avisos = {}, []
        def trocar(doc):
            raise OSError
        for n in range(4):
            pc.passo(AGORA + timedelta(minutes=5*n), estado, trocar, lambda:[TAREFA], avisos.append)
            self.assertEqual(len(avisos), int(n >= 2))
        pc.passo(AGORA, estado, lambda p: [TS,TS,TS,0] if p["checklist"] == 1 else False,
                 lambda:[TAREFA], avisos.append)
        self.assertEqual(len(avisos), 2)

    def test_sem_recibo_e_mensageiro_fora(self):
        self.assertFalse(c.motivo([TS,TS,0,0], AGORA.replace(hour=7, minute=20)))
        self.assertFalse(c.motivo([TS-3600,TS,TS,0], AGORA))
        self.assertTrue(c.motivo([TS-3601,TS,TS,0], AGORA))
        avisos = []
        pc.passo(AGORA, {}, lambda p: [TS,TS,0,0] if p["checklist"] == 1 else False,
                 lambda:[TAREFA], avisos.append)
        self.assertIn("recibo", avisos[0])

    def test_tabela_quebrada_nao_cala_conta_fatal(self):
        from teste_checklist import arquivo, conta
        entrada = self.p / "inventado.json"
        arquivo(entrada, [conta(vence="2026-12-16", prazo_fatal="2026-12-17")])
        canal = Mock(return_value=(201, {"id":"teste"}))
        self.t.write_text("# quebrada", encoding="utf-8")
        with patch.object(m, "TABELA", self.t):
            self.assertEqual(m.rodada(AGORA, self.p, entrada, enviar=canal), 1)
        texto = canal.call_args.args[0]
        self.assertIn("Com prazo fatal", texto)
        self.assertIn("A lista do checklist está com defeito", texto)
        self.assertEqual(c.ler(self.p / "ultima.json")["erro"], "tabela_invalida")

    def test_ultima_boa_linha_isolada_e_reparo_em_toda_passada(self):
        primeiro = Mock(return_value=[dict(chave="teste", texto="não concluiu", bloco="casa", ordem=1,
                                        reparo="vigia-entregas")])
        segundo = Mock(return_value=[])
        canal = Mock(return_value=(201, {"id":"teste"}))
        tabela = TABELA.replace("| um |", "| rotinas-vps |")
        self.t.write_text(tabela, encoding="utf-8")
        with patch.object(m, "TABELA", self.t), patch.object(m, "procurar_recibo", return_value=None), \
             patch.object(m, "descobrir", return_value={"rotinas-vps":primeiro,"dois":segundo}):
            self.assertEqual(m.rodada(AGORA, self.p, None, enviar=canal), 0)
            self.t.write_text(tabela.replace("no ar", "???").replace("desenhado","no ar"), encoding="utf-8")
            (self.p / "reparo.json").unlink()
            self.assertEqual(m.rodada(AGORA+timedelta(minutes=30), self.p, None, enviar=canal), 1)
            self.assertTrue((self.p / "reparo.json").exists())
            self.assertEqual(segundo.call_count,1)
            self.t.unlink()
            self.assertEqual(m.rodada(AGORA+timedelta(hours=1), self.p, None, enviar=canal), 1)
            self.assertEqual(segundo.call_count,1)
            self.assertEqual(primeiro.call_count,3)
            canal.assert_called_once()
        item = c.ler(self.p / "achados.json")["rotinas-vps:teste"]
        self.assertEqual(item["tentativas"],3)
        self.assertNotIn("não concluiu", (self.p/"ultima.json").read_text())

    def test_uma_linha_cinco_nomes_e_contagem(self):
        itens = [dict(nome=f"Conferência {i}", desde="2026-12-13", bloco="casa", chave=str(i),
                      ordem=1, texto="falhou") for i in range(7)]
        texto = m.mensagem(AGORA.date(), itens)
        self.assertIn("nada depende", texto)
        self.assertEqual(texto.count("Parado na casa"),1)
        self.assertEqual(texto.count("há 3 dias"),5)
        self.assertIn("e mais 2.",texto)

    @so_clone
    def test_dois_ciclos_trava_cartao_unico_e_resolucao(self):
        import acompanhamento as historico
        sys.path.insert(0, str(FERRAMENTAS))
        import despachar
        pastas = {k:str(self.p / k) for k in despachar.PASTAS}
        for pasta in pastas.values():
            Path(pasta).mkdir()
        reserva = Mock(return_value="T-2026-12-16-510")
        def abrir(itens):
            historico.abrir_cartoes(itens, despachar, reserva)
        falha = dict(nome="Publicar painéis", origem="rotinas-vps", chave="teste",
                     texto="Faltou publicar.", prova="recibo ausente", bloco="casa")
        with patch.object(despachar, "PASTAS", pastas):
            for i in range(4):
                historico.acompanhar([falha], self.p, AGORA+timedelta(minutes=i*30), m.gravar,
                                     Mock(side_effect=PermissionError) if i==1 else abrir)
                self.assertEqual(reserva.call_count, int(i>=2))
            historico.acompanhar([], self.p, AGORA+timedelta(hours=2), m.gravar, abrir)
        conteudo = next((self.p/"fila").glob("*.md")).read_text(encoding="utf-8")
        self.assertIn("orcamento: isento", conteudo)
        self.assertIn("recibo ausente", conteudo)
        self.assertTrue(c.ler(self.p/"achados.json")["rotinas-vps:teste"]["resolvido_em"])

    def test_desligada_com_e_sem_decisao(self):
        inv = self.inventario("inactive")
        self.assertFalse(list(vps.inspecionar(inv, TS, {"checklist-teste"})))
        for excluida in ("manual-vigia-coleta","manual-painel-rebuild","manual-v2-puxar","openwa-rodada"):
            desligada={k.replace("checklist-teste",excluida):v for k,v in inv.items()}
            self.assertFalse(list(vps.inspecionar(desligada, TS)))
        self.assertTrue(list(vps.inspecionar(inv, TS))[0][-1])

    @so_clone
    def test_l4_sinal_vivo_parado_ilegivel(self):
        sys.path.insert(0, str(FERRAMENTAS.parent / "infra/sinal-de-vida"))
        import vigia_l4
        m.gravar(self.t, SINAL)
        self.assertFalse(vigia_l4.conferir_checklist(TS, self.t))
        self.assertTrue(vigia_l4.conferir_checklist(TS+3601, self.t))
        m.gravar(self.t, dict(SINAL, entregue_em=None))
        self.assertTrue(vigia_l4.conferir_checklist(TS, self.t))
        self.t.write_text("{", encoding="utf-8")
        self.assertTrue(vigia_l4.conferir_checklist(TS, self.t))

    @so_clone
    def test_sem_mensagem_mantem_painel(self):
        sys.path.insert(0, str(FERRAMENTAS / "vigia-rotinas"))
        import avisar
        with patch.object(avisar, "publicar_painel", return_value=[]) as painel, \
             patch.object(avisar, "enviar_pelo_mensageiro") as canal, \
             patch.object(sys,"argv",["avisar","--saida",str(self.p),"--alertas",str(self.p),"--sem-mensagem"]):
            self.assertEqual(avisar.main(), 0)
        painel.assert_called_once()
        canal.assert_not_called()


if __name__ == "__main__":
    unittest.main()
