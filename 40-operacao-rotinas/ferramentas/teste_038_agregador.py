"""Aceite S3 com livros, evidência sem texto e transporte simulado pela bancada S2."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from datetime import datetime, timedelta
import io
import json
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

import experimentos_medicao as M
import teste_038_livro as S2
from evolution import experimentos_comerciais as EXP, trafego


HORA = timedelta(hours=1)
T0 = datetime(2026, 11, 2, 9, tzinfo=trafego.BRT)
FIM = T0 + 8 * 24 * HORA


def iso(data):
    return data.isoformat()


def marca(fase, a, turno, quando, *identidade, **campos):
    return EXP.marca(fase, turno, a, quando=iso(quando), identidade=(turno, *identidade), **campos)


class Agregador(unittest.TestCase):
    def setUp(self):
        self.fichas = EXP.carregar()
        self.abr = self.fichas["ABR-01", 1]
        self.abr.update(ligado=True, t0=iso(T0))
        self.pasta = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.banco = self.pasta / "alocacao.sqlite3"

    def alocar(self, bloco, n, data, *, canal="pessoal"):
        return EXP.atribuir(self.fichas, "ABR-01", f"pessoa-fixture-{bloco}-{n}", canal_entrada=canal, canal=canal,
                            voz=EXP.CANAIS[canal], origem="anuncio-fixture", relacao="lead_anuncio",
                            oportunidade=f"oportunidade-{bloco}-{n}", ciclo_em=data.timestamp(), agora=data,
                            banco=self.banco)

    def trilha(self, bloco, n, a, data):
        turno = f"turno-{bloco}-{n}"
        recibo = EXP.chave_evento("transporte", turno)
        entrada = EXP.chave_evento("entrada", turno)
        linhas = [EXP.marca_atribuicao(turno, a, None)]
        if n < 8:
            linhas.append(marca("tentativa", a, turno, data + HORA, 1, numero_tentativa=1))
            linhas.append(marca("recibo", a, turno, data + HORA, recibo, recibo_id=recibo, recibos=[recibo]))
            categoria = {6: "reacao", 7: "automatica"}.get(n, "entrada_humana")
            linhas.append(marca("resultado", a, turno, data + 2 * HORA, entrada, recibo_id=recibo, entrada_id=entrada,
                                apos_outra_iniciativa=n == 3, resultado=categoria))
            if n < 5:
                linhas.append(marca("classificacao", a, turno, data + 3 * HORA, entrada,
                                    recibo_id=recibo, entrada_id=entrada,
                                    resultado="pertinente" if n < 4 else "impertinente"))
        if n == 8:
            linhas.append(marca("entrega_incerta", a, turno, data + HORA, 1, numero_tentativa=1))
        if n == 9:
            linhas.append(marca("fonte_indisponivel", a, turno, data + HORA, "historico"))
        return linhas

    def fixture(self, escala):
        tarefas = [(bloco, n, FIM - HORA if n >= 10 else T0)
                   for bloco in range(escala) for n in range(12)]
        with ThreadPoolExecutor(max_workers=12) as pool:
            atribuicoes = list(pool.map(lambda t: self.alocar(*t), tarefas + tarefas[::-1]))
        corte = len(tarefas)
        self.assertEqual(atribuicoes[:corte], atribuicoes[corte:][::-1])
        alocadas = atribuicoes[:corte]
        self.assertEqual(len({a["evento_id"] for a in alocadas}), corte)
        self.assertEqual({a["variante_id"] for a in alocadas}, {"A", "B"})
        trafego_linhas, sdr_linhas, evidencias = [], [], []
        for (bloco, n, data), a in zip(tarefas, alocadas):
            atribuida, *movimentos = self.trilha(bloco, n, a, data)
            lead = f"L-fixture-{bloco}-{n}"
            trafego_linhas.append(dict(atribuida, id=atribuida["id_evento"], lead=lead))
            if n == 0:
                trafego_linhas.extend([dict(evento="call_proposta", id=f"convite-{bloco}", lead=lead, quando=iso(data + HORA)),
                                      dict(evento="chegou", id=f"chegou-{bloco}", lead=lead, quando=iso(data))])
            for m in movimentos:
                if m["fase"] == "classificacao":
                    evidencias.append(m)
                else:
                    sdr_linhas.append(m)
                    trafego_linhas.append(dict(m, lead=lead, id=m["id_evento"]))
        return dict(trafego=trafego_linhas, sdr=sdr_linhas, evidencias=evidencias)

    def agregar(self, livros, fim=FIM, **kw):
        return M.agregar(livros, self.fichas, iso(T0), iso(fim), **kw)

    def conferir_aceite(self, resultado, escala):
        resumo = resultado["total"]
        self.assertEqual(resumo["alocados"], 12 * escala)
        self.assertEqual(resumo["atribuicao"]["fracao"], f"{3 * escala}/{10 * escala}")
        self.assertEqual(resumo["envio"]["fracao"], f"{3 * escala}/{8 * escala}")
        self.assertEqual(resumo["pendentes"], 2 * escala)
        self.assertEqual(resumo["janela_apos_recibo"]["fracao"], f"{3 * escala}/{8 * escala}")
        self.assertEqual(resumo["atribuicao"]["desconhecidos"], 3 * escala)
        self.assertEqual(resumo["envio"]["desconhecidos"], escala)
        self.assertEqual(resumo["categorias"]["apos_outra_iniciativa"], escala)
        self.assertEqual(resumo["categorias"]["reacao"], escala)
        self.assertEqual(resumo["categorias"]["automatica"], escala)
        self.assertEqual(resumo["entrega_incerta"], escala)
        self.assertEqual(resumo["pessoas_com_conflito"], 0)
        self.assertEqual(resumo["d7"]["call_proposta"], escala)
        self.assertEqual(resumo["d7"]["call_convite_confirmado"], 0)
        self.assertEqual(resumo["d7"]["realizadas"], M._taxa(0, 10 * escala, 10 * escala))
        self.assertEqual(resultado["legado"]["trafego"]["calls"], escala)
        self.assertEqual(resultado["legado"]["trafego"]["leads"], escala)
        self.assertEqual(sum(g["alocados"] for g in resultado["grupos"]), 12 * escala)
        self.assertEqual(sum(e["envio"]["N"] for e in resultado["estratos"]), 8 * escala)

    def test_aceite_12_pessoas_e_replay_120(self):
        for escala in (1, 10):
            livros = self.fixture(escala)
            resultado = self.agregar(livros)
            self.conferir_aceite(resultado, escala)
            rng = random.Random(38)
            replay = {livro: linhas * 3 for livro, linhas in livros.items()}
            for linhas in replay.values():
                rng.shuffle(linhas)
            self.assertEqual(self.agregar(replay), resultado)
            print(f'038-S3 {12 * escala} alocados: {resultado["total"]["atribuicao"]["fracao"]} por atribuição, '
                  f'{resultado["total"]["envio"]["fracao"]} por envio, {2 * escala} pendentes')

    def test_corte_distingue_relogios_e_evento_observado_depois(self):
        a = self.alocar(0, 0, T0)
        atribuida, tentativa, recibo, resultado, classificacao = self.trilha(0, 0, a, T0)
        livros = dict(trafego=[atribuida, tentativa, recibo], sdr=[resultado, classificacao])
        resumo = self.agregar(livros, T0 + 24 * HORA)["total"]
        self.assertEqual(resumo["atribuicao"]["fracao"], "1/1")
        self.assertEqual(resumo["envio"]["fracao"], "1/1")
        self.assertEqual(resumo["janela_apos_recibo"]["fracao"], "0/0")
        self.assertEqual(resumo["pendentes_apos_recibo"], 1)

        tardio = dict(recibo, quando=iso(T0 + 25 * HORA))
        resultado = dict(resultado, quando=iso(T0 + 26 * HORA))
        classificacao = dict(classificacao, quando=iso(T0 + 27 * HORA))
        livros = dict(trafego=[atribuida, tentativa, tardio], sdr=[resultado, classificacao])
        resumo = self.agregar(livros, T0 + 49 * HORA)["total"]
        self.assertEqual(resumo["atribuicao"]["fracao"], "0/1")
        self.assertEqual(resumo["envio"]["fracao"], "0/0")
        self.assertEqual(resumo["envios_apos_janela"], 1)
        self.assertEqual(resumo["janela_apos_recibo"]["fracao"], "1/1")

        livros["sdr"][-1] = dict(classificacao, observado_em=iso(T0 + 50 * HORA))
        resumo = self.agregar(livros, T0 + 49 * HORA)["total"]
        self.assertEqual(resumo["janela_apos_recibo"], M._taxa(0, 1, 1))

    def test_fonte_perdida_preserva_positivos_e_leitura_d5_sem_variante(self):
        livros = self.fixture(1)
        caso = dict(evento="medicao_sdr", caso="a" * 64, regua="b" * 64, origem="K", sequencia=1,
                    observado_em=iso(T0 + HORA), inicio=iso(T0), primeira_reprovou=True, recuperado=True)
        livros["sdr"].extend([caso, dict(caso, sequencia=2)])
        parcial = self.agregar(livros, fontes={"sdr": "incompleta"})
        self.assertEqual(parcial["fontes"]["sdr"], "incompleta")
        self.assertEqual(parcial["total"]["atribuicao"], M._taxa(3, 10, 7))
        self.assertEqual(parcial["legado"]["d5"]["grupos"][0]["fracao"], "1/1")
        caminho = self.pasta / "extrato.jsonl"
        self.assertEqual(M.ler_extrato(caminho), ([], "indisponivel"))
        caminho.write_text(json.dumps(caso) + "\n{interrompida\n", encoding="utf-8")
        self.assertEqual(M.ler_extrato(caminho), ([caso], "incompleta"))

    def test_recibo_compartilhado_entre_pessoas_e_troca_de_braco_nao_creditam(self):
        a, b, c = (self.alocar(0, n, T0) for n in range(3))
        la, lb, lc = [self.trilha(0, n, m, T0) for n, m in enumerate((a, b, c))]
        lb[2] = dict(lb[2], recibo_id=la[2]["recibo_id"], recibos=la[2]["recibos"])
        lc[2] = dict(lc[2], variante_id=({"A", "B"} - {c["variante_id"]}).pop())
        saida = self.agregar(dict(trafego=la + lb, sdr=lc))["total"]
        self.assertEqual(saida["pessoas_com_conflito"], 3)
        self.assertEqual(saida["atribuicao"], M._taxa(0, 3, 3))
        self.assertEqual(saida["envio"]["N"], 0)

    def test_reacao_antes_de_resposta_e_iniciativa_posterior(self):
        a = self.alocar(0, 0, T0)
        atribuida, tentativa, recibo, *_ = self.trilha(0, 0, a, T0)
        turno = recibo["turno_id"]
        transporte, instancia = "recibo-1", "teste"
        recibo["recibo_id"] = EXP.chave_evento("transporte", instancia, transporte)
        recibo["recibos"] = [recibo["recibo_id"]]
        em = T0 + HORA
        msgs = [dict(id=id_, ts=(em + timedelta(minutes=n)).timestamp(), nosso=nosso, tipo=tipo, texto=texto,
                     quando=iso(em + timedelta(minutes=n)))
                for n, (id_, nosso, tipo, texto) in enumerate([
                    (transporte, True, "texto", "Pergunta?"), ("reacao", False, "reaction", ""),
                    ("resposta", False, "texto", "Sim"), ("toque", True, "texto", "Outra?"),
                    ("posterior", False, "texto", "Não"), ("parada", False, "texto", "Pare")])]
        marcas = list(EXP.marcas_resultado(turno, a, None, msgs, instancia=instancia, recibo=transporte,
                                          inicio=T0.timestamp(), recusa=lambda s: s == "Pare"))
        self.assertEqual(len({m["id_evento"] for m in marcas}), 4)
        self.assertEqual([m["apos_outra_iniciativa"] for m in marcas], [False, False, True, True])
        legada = dict(marcas[0], id_evento=EXP.chave_evento("resultado", a["evento_id"], instancia, transporte))
        evidencias = [marca("classificacao", a, turno, em + 2 * HORA, m["entrada_id"],
                            entrada_id=m["entrada_id"], recibo_id=m["recibo_id"], resultado="pertinente")
                      for m in marcas[1:3]]
        saida = self.agregar(dict(trafego=[atribuida, tentativa, recibo, legada], sdr=marcas,
                                   evidencias=evidencias))["total"]
        self.assertEqual(saida["atribuicao"], M._taxa(1, 1))
        self.assertEqual(saida["categorias"], dict(apos_outra_iniciativa=1, parada=1, pertinente=1, reacao=1))

    def test_k1_fecha_em_12_h_e_preserva_canal_de_entrada_apos_mudanca(self):
        ficha = self.fichas["K1-01", 1]
        ficha.update(ligado=True, t0=iso(T0))
        a = EXP.atribuir(self.fichas, "K1-01", "pessoa-fixture-k1", canal_entrada="automacao", canal="pessoal",
                        voz=EXP.CANAIS["pessoal"], origem="origem-fixture", relacao="prospect",
                        oportunidade="k1", ciclo_em=T0.timestamp(), agora=T0, banco=self.banco)
        linhas = self.trilha("K1", 1, a, T0)
        livros = dict(trafego=[], sdr=linhas)
        self.assertEqual(self.agregar(livros, T0 + 11 * HORA)["total"]["pendentes"], 1)
        corte = self.agregar(livros, T0 + 12 * HORA)
        self.assertEqual(corte["total"]["atribuicao"], M._taxa(1, 1))
        self.assertEqual({e["estrato_inicial"]["canal_entrada"] for e in corte["estratos"]}, {"automacao"})
        self.assertEqual({e["variante_id"] for e in corte["estratos"]}, {"A", "B"})

    def test_replay_de_resultado_com_ordem_complementada_nao_resgata_credito(self):
        a = self.alocar(0, 0, T0)
        atribuida, tentativa, recibo, resultado, evidencia = self.trilha(0, 0, a, T0)
        reconciliado = dict(resultado, id_evento=EXP.chave_evento("reconciliado", resultado["entrada_id"]),
                            apos_outra_iniciativa=True)
        corte = self.agregar(dict(trafego=[atribuida, tentativa, recibo, resultado], sdr=[reconciliado, evidencia]))
        self.assertEqual(corte["total"]["atribuicao"], M._taxa(0, 1))
        self.assertEqual(corte["total"]["categorias"], {"apos_outra_iniciativa": 1})

    def test_primeira_oportunidade_resiste_a_reatribuicao_em_outra_revisao(self):
        a = self.alocar(0, 0, T0)
        ficha = dict(self.abr, revisao=2)
        self.fichas["ABR-01", 2] = ficha
        posterior = dict(a, revisao=2, hash_revisao=EXP._versao(ficha),
                         atribuida_em=iso(T0 + 30 * HORA), evento_id=EXP.chave_evento("outra-oportunidade"),
                         variante_id=({"A", "B"} - {a["variante_id"]}).pop())
        livros = dict(trafego=self.trilha(0, 0, a, T0), sdr=self.trilha(1, 0, posterior, T0 + 30 * HORA))
        corte = self.agregar(livros)
        self.assertEqual(corte["total"]["alocados"], 1)
        self.assertEqual(corte["total"]["pessoas_com_conflito"], 1)
        self.assertEqual({g["revisao"] for g in corte["grupos"]}, {1})

    def test_cli_le_os_tres_extratos_e_emite_apenas_o_agregado(self):
        livros = self.fixture(1)
        args = ["experimentos_medicao.py", "--t0", iso(T0), "--fim", iso(FIM)]
        for nome, linhas in livros.items():
            destino = self.pasta / (nome + ".jsonl")
            destino.write_text("".join(json.dumps(linha) + "\n" for linha in linhas), encoding="utf-8")
            args.extend(["--" + nome, str(destino)])
        saida = io.StringIO()
        with patch("sys.argv", args), redirect_stdout(saida):
            M.main()
        self.conferir_aceite(json.loads(saida.getvalue()), 1)
        self.assertNotIn(livros["trafego"][0]["pessoa_id"], saida.getvalue())

    def test_call_d7_exige_prova_explicita_e_exclui_realizacao_tardia(self):
        a, b = [self.alocar(0, n, T0) for n in range(2)]
        linhas = [EXP.marca_atribuicao("a", a, None), EXP.marca_atribuicao("b", b, None),
                  marca("call_convite_confirmado", a, "a", T0 + HORA),
                  marca("call_marcada", a, "a", T0 + 2 * HORA),
                  marca("call_realizada", a, "a", T0 + 25 * HORA),
                  marca("call_realizada", b, "b", T0 + 169 * HORA)]
        resultado = self.agregar(dict(trafego=linhas, sdr=[]))["total"]["d7"]
        self.assertEqual(resultado["call_proposta"], 1)
        self.assertEqual(resultado["call_marcada"], 1)
        self.assertEqual(resultado["realizadas"], M._taxa(1, 2, 1))


class AgregadorNoAtendente(S2.LivroAtendente):
    def test_replay_concorrente_com_interrupcao_e_parada_em_20_entradas(self):
        super().test_replay_concorrente_com_interrupcao_e_parada_em_20_entradas()
        linhas = S2.ler(self.livro)
        resultado = M.agregar(dict(trafego=linhas, sdr=linhas), EXP.carregar(),
                              iso(self.t - HORA), iso(self.t + 25 * HORA))
        self.assertEqual(resultado["total"]["atribuicao"]["fracao"], "0/20")
        self.assertEqual(resultado["total"]["envio"]["fracao"], "0/10")
        self.assertEqual(resultado["total"]["categorias"]["apos_outra_iniciativa"], 1)

    def test_120_entradas_simultaneas_com_aceite_sem_recibo_e_paradas(self):
        total, enviados = 120, 80
        self.cfg["trafego"]["pessoal_novos_por_dia"] = total + 10
        self.gravar_cfg()

        def entrar(n):
            self.msg(mid=f"entrada-{n}", jid=f"551190005{n:04d}@s.whatsapp.net", texto=S2.F.FRASE, referral=True)

        with ThreadPoolExecutor(max_workers=12) as pool:
            list(pool.map(entrar, range(total)))
        self.passada()
        itens = self.app.fila_listar("aprovado")
        self.assertEqual(len(itens), total)
        atribuicoes = {i["id"]: i["turno_atendimento"]["experimento"]["variante_id"] for i in itens}
        for n, item in enumerate(itens[enviados:]):
            self.msg(mid=f"parada-{n}", jid=item["para"], ts=self.ts + 1, texto="Pare de me escrever")

        def interromper(metodo, rota, corpo=None, **kw):
            status, resposta = self.evolution(metodo, rota, corpo, **kw)
            if rota.startswith("/message/sendText/"):
                self.msg(resposta["key"]["id"], corpo["number"] + "@s.whatsapp.net",
                         ts=int(S2.F.T.agora().timestamp()), texto=corpo["text"], de_mim=True, ao_vivo=False)
                raise S2.S1.Interrupcao
            return status, resposta

        with patch.object(self.app, "evo", side_effect=interromper):
            for item in itens[:enviados]:
                with self.assertRaises(S2.S1.Interrupcao):
                    self.app.despachar_item(item)

        self.app = self.subir_mensageiro()
        S2.S1.Atendente.configurar_app(self)
        self.passada()
        with ThreadPoolExecutor(max_workers=12) as pool:
            list(pool.map(self.app.despachar_item, itens + itens[::-1]))

        def corte(linhas):
            return M.agregar(dict(trafego=linhas, sdr=linhas[::-1]), EXP.carregar(),
                             iso(self.t - HORA), iso(self.t + 25 * HORA))

        self.passada()
        antes = corte(S2.ler(self.spool))
        self.assertEqual(antes["total"]["atribuicao"]["fracao"], "0/120")
        self.assertEqual(antes["total"]["envio"]["N"], 0)
        self.assertEqual(antes["total"]["entrega_incerta"], enviados)
        self.assertEqual(antes["total"]["operacionais"]["veto"], total - enviados)
        destinos = [p["number"] for p in self.postagens]
        self.assertEqual(len(destinos), enviados)
        self.assertCountEqual(destinos, [item["para"].split("@")[0] for item in itens[:enviados]])

        for n, item in enumerate(itens[:enviados], 1):
            self.app.conciliar_atendimento(item["id"], resposta_id=f"recibo-{n}", **S2.ORDEM)
        self.passada()
        self.passada()
        S2.F.T.descarregar()
        linhas = S2.ler(self.livro)
        marcas = [m for m in linhas if m["evento"] == "experimento_comercial"]
        self.assertEqual({m["turno_id"]: m["variante_id"] for m in marcas if m["fase"] == "atribuido"}, atribuicoes)
        self.assertEqual(len([m for m in marcas if m["fase"] == "recibo"]), enviados)
        depois = corte(linhas)["total"]
        self.assertEqual(depois["envio"]["fracao"], "0/80")
        self.assertEqual(depois["entrega_incerta"], 0)
        self.assertEqual(depois["pessoas_com_conflito"], 0)
        self.assertEqual(len(S2.ler(self.app.ENVIOS)), enviados)
        print("038-S3 transporte simulado: 120 atribuições, 80 recibos conciliados, 40 paradas e zero violações")


if __name__ == "__main__":
    unittest.main()
