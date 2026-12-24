from datetime import datetime, timedelta, timezone
from importlib.util import find_spec
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from leitores_paineis import recalcular
from leitores_publicacao import chave_pdf, pdfs_da_revisao, pdfs_publicados
from publicacoes_casa import DESLIGADO, checkout_do_publicador, ler_referencia
from vigia_rotinas import catalogo

JANELA = datetime(2026, 11, 26, 15, tzinfo=timezone.utc)
AGORA = JANELA + timedelta(minutes=1)
ATUAL = "a" * 40
ANTERIOR = "b" * 40
BASE = "c" * 40


class Publicador(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pasta = Path(tmp.name)

    def gravar(self, rotina, **kw):
        doc = dict(rotina=rotina, estado="sem_mudanca", revisao=ATUAL, revisao_anterior=ANTERIOR,
                   em=JANELA.isoformat(), ultimo_sucesso={"revisao": ANTERIOR,
                   "revisao_anterior": BASE, "em": (JANELA-timedelta(minutes=5)).isoformat()})
        doc.update(kw)
        (self.pasta / (rotina + ".json")).write_text(json.dumps(doc), encoding="utf-8")

    def test_aliases_usam_main_confirmada_mesmo_se_ultimo_sucesso_foi_anterior(self):
        self.gravar("projetos-painel")
        inicio = JANELA - timedelta(minutes=30)
        a = ler_referencia(self.pasta, "gha-projetos-painel", inicio, AGORA)
        b = ler_referencia(self.pasta, "gha-projetos-push", inicio, AGORA)
        self.assertEqual(a, b)
        self.assertEqual((a.revisao, a.ultimo_sucesso), (ATUAL, ANTERIOR))
        self.assertEqual(a.publicada(), ANTERIOR)
        self.assertIsNone(a.base_pdfs())

    def test_par_do_sucesso_permanece_disponivel_no_ciclo_sem_mudanca(self):
        self.gravar("agenda-pdfs", revisao=ANTERIOR)
        r = ler_referencia(self.pasta, "gha-agenda-pdfs", JANELA-timedelta(minutes=1), AGORA)
        self.assertEqual((r.revisao_anterior, r.base_pdfs()), (ANTERIOR, BASE))

    def test_recibo_de_erro_sem_main_nao_confirma_publicacao(self):
        self.gravar("projetos-painel", estado="erro", revisao=None)
        r = ler_referencia(self.pasta, "gha-projetos-push", JANELA-timedelta(minutes=1), AGORA)
        with self.assertRaisesRegex(ValueError, "não confirma"):
            r.publicada()

    def test_recibo_nao_pode_atestar_sucesso_futuro_ou_janela_passada(self):
        self.gravar("financas-painel")
        with self.assertRaisesRegex(ValueError, "da janela"):
            ler_referencia(self.pasta, "gha-financas-painel", JANELA, AGORA)
        self.gravar("financas-painel", ultimo_sucesso={"revisao": ATUAL, "em": AGORA.isoformat()})
        with self.assertRaisesRegex(ValueError, "posterior"):
            ler_referencia(self.pasta, "gha-financas-push", JANELA-timedelta(minutes=1), AGORA)

    def test_campanha_permanece_desligada_e_sem_evidencia_de_sucesso(self):
        self.gravar("disparo-campanha", estado=DESLIGADO, revisao=None, ultimo_sucesso=None)
        a = ler_referencia(self.pasta, "gha-disparo-campanha", JANELA-timedelta(minutes=1), AGORA)
        self.assertEqual((a.estado, a.ultimo_sucesso), (DESLIGADO, None))
        linhas = catalogo(Path(__file__).with_name("rotinas.tsv"))
        self.assertEqual(next(r["modo"] for r in linhas if r["id"] == "gha-disparo-campanha"), "desligada")

    def test_pdf_precisa_do_inventario_quando_nao_ha_revisao_anterior(self):
        nome = "clientes/sintetico/00 - roteiros calls/folha.pdf"
        with patch("leitores_publicacao.validar_revisao"), patch(
                "leitores_publicacao.git", return_value=(nome + "\0").encode()) as git:
            self.assertEqual(list(pdfs_da_revisao(self.pasta, None, ATUAL)), [nome])
        self.assertEqual(git.call_args.args[1], "ls-tree")

    def test_pdf_em_diff_vazio_ainda_exige_conferir_indice_e_bytes(self):
        self.gravar("agenda-pdfs", revisao=ANTERIOR)
        r = ler_referencia(self.pasta, "gha-agenda-pdfs", JANELA-timedelta(minutes=1), AGORA)
        nome = "clientes/sintetico/00 - roteiros calls/folha.pdf"
        chave = chave_pdf(nome)
        sha = "4" * 64
        indice = {nome: (chave, "sintetico", "", "", "folha.pdf", sha)}
        linha = dict(caminho=nome, chave=chave, conta="sintetico", data="", pasta="", nome="folha.pdf", sha=sha)
        http = Mock()
        http.get.return_value = ([linha], None)
        with patch("leitores_publicacao.indice_origem", return_value=indice), patch(
                "leitores_publicacao.pdfs_da_revisao", return_value=[]), patch(
                "leitores_publicacao.baixar_pdf", return_value="5" * 64) as baixar:
            origem = list(pdfs_publicados(self.pasta, r, None, "origem", JANELA, AGORA, b"prova"))
            destino = list(pdfs_publicados(self.pasta, r, http, "destino", JANELA, AGORA, b"prova"))
        self.assertEqual(len(origem), 2)
        self.assertEqual(http.get.call_count, 2)
        baixar.assert_called_once_with(http, chave, validar_pdf=True)
        self.assertEqual(origem[0]["versao"], destino[1]["versao"])
        self.assertNotEqual(origem[1]["versao"], destino[0]["versao"])

    def test_pdf_recusa_quando_indice_muda_durante_download(self):
        self.gravar("agenda-pdfs")
        r = ler_referencia(self.pasta, "gha-agenda-pdfs", JANELA-timedelta(minutes=1), AGORA)
        nome = "clientes/sintetico/00 - roteiros calls/folha.pdf"
        alterado = dict(caminho=nome, chave=chave_pdf(nome), conta="sintetico", data="", pasta="",
                        nome="folha.pdf", sha="6" * 64)
        remoto = Mock()
        remoto.get.side_effect = [([], None), ([alterado], None)]
        with patch("leitores_publicacao.indice_origem", return_value={}), self.assertRaisesRegex(ValueError, "mudou"):
            list(pdfs_publicados(self.pasta, r, remoto, "destino", JANELA, AGORA, b"prova"))

    def test_projetos_recalcula_com_o_executavel_do_publicador(self):
        dirpy = self.pasta / "40-operacao-rotinas/ferramentas"
        dirpy.mkdir(parents=True)
        (dirpy / "painel-projetos.py").write_text("def montar(): return {'contas': []}\n", encoding="utf-8")
        with patch("leitores_paineis.validar_revisao"), patch(
                "leitores_paineis.git", side_effect=[ATUAL.encode(), b""]):
            self.assertEqual(recalcular(self.pasta, ATUAL, "projetos"), {"contas": []})

    @unittest.skipUnless(find_spec("fcntl"), "a trava do publicador pertence ao host Linux")
    def test_leitura_protege_o_checkout_contra_avanco_simultaneo(self):
        import fcntl
        lock = self.pasta / "publicacoes.lock"
        lock.touch()
        with checkout_do_publicador(self.pasta) as fonte, lock.open("rb") as publicador:
            self.assertEqual(fonte, self.pasta / "fonte")
            with self.assertRaises(BlockingIOError):
                fcntl.flock(publicador, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with lock.open("rb") as publicador:
            fcntl.flock(publicador, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(BlockingIOError), checkout_do_publicador(self.pasta):
                self.fail("leitura coincidiu com escrita")


if __name__ == "__main__":
    unittest.main()
