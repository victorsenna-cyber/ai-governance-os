from contextlib import redirect_stderr
from datetime import datetime, timedelta, timezone
from io import StringIO
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from leitores_fila_local import TAREFAS, card_atual, fotografia, pdfs, revisar
from vigia_rotinas import catalogo

ID = "T-2026-11-26-100"
REV = "b" * 40
CHAVE = b"q" * 32
JANELA = datetime(2026, 11, 26, 15, tzinfo=timezone.utc)
AGORA = JANELA + timedelta(seconds=80)


class FilaLocal(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)

    def test_pdf_usa_card_recorrente_vivo_e_preserva_historico_isolado(self):
        ident = "T-2026-11-12-010"
        fila = f"{TAREFAS}/fila/{ident}.md"
        entregue = f"{TAREFAS}/entregue/{ident}.md"
        cab = f"---\nid: {ident}\nrecorrencia: semanal\ntipo: entregavel\n"
        vivo = (cab + "estado: pronta\nagendada_para: 2026-12-03T05:00\npdf: gerado\n---\n").encode()
        historico = (cab + "estado: entregue\nagendada_para: 2026-11-26T05:00\npdf: pendente-local\n---\n").encode()
        with patch("leitores_fila_local.validar_revisao"), patch("leitores_fila_local.git", side_effect=[
            (entregue + "\0").encode(), historico, (fila + "\0").encode(), vivo,
            (entregue + "\0").encode(), historico,
        ]):
            atual = fotografia(self.raiz, REV, ("entregue", "fila"))
            anterior = fotografia(self.raiz, REV, ("entregue",))
        self.assertEqual(atual[ident]["agendada_para"], "2026-12-03T05:00")
        self.assertEqual(anterior[ident]["pdf"], "pendente-local")
        self.assertEqual(atual[ident]["pdf"], "gerado")
        for nome, dados in ((fila, vivo), (entregue, historico)):
            arq = self.raiz / nome
            arq.parent.mkdir(parents=True, exist_ok=True)
            arq.write_bytes(dados)
        self.assertEqual(card_atual(self.raiz, ident), atual[ident])

    def test_dois_cards_vivos_continuam_inconsistentes(self):
        dado = f"---\nid: {ID}\nrecorrencia: diaria\n---\n".encode()
        nomes = [f"{TAREFAS}/{pasta}/{ID}.md" for pasta in ("fila", "revisao")]
        with patch("leitores_fila_local.validar_revisao"), patch("leitores_fila_local.git", side_effect=[
            (nomes[0] + "\0").encode(), dado, (nomes[1] + "\0").encode(), dado,
        ]):
            with self.assertRaisesRegex(ValueError, "card repetido"):
                fotografia(self.raiz, REV, ("fila", "revisao"))

    def test_historicos_sem_vivo_usam_ultima_data_do_log(self):
        nomes = [f"{TAREFAS}/{pasta}/{ID}.md" for pasta in ("entregue", "falhou")]
        dados = [
            (f"---\r\nid: {ID}\r\nestado: entregue\r\n---\r\n"
             "## Log\r\n- 2026-11-24 16:50 · fim\r\n## Notas\r\n- 2026-11-26 16:50 · exemplo\r\n").encode(),
            (f"---\nid: {ID}\nestado: falhou\n---\n"
             "## Log\n- 2026-11-25 09:00 · fim\n- 2026-11-24 18:00 · fim\n").encode(),
        ]
        for nome, dado in zip(nomes, dados):
            arq = self.raiz / nome
            arq.parent.mkdir(parents=True, exist_ok=True)
            arq.write_bytes(dado)
        with patch("leitores_fila_local.validar_revisao"), patch("leitores_fila_local.git", side_effect=[
            (nomes[0] + "\0").encode(), dados[0], (nomes[1] + "\0").encode(), dados[1],
        ]):
            atual = fotografia(self.raiz, REV, ("entregue", "falhou"))
        self.assertEqual(atual[ID]["estado"], "falhou")
        self.assertEqual(card_atual(self.raiz, ID), atual[ID])

    def test_historicos_sem_log_usam_data_git_da_revisao(self):
        nomes = [f"{TAREFAS}/{pasta}/{ID}.md" for pasta in ("entregue", "falhou")]
        dados = [f"---\nid: {ID}\nestado: {pasta}\n---\n".encode() for pasta in ("entregue", "falhou")]
        with patch("leitores_fila_local.validar_revisao"), patch("leitores_fila_local.git", side_effect=[
            (nomes[0] + "\0").encode(), dados[0], (nomes[1] + "\0").encode(), dados[1],
            b"1764170030\n", b"1764170020\n",
        ]) as git:
            atual = fotografia(self.raiz, REV, ("entregue", "falhou"))
        self.assertEqual(atual[ID]["estado"], "entregue")
        self.assertEqual([c.args[2:] for c in git.call_args_list[-2:]], [
            ("log", "-1", "--format=%ct", REV, "--", nome) for nome in nomes
        ])

    def test_pdf_pula_conflito_fora_do_perfil_e_recusa_conflito_elegivel(self):
        nomes = [f"{TAREFAS}/{pasta}/{ID}.md" for pasta in ("fila", "revisao")]
        fora = f"---\nid: {ID}\nrecorrencia: diaria\ntipo: rotina\n---\n".encode()
        pendente = f"---\nid: {ID}\ntipo: entregavel\npdf: pendente-local\n---\n".encode()
        for dado in (fora, pendente):
            with self.subTest(elegivel=dado == pendente):
                respostas = [(nomes[0] + "\0").encode(), fora, b"", (nomes[1] + "\0").encode(),
                             dado, b"", b"", b""]
                with patch("leitores_fila_local.validar_revisao"), patch(
                        "leitores_fila_local.git", side_effect=respostas), redirect_stderr(StringIO()) as log:
                    itens = pdfs(self.raiz, REV, "origem", JANELA, AGORA, CHAVE)
                    if dado == pendente:
                        with self.assertRaisesRegex(ValueError, "card repetido"):
                            list(itens)
                    else:
                        self.assertEqual(list(itens), [])
                        self.assertIn(f"{ID} fora do perfil de PDF: conflito de cartões em fila, revisao",
                                      log.getvalue())

    def test_pdf_tolera_cabecalho_inconsistente_so_quando_card_esta_fora_do_perfil(self):
        nome = f"{TAREFAS}/fila/{ID}.md"
        for tipo in ("rotina", "entregavel"):
            with self.subTest(tipo=tipo):
                dados = (f"---\nid: {ID}\ntipo: {tipo}\npdf: pendente-local\n"
                         "estado: pronta\nestado: bloqueada\n---\n").encode()
                with (
                    patch("leitores_fila_local.validar_revisao"),
                    patch("leitores_fila_local.git", side_effect=[(nome + "\0").encode(), dados]),
                    redirect_stderr(StringIO()) as log,
                ):
                    if tipo == "entregavel":
                        with self.assertRaisesRegex(ValueError, "campo repetido"):
                            fotografia(self.raiz, REV, ("fila",), somente_pdf=True)
                    else:
                        cards = fotografia(self.raiz, REV, ("fila",), somente_pdf=True)
                        self.assertNotIn("pdf", cards[ID])
                        self.assertIn(f"{ID} fora do perfil de PDF: cabeçalho inconsistente em fila",
                                      log.getvalue())

    def test_check_diario_consta_como_substituido(self):
        linhas = catalogo(Path(__file__).with_name("rotinas.tsv"))
        self.assertEqual(next(r["modo"] for r in linhas if r["id"] == "check-diario"), "retirada")
        self.assertTrue(all(r["modo"] == "vigiar" for r in linhas if r["id"] in {"despachante", "brief-diario"}))

    def test_fotografia_le_cartao_crlf_do_git(self):
        nome = f"{TAREFAS}/fila/{ID}.md"
        cartao = f"---\r\nid: {ID}\r\nestado: pronta\r\n---\r\n# Cartão sintético\r\n"
        with patch("leitores_fila_local.validar_revisao"), patch(
                "leitores_fila_local.git", side_effect=[(nome + "\0").encode(), cartao.encode("utf-8")]):
            self.assertEqual(fotografia(self.raiz, REV, ("fila",)), {ID: {"id": ID, "estado": "pronta"}})

    def test_fotografia_aceita_campo_repetido_com_o_mesmo_valor(self):
        revisao = "T-2026-11-10-005"
        entregue = "T-2026-11-10-006"
        nome_revisao = f"{TAREFAS}/revisao/{revisao}.md"
        nome_entregue = f"{TAREFAS}/entregue/{entregue}.md"
        # Recortes dos cabeçalhos observados na main.
        blob_revisao = b"---\nid: T-2026-11-10-005\natrasado: sim\natrasado: sim\n---\n"
        blob_entregue = b"---\nid: T-2026-11-10-006\natrasado: sim\natrasado: sim\n---\n"
        with patch("leitores_fila_local.validar_revisao"), patch("leitores_fila_local.git", side_effect=[
            (nome_revisao + "\0").encode(), blob_revisao,
            (nome_entregue + "\0").encode(), blob_entregue,
        ]):
            cards = fotografia(self.raiz, REV, ("revisao", "entregue"))
        self.assertEqual(cards, {
            revisao: {"id": revisao, "atrasado": "sim"},
            entregue: {"id": entregue, "atrasado": "sim"},
        })

    def test_fotografia_recusa_campo_repetido_com_valores_diferentes(self):
        nome = f"{TAREFAS}/fila/{ID}.md"
        cartao = f"---\nid: {ID}\nestado: pronta\nestado: bloqueada\n---\n".encode()
        with patch("leitores_fila_local.validar_revisao"), patch(
                "leitores_fila_local.git", side_effect=[(nome + "\0").encode(), cartao]):
            with self.assertRaisesRegex(ValueError, "campo repetido"):
                fotografia(self.raiz, REV, ("fila",))

    def test_resultado_anterior_ao_marco_ainda_serve_na_mesma_janela(self):
        rel = self.raiz / "REVISAO.md"
        rel.write_text(f"- {ID} · N3 · aprovada · motivo sintético\n", encoding="utf-8")
        em = JANELA - timedelta(hours=1)
        os.utime(rel, (em.timestamp(), em.timestamp()))
        with patch("leitores_fila_local.fotografia", return_value={ID: {"tipo": "consulta"}}):
            atual, = revisar(self.raiz, REV, rel, "destino", JANELA, AGORA, CHAVE,
                             inicio=JANELA - timedelta(days=1))
            self.assertEqual(atual["efetivado_em"], em.isoformat())
            self.assertEqual(list(revisar(self.raiz, REV, rel, "destino", JANELA, AGORA, CHAVE, inicio=em)), [])

    def test_amostra_exclui_entregavel_e_exige_parecer_da_janela(self):
        rel = self.raiz / "REVISAO.md"
        rel.write_text(f"- {ID} · N3 · **decisão** · motivo sintético\n", encoding="utf-8")
        with patch("leitores_fila_local.fotografia", return_value={
            ID: {"tipo": "consulta"}, "T-2026-11-26-101": {"tipo": "entregavel"}
        }):
            esperado, = revisar(self.raiz, REV, rel, "origem", JANELA, AGORA, CHAVE)
            os.utime(rel, (AGORA.timestamp(), AGORA.timestamp()))
            atual, = revisar(self.raiz, REV, rel, "destino", JANELA, AGORA, CHAVE)
            self.assertEqual(atual["versao"], esperado["versao"])
            os.utime(rel, (JANELA.timestamp()-1, JANELA.timestamp()-1))
            self.assertEqual(list(revisar(self.raiz, REV, rel, "destino", JANELA, AGORA, CHAVE)), [])

    def test_pdf_prova_arquivo_e_versao_do_html(self):
        pasta = self.raiz / "peca"
        pasta.mkdir()
        html = pasta / "p.html"
        arq = pasta / "p.pdf"
        html.write_bytes(b"html")
        arq.write_bytes(b"pdf")
        os.utime(html, (JANELA.timestamp(), JANELA.timestamp()))
        os.utime(arq, (AGORA.timestamp(), AGORA.timestamp()))
        card = dict(tipo="entregavel", pdf="pendente-local", saida="peca/mensagem.md")
        args = (self.raiz, REV)
        with patch("leitores_fila_local.fotografia", return_value={ID: card}), patch(
                "leitores_fila_local.git", side_effect=[b"peca/p.html\x00", b"html",
                                                      b"peca/p.html\x00", b"peca/p.html\x00"]), patch(
                "leitores_fila_local.card_atual", return_value=dict(card, pdf="gerado")):
            esperado, = pdfs(*args, "origem", JANELA, AGORA, CHAVE)
            atual, = pdfs(*args, "destino", JANELA, AGORA, CHAVE, verificar=lambda _: True)
            self.assertEqual(atual["versao"], esperado["versao"])
            self.assertEqual(list(pdfs(*args, "destino", JANELA, AGORA, CHAVE, verificar=lambda _: False)), [])


if __name__ == "__main__":
    unittest.main()
