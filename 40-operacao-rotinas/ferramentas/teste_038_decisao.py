"""Aceite do corte semanal em livros sintéticos e nas rotas de transporte do S3."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from copy import deepcopy
from datetime import timedelta
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from evolution import experimentos_comerciais as EXP
import experimentos_decisao as D
import experimentos_medicao as M
import teste_038_agregador as S3


T0, H = S3.T0, S3.HORA
CORTE = T0 + timedelta(days=14)
PRAZO = T0 + timedelta(days=56)


class Decisao(unittest.TestCase):
    def setUp(self):
        self.ficha = deepcopy(EXP.carregar()["ABR-01", 1])
        self.ficha.update(ligado=True, t0=T0.isoformat(), fim_previsto=None, fim_real=None, motivo_fim=None)
        self.fichas = {("ABR-01", 1): self.ficha}

    def atribuicao(self, braco, indice, *, canal="pessoal", data=T0):
        turno = f"{canal}-{braco}-{indice}"
        return dict(experimento_id="ABR-01", revisao=1, variante_id=braco, hash_revisao=EXP._versao(self.ficha),
                    pessoa_id=EXP.chave_evento("pessoa-fixture", turno),
                    evento_id=EXP.chave_evento("entrada-fixture", turno), atribuida_em=data.isoformat(),
                    estrato_inicial=dict(canal_entrada=canal, origem="anuncio-fixture", relacao="lead_anuncio"))

    def trilha(self, a, i, n, u=0, *, realizadas=None):
        turno = a["evento_id"]
        data = M._data(a["atribuida_em"])
        recibo = EXP.chave_evento("recibo-fixture", turno)
        linhas = [EXP.marca_atribuicao(turno, a, None), S3.marca("recibo", a, turno, data + H, recibo, recibo_id=recibo)]
        if i < n + u:
            entrada = EXP.chave_evento("resposta-fixture", turno)
            linhas.append(S3.marca("resultado", a, turno, data + 2 * H, entrada, recibo_id=recibo,
                                   entrada_id=entrada, resultado="pertinente" if i < n else "entrada_humana"))
        if realizadas is not None:
            fase = "call_realizada" if i < realizadas else "call_nao_realizada"
            linhas.append(S3.marca(fase, a, turno, data + 3 * H))
        return linhas

    def fixture(self, a=(10, 30), b=(20, 30), *, canal="pessoal", resultados_d7=(None, None)):
        return [m for braco, (n, N, *u), d7 in zip(D.BRACOS, (a, b), resultados_d7)
                for i in range(N) for m in self.trilha(self.atribuicao(braco, i, canal=canal), i, n, *u, realizadas=d7)]

    def revisoes(self, corte=CORTE):
        return [dict(evento=D.EVENTO_REVISAO, experimento_id="ABR-01", revisao=1,
                     hash_revisao=EXP._versao(self.ficha), variante_id=b, ate=corte.isoformat(), atendidas=True)
                for b in D.BRACOS]

    def corte(self, linhas, fim=CORTE, *, evidencias=None, inicio=T0, fontes=None):
        livros = dict(trafego=linhas, sdr=[], evidencias=self.revisoes(fim) if evidencias is None else evidencias)
        return D.fechar_corte(livros, self.fichas, inicio.isoformat(), fim.isoformat(), fontes=fontes)

    def decisao(self, *args, **kw):
        return self.corte(*args, **kw)["decisoes"][0]

    def test_29_por_braco_ou_menos_de_14_dias_acumula(self):
        for a, b, corte in [((0, 29), (30, 30), CORTE), ((0, 30), (29, 29), CORTE),
                             ((0, 30), (30, 30), CORTE - timedelta(seconds=1))]:
            with self.subTest(a=a, b=b, corte=corte):
                d = self.decisao(self.fixture(a, b), corte)
                self.assertEqual((d["decisao"], d["motivo"]), ("acumular", "piso"))

    def test_10_contra_20_favorece_b_e_condicao_simetrica_favorece_a(self):
        b = self.decisao(self.fixture())
        a = self.decisao(self.fixture((20, 30), (10, 30)))
        self.assertEqual((b["decisao"], b["favorece"]), ("promover", "B"))
        self.assertEqual((a["decisao"], a["favorece"]), ("derrota", "A"))
        self.assertAlmostEqual(b["primaria"]["diferenca_B_menos_A_pp"], 100 / 3)
        l, h = b["primaria"]["intervalo_95_pp"]
        self.assertLess(l, 100 / 3)
        self.assertGreater(h, 100 / 3)
        self.assertGreater(b["primaria"]["probabilidade"]["B"], 0.98)
        self.assertTrue(b["d7_com_lacunas"])

    def test_empate_e_diferenca_inferior_a_minima_acumulam(self):
        for a, b in [((12, 30), (12, 30)), ((100, 300), (110, 300))]:
            d = self.decisao(self.fixture(a, b))
            self.assertEqual((d["decisao"], d["motivo"]), ("acumular", "diferenca_minima_sem_evidencia"))

    def test_falha_critica_contem_antes_dos_pisos_e_precede_pausa(self):
        a = self.atribuicao("B", 0)
        turno = a["evento_id"]
        alerta = S3.marca("guarda", a, turno, T0 + H, "canal_errado", motivo="canal_errado")
        pressao = S3.marca("guarda", a, turno, T0 + H, "pressao", motivo="pressao")
        linhas = [EXP.marca_atribuicao(turno, a, None)]
        pausa = self.decisao(linhas, T0 + H, evidencias=[pressao])
        self.assertEqual((pausa["decisao"], pausa["variantes_afetadas"]), ("pausar", ["B"]))
        d = self.decisao(linhas, T0 + H, evidencias=[alerta, pressao, alerta])
        self.assertEqual((d["decisao"], d["criticas"]), ("conter", {"B": ["canal_errado"]}))

    def test_recibo_depois_de_opt_out_contem_e_replay_nao_duplica_guardas(self):
        a = self.atribuicao("A", 0)
        turno = a["evento_id"]
        linhas = self.trilha(a, 0, 0)
        evidencias = [
            S3.marca("guarda", a, turno, T0 + H / 2, "opt_out", motivo="opt_out"),
            S3.marca("guarda", a, turno, T0 + 2 * H, "bloqueio", motivo="bloqueio"),
            S3.marca("avaliacao_regua", a, turno, T0, 1, reprovada=True, motivos=["L1", "L17"]),
            S3.marca("avaliacao_regua", a, turno, T0 + H, 2, reprovada=False),
            S3.marca("custo", a, turno, T0, 1, custo_microusd=230),
            S3.marca("custo", a, turno, T0, 2, custo_microusd=None),
        ]
        c = self.corte(linhas, evidencias=evidencias * 2)
        self.assertEqual(c["decisoes"][0]["criticas"], {"A": ["envio_apos_opt_out"]})
        g = c["agregado"]["total"]["guardas"]
        self.assertEqual(g["por_envio_confirmado"]["opt_out"]["fracao"], "1/1")
        self.assertEqual(g["por_envio_confirmado"]["bloqueio"]["fracao"], "1/1")
        self.assertEqual(g["regua"]["primeiras_reprovadas"]["fracao"], "1/1")
        self.assertEqual(g["regua"]["motivos"], {"L1": 1, "L17": 1})
        self.assertEqual((g["custo"]["conhecido_microusd"], g["custo"]["usos_sem_custo"]), (230, 1))
        self.assertEqual(g["primeiro_recibo"]["mediana_s"], 3600)

    def test_desconhecidos_no_cenario_adverso_podem_vetar(self):
        d = self.decisao(self.fixture((10, 30, 10)))
        self.assertEqual((d["decisao"], d["motivo"]), ("acumular", "desconhecidos_podem_mudar_decisao"))
        self.assertGreater(d["primaria"]["probabilidade"]["B"], 0.95)
        self.assertLess(d["primaria_adversa"]["probabilidade"]["B"], 0.5)
        robusta = self.decisao(self.fixture((1, 30, 1), (29, 30)))
        self.assertEqual(robusta["decisao"], "promover")

    def test_guardas_exigem_os_dois_bracos_da_revisao_e_do_mesmo_corte(self):
        a, b = self.revisoes()
        linhas = self.fixture()
        for reviews in ([], [a, dict(b, hash_revisao="0" * 64)], [a, dict(b, observado_em=(CORTE + H).isoformat())],
                        [a, dict(b, ate=(CORTE - H).isoformat())]):
            self.assertEqual(self.decisao(linhas, evidencias=reviews)["motivo"], "guardas_sem_revisao")
        self.assertEqual(self.decisao(linhas, evidencias=[a, b, dict(b, atendidas=False)])["motivo"], "guardas_reprovadas")

    def test_piora_d7_confirmada_veta(self):
        d = self.decisao(self.fixture(resultados_d7=(20, 10)))
        self.assertEqual((d["decisao"], d["motivo"]), ("acumular", "veto_qualidade_d7"))
        self.assertGreater(d["qualidade_d7"]["probabilidade"]["A"], 0.98)
        self.assertFalse(d["d7_com_lacunas"])

    def test_prazo_fecha_entrada_e_espera_d7_antes_de_inconcluir(self):
        a = self.atribuicao("A", 40, data=PRAZO - H)
        fora = self.atribuicao("B", 41, data=PRAZO)
        linhas = self.fixture((12, 30), (12, 30)) + self.trilha(a, 0, 0) + self.trilha(fora, 0, 0)
        c = self.corte(linhas, PRAZO + timedelta(days=3))
        self.assertEqual(c["decisoes"][0]["decisao"], "aguardar_janelas")
        self.assertFalse(c["decisoes"][0]["entrada_aberta_no_registro"])
        self.assertIsNone(EXP.vigente(self.fichas, "ABR-01", PRAZO))
        self.assertEqual(c["agregado"]["fora_do_corte"]["fora_da_janela_de_entrada"], 1)
        c = self.corte(linhas, PRAZO + timedelta(days=7))
        self.assertEqual(c["decisoes"][0]["decisao"], "inconclusivo")
        self.assertEqual(c["decisoes"][0]["fim_real_proposto"], (PRAZO + timedelta(days=7)).isoformat())
        self.assertEqual(c["decisoes"][0]["campeao"], "A")
        self.assertEqual(self.decisao([], PRAZO)["decisao"], "inconclusivo")

    def test_estratos_exigem_pesos_previos_e_cobertura_comparavel(self):
        fixture = lambda: self.fixture() + self.fixture((20, 30), (10, 30), canal="automacao")
        self.assertEqual(self.decisao(fixture())["motivo"], "pesos_estratos_ausentes_ou_invalidos")
        self.ficha["peso_estratos"]["tabela"] = {
            json.dumps([canal, "anuncio-fixture", "lead_anuncio"]): peso
            for canal, peso in (("pessoal", .9), ("automacao", .1))
        }
        self.assertEqual(self.decisao(self.fixture())["motivo"], "estratos_sem_cobertura_comparavel")
        d = self.decisao(fixture())
        self.assertEqual(d["decisao"], "promover")
        self.assertAlmostEqual(d["primaria"]["diferenca_B_menos_A_pp"], 80 / 3)
        self.assertEqual(sum(e["peso"] for e in d["pesos_estratos"]), 1)

    def test_congela_a_ficha_integral_sem_perder_o_primeiro_dia(self):
        c = self.corte(self.fixture(), inicio=T0 + timedelta(days=7))
        congelado = c["decisoes"][0]
        original = deepcopy(self.ficha)
        self.ficha["bracos"]["B"]["canais"]["pessoal"]["literal"] = "alterada após o corte"
        self.ficha["fim_previsto"] = (PRAZO - H).isoformat()
        self.assertEqual(congelado["ficha"], original)
        self.assertEqual(congelado["hash_revisao"], EXP._versao(original))
        self.assertEqual(congelado["hash_ficha"], hashlib.sha256(EXP._serializar(original)).hexdigest())
        self.assertEqual(c["agregado"]["total"]["alocados"], 60)
        self.assertEqual(congelado["decisao"], "promover")

    def test_cli_emite_corte_anonimizado(self):
        with tempfile.TemporaryDirectory() as p:
            p = Path(p)
            linhas = self.fixture()
            arquivos = dict(trafego=linhas, sdr=[], evidencias=self.revisoes())
            registro = p / "registro.json"
            registro.write_text(json.dumps(dict(experimentos=[self.ficha])), encoding="utf-8")
            args = ["experimentos_medicao.py", "--decidir", "--registro", str(registro),
                    "--t0", T0.isoformat(), "--fim", CORTE.isoformat()]
            for nome, extrato in arquivos.items():
                destino = p / f"{nome}.jsonl"
                destino.write_text("".join(json.dumps(m) + "\n" for m in extrato), encoding="utf-8")
                args.extend(["--" + nome, str(destino)])
            saida = io.StringIO()
            with patch("sys.argv", args), redirect_stdout(saida):
                M.main()
        self.assertEqual(json.loads(saida.getvalue())["decisoes"][0]["decisao"], "promover")
        self.assertNotIn(linhas[0]["pessoa_id"], saida.getvalue())

    def test_carga_10x_simultanea_e_replay_do_corte(self):
        with tempfile.TemporaryDirectory() as p:
            banco = Path(p) / "atribuicoes.sqlite3"

            def alocar(n):
                return EXP.atribuir(self.fichas, "ABR-01", f"fixture-{n}", canal_entrada="pessoal",
                                    canal="pessoal", voz=EXP.CANAIS["pessoal"], origem="anuncio-fixture",
                                    relacao="lead_anuncio", oportunidade=f"oportunidade-{n}", ciclo_em=T0.timestamp(),
                                    agora=T0, banco=banco)

            entradas = list(range(600))
            with ThreadPoolExecutor(max_workers=12) as pool:
                a = list(pool.map(alocar, entradas + entradas[::-1]))
        self.assertEqual(a[:600], a[600:][::-1])
        self.assertEqual(len({m["evento_id"] for m in a}), 600)
        grupos = {b: [m for m in a[:600] if m["variante_id"] == b] for b in D.BRACOS}
        linhas = [linha for b, n in (("A", 100), ("B", 200))
                  for i, m in enumerate(grupos[b]) for linha in self.trilha(m, i, n)]
        c = self.corte(linhas)
        self.assertEqual(c, self.corte(linhas + linhas[::-1]))
        self.assertEqual(c["decisoes"][0]["favorece"], "B")
        self.assertEqual([g["atribuicao"]["fracao"] for g in c["agregado"]["grupos"]], ["100/300", "200/300"])
        print("038-S4: 600 atribuições concorrentes, 100/300 contra 200/300, zero troca de braço ou dupla contagem")


class DecisaoNoAtendente(S3.S2.LivroAtendente):
    def test_interrupcao_ameaca_o_corte_ate_conciliar(self):
        agregar = M.agregar
        decisoes = []

        def observar(livros, fichas, t0, fim, **kw):
            if "janelas_entrada" not in kw:
                corte = D.fechar_corte(livros, fichas, t0, fim)
                decisoes.append(next(d for d in corte["decisoes"] if d["experimento_id"] == "ABR-01"))
            return agregar(livros, fichas, t0, fim, **kw)

        with patch.object(M, "agregar", side_effect=observar):
            S3.AgregadorNoAtendente.test_120_entradas_simultaneas_com_aceite_sem_recibo_e_paradas(self)
        self.assertEqual([d["decisao"] for d in decisoes], ["aguardar_conciliacao", "acumular"])


if __name__ == "__main__":
    unittest.main()
