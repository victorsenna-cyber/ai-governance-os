"""Replay de dois turnos da ponte: grupo com citação e privada depois de áudio. Os gatilhos são fixos."""
import json
from datetime import datetime
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import unittest
from unittest.mock import Mock, patch

import teste_044d_procedencia as fixture
from teste_044_escuta_total import AMIGA, COMANDANTE, PONTE, T, gravar, msg
import atendente
import ponte
import retencao


class PonteSempre(unittest.TestCase):
    setUp = fixture.Procedencia044d.setUp
    evento = fixture.Procedencia044d.evento
    novo_app = fixture.Procedencia044d.novo_app
    transporte = fixture.Procedencia044d.transporte

    def preparar(self, grupo=False):
        jid = PONTE if grupo else AMIGA
        instancia = self.app.INST if grupo else self.app.INST_LEITURA
        self.instante = int(datetime(2026, 11, 25 if grupo else 27, 23 if grupo else 14,
                                    24 if grupo else 6, tzinfo=self.app.BRT).timestamp())
        self.hora = self.instante + 230
        perfil = dict(jid=jid, perfil="ponte", ligado=True)
        if not grupo:
            perfil["cliente"] = "Fulana"
        gravar(self.cfg, {"ativo":True, "conversas":[perfil]})
        if grupo:
            anterior = msg(jid, "citada", "O que quer dizer com isso?", quando=self.instante-(5*60+25)*60)
            anterior["key"]["participant"] = COMANDANTE
            self.evento(instancia, "messages.upsert", anterior)
            gat = msg(jid, "chamado", "o que você acha desse assunto? Dessa mensagem em diante", quando=self.instante)
            gat["key"]["participant"] = COMANDANTE
            gat["contextInfo"] = {"stanzaId":"citada", "participant":COMANDANTE, "mentionedJid":["marca@lid"]}
        else:
            audio = msg(jid, "audio", quando=self.instante-80)
            audio["message"] = {"audioMessage":{"ptt":True}}
            # Captura sem acesso à mídia ou transcrição.
            self.app.entrada_044.registrar(self.app._APP, audio, "pessoal", "messages.upsert", jid)
            gat = msg(jid, "chamado", "Oii", quando=self.instante)
        self.evento(instancia, "messages.upsert", gat)
        entrada = dict(id="chamado")
        if grupo:
            entrada["participante"] = COMANDANTE
        self.pedido = dict(para=jid, tipo="ponte", referencia="chamado", instancia=instancia, entrada=entrada)
        return dict(perfil, _instancia_fio=instancia, _ctx_retencao={"passo":"escuta", "textos_pessoa":["Oii"]})

    def rodar(self, perfil, texto, modelo, *, redatora=None):
        def http(env, metodo, caminho, corpo, **kw):
            self.assertEqual((caminho, corpo["instancia"]), ("/fila/diretriz", self.pedido["instancia"]))
            return 201, self.app.fila_diretriz(corpo)
        gat = {"id":"chamado", "ts":self.instante, **self.pedido["entrada"]}
        rascunho = dict(mensagem=texto, responder=True, autoria="modelo", crise=False)
        with (patch.object(atendente, "mensageiro", side_effect=http),
              patch.object(self.rel, "_modelo", side_effect=modelo),
              patch.object(ponte, "decidir", side_effect=redatora or AssertionError("regerou texto com corte inequívoco"))):
            return ponte._enfileirar_turno(atendente, {}, {}, perfil, [], [gat], {}, gat, rascunho)

    def entregue(self, item, esperado):
        self.assertIsNotNone(item, self.log)
        self.assertEqual((item["estado"], item["texto"]), ("aprovado", esperado))
        self.rel.conferir(self.app._APP, item)
        self.app.despachar_item(item)
        final = self.app.fila_ler(item["id"])
        self.assertEqual(final["estado"], "enviado", final)
        self.assertTrue(final["resposta_id"])
        self.assertEqual(self.postagens[-1][1]["quoted"]["key"]["id"], "chamado")
        self.assertEqual(self.app.ordens_listar(), [])

    def test_privada_oii_depois_de_audio_trato_configurado(self):
        perfil = self.preparar()
        texto = "Oii, Fulana! Como você está?"
        def modelo(a, chave, dados, sistema):
            self.assertEqual(dados["unidades"], ["Oii, Fulana!"])
            self.assertEqual(dados["fontes"]["identidade-ponte"]["texto"], "Fulana")
            return dict(aderente=True, unidades=[dict(neutra=False, afirmacoes=[
                dict(afirmacao="nome do vocativo", fonte="identidade-ponte", citacao="Fulana")])])
        _, item, falha = self.rodar(perfil, texto, modelo)
        self.assertIsNone(falha)
        self.entregue(item, texto)
        self.assertEqual(self.postagens[0][0], "pessoal")
        fontes = item["prova_044c"]["dados"]["vinculados"]
        self.assertEqual([f["fonte"] for f in fontes[0]["fontes"]], ["identidade-ponte"])
        self.assertEqual(fontes[1]["fontes"], [])

    def test_parecer_real_marca_o_vocativo_como_neutro(self):
        # O parecer pode devolver o vocativo como unidade neutra, sem citação; o trato configurado
        # do perfil cobre o nome mesmo assim
        perfil = self.preparar()
        texto = "Oii, Fulana! Como você está?"
        def modelo(a, chave, dados, sistema):
            return dict(aderente=True, unidades=[dict(neutra=True, afirmacoes=[])])
        _, item, falha = self.rodar(perfil, texto, modelo)
        self.assertIsNone(falha)
        self.entregue(item, texto)

    def test_grupo_corta_unidade_do_meio_e_cita_chamado(self):
        perfil = self.preparar(grupo=True)
        fato = "Você perguntou o que isso quer dizer."
        extra = "Todo mundo decidiu mudar ontem."
        leitura = "Pelo Curso, cabe olhar a pergunta de outro jeito."
        texto = fato + " " + extra + "\n\n" + leitura
        def modelo(a, chave, dados, sistema):
            self.assertIn("O que quer dizer com isso?", dados["fontes"]["wa/citada"]["texto"])
            return dict(aderente=True, unidades=[
                dict(trecho=fato, neutra=False, afirmacoes=[dict(afirmacao=fato, fonte="wa/citada",
                                                                 citacao="O que quer dizer com isso?")]),
                dict(trecho=leitura, neutra=True, afirmacoes=[])])
        _, item, falha = self.rodar(perfil, texto, modelo)
        self.assertIsNone(falha)
        self.entregue(item, fato + "\n\n" + leitura)
        self.assertEqual(self.postagens[-1][0], self.app.INST)
        self.assertEqual(self.postagens[-1][1]["quoted"]["key"]["participant"], COMANDANTE)
        self.assertEqual(len(self.app.fila_listar()), 2)
        # Reentrega do mesmo gatilho recupera as mesmas tentativas e os mesmos recibos.
        _, repetido, _ = self.rodar(perfil, texto, modelo)
        self.assertEqual(repetido["id"], item["id"])
        self.assertEqual(len(self.app.fila_listar()), 2)

    def test_aderente_com_sem_lastro_corta_so_a_frase(self):
        perfil = self.preparar()
        texto = "Oi! Você falou de uma viagem no áudio. Quer conversar?"
        def modelo(a, chave, dados, sistema):
            return dict(aderente=True, sem_lastro=dict(unidade=1, afirmacao="viagem no áudio"))
        _, item, falha = self.rodar(perfil, texto, modelo)
        self.assertIsNone(falha)
        self.entregue(item, "Oi! Quer conversar?")

    def test_grupo_quatro_baloes_43_unidades_corta_no_ultimo(self):
        social = ["Como você está?"] * 10
        fato = "O grupo decidiu viajar ontem."
        blocos = [" ".join(social + ["Oi!"]) for _ in range(3)]
        ultimo = " ".join(social[:4] + [fato] + social[5:])
        texto = "\n\n".join(blocos + [ultimo])
        self.assertEqual(len(self.rel._unidades(texto)), 43)
        perfil = self.preparar(grupo=True)
        estado, fontes, *_ = self.rel.contexto(self.app._APP, self.rel._envelope(self.app._APP, {
            "para":perfil["jid"],"instancia":self.app.INST,"origem":"atendente","por":"atendente.py",
            "texto":texto,"evento_044f":dict(tipo="ponte", referencia="chamado",entrada=self.pedido["entrada"], fatos={})}))
        parecer = Mock(return_value=dict(aderente=True, sem_lastro=dict(unidade=1, afirmacao=fato)))
        with patch.object(self.rel, "_modelo", parecer), self.assertRaises(self.rel.SemLastro) as erro:
            self.rel._verificar_afirmacoes(self.app._APP, texto, fontes, estado, tratamento={"tipo":"ponte","evento":True})
        self.assertEqual(erro.exception.unidade, 37)
        corte = self.rel.corte_da_ponte(texto, erro.exception)
        self.assertEqual(corte, "\n\n".join(blocos + [" ".join(social[:-1])]))
        parecer.assert_called_once()

    def test_duas_reescritas_sem_cobertura_minima_independente_do_modelo(self):
        perfil = self.preparar()
        texto = "Você mudou de emprego ontem?"
        def modelo(*args):
            return dict(aderente=True, unidades=[])
        redatora = Mock(return_value=dict(responder=True, mensagem=texto, autoria="modelo"))
        _, item, falha = self.rodar(perfil, texto, modelo, redatora=redatora)
        self.assertEqual(redatora.call_count, 2)
        self.assertIsNone(falha)
        self.entregue(item, ponte.MINIMA)
        self.assertEqual(len(self.postagens), 1)

    def test_duas_reescritas_sem_texto_tambem_entregam(self):
        perfil = self.preparar()
        nova = Mock(return_value={"erro":"sem modelo"})
        _, item, falha = self.rodar(perfil, "Você mudou ontem?", lambda *a: {}, redatora=nova)
        self.assertIsNone(falha)
        self.assertEqual(nova.call_count, 2)
        self.entregue(item, ponte.MINIMA)
        # A redatora recuperou-se antes de repetir o gatilho. A tentativa 2 que
        # faltava deve encontrar o recibo da mínima, já entregue na tentativa 4.
        with patch.object(self.rel, "_modelo", side_effect=AssertionError("nova redação")):
            repetido = self.app.fila_diretriz(dict(self.pedido, tentativa=2, material="Oi!"))
        self.assertEqual(repetido["id"], item["id"])
        self.assertEqual(len(self.postagens), 1)

    def test_nome_configurado_e_apelido_so_do_mesmo_fio(self):
        perfil = self.preparar()
        gravar(self.cfg, dict(ativo=True, conversas=[
            dict(jid=AMIGA, perfil="ponte", ligado=True, cliente="Fulana", proprios=["Fula"]),
            dict(jid="p@s.whatsapp.net", perfil="ponte", ligado=True, cliente="Alheia")]))
        texto = "Oii, Fula!"
        def modelo(a, chave, dados, sistema):
            self.assertEqual(dados["fontes"]["identidade-ponte"]["texto"], "Fulana\nFula")
            return dict(aderente=True, unidades=[dict(neutra=False, afirmacoes=[
                dict(afirmacao="vocativo", fonte="identidade-ponte", citacao="Fula")])])
        _, item, falha = self.rodar(perfil, texto, modelo)
        self.assertIsNone(falha)
        self.entregue(item, texto)

    def test_import_frio_com_os_dois_montes_e_ferramentas_ja_no_path(self):
        origem = Path(ponte.__file__).resolve().parent
        raso = self.base / "governanca-evolution"
        f = self.base / "governanca-rotinas/ferramentas"
        e = f / "evolution"
        raso.mkdir()
        for src in (origem.parent, origem, origem / "vps/mensageiro"):
            destino = f / src.relative_to(origem.parent)
            destino.mkdir(parents=True, exist_ok=True)
            for p in src.glob("*.py"):
                if not p.name.startswith(("teste", "ensaio")):
                    shutil.copyfile(p, destino/p.name)
        shutil.copytree(origem/"perfis/ponte", e/"perfis/ponte")
        for nome in ("_comum.py","retencao.py"):
            shutil.copyfile(e/nome, raso/nome)
        script = """
from pathlib import Path
import sys
raso, f = map(Path, sys.argv[1:])
sys.path[:0] = [str(raso),str(f)]
import _comum, retencao
assert Path(_comum.__file__).parent == raso
at, p = retencao._modulos_ponte(f)
assert _comum.AQUI == f/'evolution'
assert Path(p.__file__).parent == _comum.AQUI
assert Path(at.autonomia.__file__) == f/'autonomia.py'
assert Path(at.atendimento.__file__) == f/'atendimento.py'
assert Path(at.gasto.__file__) == f/'gasto_api.py'
assert p.base_pronta() == [], p.base_pronta()
"""
        proc = subprocess.run([sys.executable, "-I", "-B", "-c", script, str(raso), str(f)],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_pessoal_encaminha_para_ponte_com_cursor_da_instancia(self):
        perfil = self.preparar()
        cfg = dict(nossos={}, conversas=[perfil], ativo=True)
        regs = [dict(jid=AMIGA, id="chamado", texto="Oii", ts=T, instancia="pessoal")]
        estado = {AMIGA: {"ultimo_ts":T+1}, "_trafego_pessoal":{AMIGA:{"ultimo_ts":T-1}}}
        proprio = estado["_trafego_pessoal"]
        with (patch.object(atendente, "lead_do_anuncio"), patch.object(atendente, "privado_vetado", return_value=None),
              patch.object(atendente.puxar, "achar", return_value=(None,None)),
              patch.object(ponte, "passada_conversa", return_value=1) as passada):
            n = atendente._passada_fio({}, cfg, estado, ({},{}), {}, {}, None, "pessoal","pessoal",AMIGA,
                                        {AMIGA}, regs, proprio, [])
        self.assertEqual(n, 1)
        self.assertEqual(passada.call_args.args[-1]["_instancia_fio"], "pessoal")
        self.assertIs(passada.call_args.kwargs["estado_fio"], proprio[AMIGA])
        self.assertEqual(estado[AMIGA]["ultimo_ts"], T+1)

    def test_posse_humana_bloqueia_inclusive_minima(self):
        self.preparar()
        with patch.object(self.app, "assumida", return_value=True), patch.object(self.rel, "_modelo") as modelo:
            item = self.app.fila_diretriz(dict(self.pedido, material=ponte.MINIMA))
        self.assertEqual(item["estado"], "recusado")
        self.assertFalse(item.get("reescrever"))
        modelo.assert_not_called()
        self.assertFalse(self.postagens)

    def retida(self, perfil):
        self.enterContext(patch.dict(os.environ, RETENCAO_TIME="1", RETENCAO_DADOS=str(self.base/"retencao")))
        c = retencao.da_conversa("ponte", "lastro", "ponte_retida", {"INSTANCIA":"pessoal"}, perfil,
                                 [{"id":"chamado","texto":"Oii","ts":self.instante}], "parecer_sem_cobertura_integral",
                                 gatilho={"id":"chamado"})
        retencao.transicionar(c["id"], de="triagem", para="cargo", dono="CIO", prazo=time.time()+60, chave="classificar")
        a = retencao.acionar(c["id"], "responder", chave="responder", dados={
            "texto":"Oi! Como você está?", "cargo":"CIO","sessao":"bancada"})
        return c["id"], a["id"]

    def test_primeiro_contato_da_escada_preserva_escuta_e_fecha_por_recibo(self):
        perfil = self.preparar()
        perfil["_ctx_retencao"].update(msgs_pessoa_hoje=1, pergunta=False, proprios=["Fulana"])
        cid, aid = self.retida(perfil)
        with patch.object(self.rel, "_modelo", side_effect=AssertionError("social exige modelo")):
            retencao.consumir(self.app._APP)
            acao = retencao.consultar_acao(aid)
            self.assertEqual(acao["estado"], "aguarda_recibo", acao.get("resultado"))
            self.app.despachar_item(self.app.fila_ler(aid))
            retencao.consumir(self.app._APP)
        self.assertEqual(retencao.ler(cid)["estado"], "fechado")
        self.assertTrue(retencao.consultar_acao(aid)["resultado"]["recibo"])

    def test_indexerror_e_filenotfound_recusam_uma_vez(self):
        perfil = self.preparar()
        cid, aid = self.retida(perfil)
        with patch.object(retencao, "_preparar", side_effect=IndexError("simulado")) as preparar:
            retencao.consumir(self.app._APP)
            retencao.consumir(self.app._APP)
        preparar.assert_called_once()
        acao = retencao.consultar_acao(aid)
        self.assertEqual(acao["estado"], "recusada")
        self.assertIn("IndexError", acao["resultado"]["motivo"])
        outro = retencao.acionar(cid, "responder", chave="revisar", dados={
            "texto":"Oi!", "cargo":"CIO","sessao":"bancada"})
        with patch.object(retencao, "_consumir_um", side_effect=FileNotFoundError("detalhe interno")):
            retencao.consumir(self.app._APP)
        acao = retencao.consultar_acao(outro["id"])
        self.assertEqual(acao["estado"], "recusada")
        self.assertNotIn("detalhe interno", str(acao["resultado"]))

    def test_excecao_apos_reserva_recupera_recibo_em_um_envio(self):
        cid, aid = self.retida(self.preparar())
        criar = self.app.fila_criar
        def interromper(*args, **kw):
            criar(*args, **kw)
            raise RuntimeError("queda depois de gravar")
        with patch.object(self.app, "fila_criar", side_effect=interromper) as chamada:
            retencao.consumir(self.app._APP)
            retencao.consumir(self.app._APP)
            chamada.assert_called_once()
        self.assertEqual(retencao.consultar_acao(aid)["estado"], "aguarda_recibo")
        self.app.despachar_item(self.app.fila_ler(aid))
        retencao.consumir(self.app._APP)
        self.assertEqual(retencao.ler(cid)["estado"], "fechado")
        self.assertEqual(len(self.postagens), 1)
