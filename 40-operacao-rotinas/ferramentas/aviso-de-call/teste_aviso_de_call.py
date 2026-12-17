"""Calendários, folhas, relógio e saída totalmente sintéticos."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import aviso_de_call as app


DIA = "2026-12-10"
CLI = Path(__file__).with_name("aviso_de_call.py")


def ve(uid, inicio, *props):
    return ["BEGIN:VEVENT", f"UID:{uid}", inicio, *props, "END:VEVENT"]


def com_link(uid, inicio):
    return ve(uid, inicio, f"SUMMARY:Call {uid}", "CONFERENCE;VALUE=URI:https://meet.example.test/sala")


class TesteAviso(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.ical = self.raiz / "agenda.ics"
        self.estado = self.raiz / "estado.json"
        self.saida = self.raiz / "saida.json"
        self.folhas = self.raiz / "folhas.json"

    def escrever(self, *eventos):
        linhas = ["BEGIN:VCALENDAR", "VERSION:2.0"]
        for evento in eventos:
            linhas.extend(evento)
        linhas.append("END:VCALENDAR")
        self.ical.write_bytes(("\r\n".join(linhas) + "\r\n").encode("utf-8"))

    def rodar(self, hora, *, dia=DIA, folhas=None):
        instante = app.instante(dia + "T" + hora)
        return app.rodada(self.ical, self.estado, self.saida, folhas, instante)

    def avisos(self):
        return json.loads(self.saida.read_text(encoding="utf-8"))["avisos"]

    def executar_cli(self, *opcoes, estado=None):
        return subprocess.run([
            sys.executable, "-B", "-X", "utf8", str(CLI), "--ical", str(self.ical),
            "--estado", str(estado or self.estado), "--saida", str(self.saida),
            "--agora", f"{DIA}T10:00:00-03:00", *opcoes,
        ], capture_output=True, text=True, encoding="utf-8", check=False)

    def test_cli_35_min_com_folha_e_repeticao_idempotente(self):
        self.escrever(ve(
            "com-folha", "DTSTART:20261210T133500Z", "SUMMARY:Conversa de teste",
            "ATTENDEE;CN=Pessoa Fictícia:mailto:fixture@example.com",
            r"DESCRIPTION:Objetivo\; combinado\nSenha: sala-sintetica",
            "URL:https://meet.google.com/aaa-bbbb-ccc",
        ))
        pdf = self.raiz / "folha sintética.pdf"
        pdf.write_bytes(b"%PDF-1.4\n% fixture\n")
        self.folhas.write_text(json.dumps({"com-folha": pdf.name}), encoding="utf-8")
        p = self.executar_cli("--folhas", str(self.folhas))
        self.assertEqual((p.returncode, json.loads(p.stdout)), (0, {"leitura": "ok", "novos": 1}))
        aviso, = self.avisos()
        self.assertEqual((aviso["tipo"], aviso["inicio"], aviso["folha_pdf"], aviso["marcador_folha"]),
                         ("call", f"{DIA}T10:35:00-03:00", str(pdf), None))
        self.assertEqual(aviso["objetivo"], "Objetivo; combinado")
        self.assertEqual(aviso["senha_sala"], "sala-sintetica")
        self.assertEqual(aviso["convidados"], ["Pessoa Fictícia"])
        antes = self.saida.read_bytes()
        p = self.executar_cli("--folhas", str(self.folhas))
        self.assertEqual((p.returncode, json.loads(p.stdout)), (0, {"leitura": "ok", "novos": 0}))
        self.assertEqual(self.saida.read_bytes(), antes)
        self.assertNotIn(b"@example.com", antes)

    def test_janela_inclusiva_e_saida_sem_folha(self):
        self.escrever(
            com_link("35", "DTSTART:20261210T103500"),
            com_link("30", "DTSTART:20261210T103000"),
            com_link("fora-cedo", "DTSTART:20261210T103501"),
            com_link("fora-tarde", "DTSTART:20261210T102959"),
        )
        self.folhas.write_text('{"35":"inexistente.pdf","30":"inexistente.txt"}', encoding="utf-8")
        self.assertEqual(self.rodar("10:00:00-03:00", folhas=self.folhas)["novos"], 2)
        self.assertEqual([a["identificador"] for a in self.avisos()], ["30", "35"])
        self.assertTrue(all(a["marcador_folha"] == "sem folha" and a["folha_pdf"] is None for a in self.avisos()))
        self.assertEqual(self.rodar("10:00:00-03:00", folhas=self.folhas)["novos"], 0)

    def test_resumo_as_sete_dia_local_so_com_calls(self):
        self.escrever(
            com_link("no-dia", "DTSTART:20261211T023000Z"),
            com_link("outro-dia", "DTSTART:20261211T031000Z"),
            com_link("dia-inteiro", "DTSTART;VALUE=DATE:20261210"),
            ve("sem-criterio", "DTSTART:20261210T112000", "URL:https://docs.example.test/notas"),
            ve("convidado", "DTSTART;TZID=America/Sao_Paulo:20261210T113000",
               'ATTENDEE;CN="Teste: Pessoa; Equipe":mailto:falso@example.com',
               "SUMMARY:Ca", " ll por convite", "DESCRIPTION:Alinhar próximos passos"),
        )
        self.assertEqual(self.rodar("09:59:59Z")["novos"], 0)
        self.assertEqual(self.rodar("10:00:00Z")["novos"], 1)
        self.assertEqual(self.rodar("10:04:59Z")["novos"], 0)
        aviso, = self.avisos()
        self.assertEqual((aviso["tipo"], aviso["data"], aviso["mensagem"]), ("resumo", DIA, "Calls de hoje"))
        self.assertEqual([c["identificador"] for c in aviso["calls"]], ["convidado", "no-dia"])
        self.assertEqual(aviso["calls"][0]["nome"], "Call por convite")
        self.assertEqual(aviso["calls"][0]["convidados"], ["Teste: Pessoa; Equipe"])
        self.assertEqual(aviso["calls"][0]["objetivo"], "Alinhar próximos passos")

    def test_resumo_ausente_sem_call_ou_depois_da_janela(self):
        self.escrever(com_link("dia-inteiro", "DTSTART;VALUE=DATE:20261210"))
        self.assertEqual(self.rodar("07:00:00-03:00")["novos"], 0)
        self.escrever(com_link("passou", "DTSTART:20261210T120000"))
        self.assertEqual(self.rodar("07:05:00-03:00")["novos"], 0)

    def test_remarcacao_gera_outro_aviso_mesmo_uid(self):
        self.escrever(com_link("remarcada", "DTSTART:20261210T103500"))
        self.assertEqual(self.rodar("10:00:00-03:00")["novos"], 1)
        self.escrever(com_link("remarcada", "DTSTART:20261210T105000"))
        self.assertEqual(self.rodar("10:15:00-03:00")["novos"], 1)
        self.assertEqual(self.rodar("10:20:00-03:00")["novos"], 0)
        avisos = self.avisos()
        self.assertEqual([a["inicio"][11:16] for a in avisos], ["10:35", "10:50"])
        self.assertEqual(len({a["id"] for a in avisos}), 2)

    def test_mesmo_instante_em_outro_fuso_preserva_id(self):
        self.escrever(com_link("mesma-call", "DTSTART:20261210T133500Z"))
        self.assertEqual(self.rodar("10:00:00-03:00")["novos"], 1)
        self.escrever(com_link("mesma-call", "DTSTART;TZID=America/Sao_Paulo:20261210T103500"))
        self.assertEqual(self.rodar("10:05:00-03:00")["novos"], 0)
        self.assertEqual(len(self.avisos()), 1)

    def test_pre_aviso_atravessa_meia_noite_em_brasilia(self):
        self.escrever(com_link("madrugada", "DTSTART:20261211T001500"))
        self.assertEqual(self.rodar("23:40:00-03:00")["novos"], 1)
        self.assertEqual(self.avisos()[0]["inicio"], "2026-12-11T00:15:00-03:00")

    def test_serie_com_exdate_rdate_cancelamento_e_ocorrencia_movida(self):
        self.escrever(
            ve("serie", "DTSTART;TZID=America/Sao_Paulo:20261203T103500",
               "RRULE:FREQ=WEEKLY;COUNT=4",
               "EXDATE;TZID=America/Sao_Paulo:20261210T103500",
               "RDATE;TZID=America/Sao_Paulo:20261215T103500",
               "ATTENDEE;CN=Pessoa:mailto:pessoa@example.com", "SUMMARY:Série sintética"),
            ["BEGIN:VEVENT", "UID:serie", "RECURRENCE-ID;TZID=America/Sao_Paulo:20261217T103500",
             "STATUS:CANCELLED", "END:VEVENT"],
            ve("serie", "DTSTART;TZID=America/Sao_Paulo:20261225T113500",
               "RECURRENCE-ID;TZID=America/Sao_Paulo:20261224T103500", "SUMMARY:Call movida"),
        )
        for dia in ("2026-12-10", "2026-12-17", "2026-12-24"):
            with self.subTest(dia=dia):
                self.assertEqual(self.rodar("10:00:00-03:00", dia=dia)["novos"], 0)
        self.assertEqual(self.rodar("10:00:00-03:00", dia="2026-12-15")["novos"], 1)
        self.assertEqual(self.rodar("11:00:00-03:00", dia="2026-12-25")["novos"], 1)
        self.assertEqual([a["nome"] for a in self.avisos()], ["Série sintética", "Call movida"])
        self.assertEqual(self.avisos()[-1]["convidados"], ["Pessoa"])

    def test_serie_preserva_hora_local_depois_de_mudar_offset(self):
        self.escrever(ve("mudanca-fuso", "DTSTART;TZID=America/New_York:20260301T103500",
                         "RRULE:FREQ=WEEKLY;COUNT=2",
                         "ATTENDEE:mailto:falso@example.com"))
        self.assertEqual(self.rodar("14:00:00Z", dia="2026-03-08")["novos"], 1)
        self.assertEqual(self.avisos()[0]["inicio"], "2026-03-08T11:35:00-03:00")

    def test_falha_30_min_uma_vez_ate_recuperar(self):
        self.assertEqual(self.rodar("08:00:00-03:00"), {"leitura": "falhou", "novos": 0})
        self.ical.write_text("BEGIN:VCALENDAR\nBEGIN:VEVENT\n", encoding="utf-8")
        self.assertEqual(self.rodar("08:29:59-03:00")["novos"], 0)
        self.assertEqual(self.rodar("08:30:00-03:00")["novos"], 1)
        self.assertEqual(self.rodar("08:50:00-03:00")["novos"], 0)
        self.escrever()
        self.assertEqual(self.rodar("08:55:00-03:00"), {"leitura": "ok", "novos": 0})
        self.ical.unlink()
        self.assertEqual(self.rodar("09:00:00-03:00")["novos"], 0)
        self.assertEqual(self.rodar("09:30:00-03:00")["novos"], 1)
        avisos = self.avisos()
        self.assertEqual([a["mensagem"] for a in avisos], ["aviso de call fora do ar"] * 2)
        self.assertEqual(len({a["id"] for a in avisos}), 2)

    def test_saida_reconstruida_depois_de_interrupcao(self):
        self.escrever(com_link("recuperavel", "DTSTART:20261210T103500"))
        gravar = app.gravar_json

        def gravar_so_estado(caminho, dados):
            if caminho == self.saida:
                raise OSError("falha sintética na saída")
            gravar(caminho, dados)

        with patch.object(app, "gravar_json", side_effect=gravar_so_estado), self.assertRaises(OSError):
            self.rodar("10:00:00-03:00")
        self.assertFalse(self.saida.exists())
        self.assertEqual(self.rodar("10:06:00-03:00"), {"leitura": "ok", "novos": 0})
        self.assertEqual(len(self.avisos()), 1)

    def test_estado_invalido_ou_caminhos_iguais_preservam_arquivos(self):
        self.escrever()
        bytes_ical = self.ical.read_bytes()
        self.estado.write_text("{}", encoding="utf-8")
        self.assertEqual(self.executar_cli().returncode, 1)
        self.assertEqual(self.executar_cli(estado=self.ical).returncode, 1)
        self.assertEqual(self.estado.read_text(encoding="utf-8"), "{}")
        self.assertEqual(self.ical.read_bytes(), bytes_ical)
        self.assertFalse(self.saida.exists())

    def test_segunda_execucao_concorrente_nao_altera_estado(self):
        self.escrever(com_link("em-concorrencia", "DTSTART:20261210T103500"))
        with app.exclusao(self.estado.with_name(self.estado.name + ".lock")):
            p = self.executar_cli()
            self.assertEqual(p.returncode, 1)
            self.assertFalse(self.estado.exists())
            self.assertFalse(self.saida.exists())
        self.assertEqual(self.rodar("10:00:00-03:00")["novos"], 1)

    def test_versao_mais_recente_cancelada_nao_avisa(self):
        self.escrever(
            com_link("cancelada", "DTSTART:20261210T103500"),
            ["BEGIN:VEVENT", "UID:cancelada", "SEQUENCE:1", "STATUS:CANCELLED", "END:VEVENT"],
        )
        self.assertEqual(self.rodar("10:00:00-03:00")["novos"], 0)


if __name__ == "__main__":
    unittest.main()
