"""Ensaio offline do timer com remoto Git local, publicadores fictícios e transporte de campanha simulado."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import campanha
import publicar as pub


DIA = datetime(2026, 11, 26, 14, tzinfo=timezone.utc)
SCRIPT = b"""import json, os, sys
from pathlib import Path
with Path(os.environ['SAIDA_ENSAIO']).open('a', encoding='utf8') as f:
    f.write(json.dumps([Path(__file__).name, sys.argv[1:], os.environ['GITHUB_SHA']]) + '\\n')
"""
PDF = "clientes/Conta ficticia/00 - roteiros calls/encontro/folha.pdf"
TASK = campanha.FILA + "T-teste.md"


class Timer(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.remoto = self.pasta / "remoto.git"
        self.estado = self.pasta / "estado"
        self.estado.mkdir()
        self.saida = self.pasta / "publicados"
        self.env = self.enterContext(patch.dict(os.environ, PUBLICACOES_CAMPANHA_ATIVA="0",
            ROTINA_CAMPANHA_TOKEN="ficticio", FINANCAS_SYNC_TOKEN="ficticio", FINANCAS_SUPABASE_URL="local",
            FINANCAS_SUPABASE_KEY="ficticia", SAIDA_ENSAIO=str(self.saida)))
        self.fire = self.enterContext(patch.object(campanha, "disparar", return_value=(200, "a"*64)))
        subprocess.run(["git", "init", "--bare", "--initial-branch=main", str(self.remoto)],
                       check=True, capture_output=True)
        self.n = 0
        arquivos = {str((pub.FERRAMENTAS / s).as_posix()): SCRIPT for s in (*pub.PAINEIS.values(), "agenda_pdfs.py")}
        self.sha = self.revisao(dict(arquivos, **{PDF: b"%PDF-1.4 ficticio", TASK: b"tipo: campanha\nestado: fila\n"}))
        subprocess.run(["git", "clone", "--quiet", "--no-checkout", "--single-branch", "--branch", "main",
                        str(self.remoto), str(self.estado / "fonte")], check=True, capture_output=True)

    def revisao(self, arquivos):
        self.n += 1
        cmd = f"commit refs/heads/main\ncommitter Teste <teste@example.com> {1730000000+self.n} +0000\ndata 4\nlote\n".encode()
        if self.n > 1:
            cmd += b"from refs/heads/main^0\n"
        for nome, dados in arquivos.items():
            cmd += f"M 100644 inline {nome}\ndata {len(dados)}\n".encode() + dados + b"\n"
        pub.git(self.remoto, "fast-import", "--quiet", entrada=cmd + b"\ndone\n")
        return pub.git(self.remoto, "rev-parse", "refs/heads/main").decode().strip()

    def recibo(self, nome):
        return pub.ler(self.estado / (nome + ".json"))

    def executar(self, em=DIA, rc=0):
        self.assertEqual(pub.ciclo(self.estado, em), rc)

    def test_quatro_rotas_sem_push_e_virada_do_dia(self):
        self.executar()
        self.assertEqual(self.recibo(pub.CAMPANHA)["estado"], "desligado_por_decisao")
        self.fire.assert_not_called()
        for nome in (*pub.PAINEIS, pub.AGENDA):
            self.assertEqual(self.recibo(nome)["ultimo_sucesso"]["revisao"], self.sha)
        self.executar(DIA+timedelta(minutes=5))
        self.executar(DIA+timedelta(days=1))
        linhas = [json.loads(s) for s in self.saida.read_text().splitlines()]
        self.assertEqual([(s, args) for s, args, _ in linhas], [
            ("painel-projetos.py", ["--publicar"]), ("financas-painel.py", ["--publicar"]), ("agenda_pdfs.py", []),
            ("painel-projetos.py", ["--publicar"]), ("financas-painel.py", ["--publicar"])])
        self.assertEqual(self.recibo(pub.AGENDA)["estado"], "sem_mudanca")

    def test_nova_revisao_e_falha_independente_com_retry(self):
        self.executar()
        nova = self.revisao({PDF: b"%PDF-1.4 versao2", "45-financeiro/LANCAMENTOS-EMPRESA.md": b"sintetico"})
        with patch.dict(os.environ, FINANCAS_SUPABASE_KEY=""):
            self.executar(rc=1)
        self.assertEqual(self.recibo(pub.AGENDA)["ultimo_sucesso"]["revisao"], nova)
        rec = self.recibo("financas-painel")
        self.assertEqual((rec["estado"], rec["ultimo_sucesso"]["revisao"]), ("erro", self.sha))
        self.executar()
        self.assertEqual(self.recibo("financas-painel")["ultimo_sucesso"]["revisao_anterior"], self.sha)

    def test_revisao_sem_entrada_relevante_preserva_recibo(self):
        self.executar()
        nova = self.revisao({"README.md": b"mudanca fora dos publicadores"})
        self.executar()
        for nome in (*pub.PAINEIS, pub.AGENDA):
            rec = self.recibo(nome)
            self.assertEqual((rec["estado"], rec["revisao"], rec["ultimo_sucesso"]["revisao"]),
                             ("sem_mudanca", nova, self.sha))
        self.assertEqual(len(self.saida.read_text().splitlines()), 3)

    def test_indice_parcial_ou_ponteiro_trava_antes_do_upload(self):
        self.executar()
        p = self.estado / "fonte" / PDF
        p.unlink()
        with self.assertRaisesRegex(ValueError, "incompleto"):
            pub.conferir_pdfs(self.estado / "fonte")
        self.revisao({PDF:b"version https://git-lfs.github.com/spec/v1"})
        self.executar(rc=1)
        self.assertEqual(self.recibo(pub.AGENDA)["ultimo_sucesso"]["revisao"], self.sha)

    def test_main_indisponivel_preserva_ultima_entrega(self):
        self.executar()
        with patch.object(pub, "fonte", side_effect=ValueError("fonte")):
            self.executar(rc=1)
        self.assertIsNone(self.recibo(pub.AGENDA)["revisao"])
        self.assertEqual(self.recibo(pub.AGENDA)["ultimo_sucesso"]["revisao"], self.sha)

    def armar(self):
        os.environ["PUBLICACOES_CAMPANHA_ATIVA"] = "1"
        self.executar()
        self.assertEqual(self.recibo(pub.CAMPANHA)["estado"], "marco_inicial")
        self.fire.assert_not_called()
        nova = self.revisao({campanha.FILA+"T-nova.md": b"tipo: campanha\nestado: fila\n",
                             campanha.FILA+"T-outra.md": b"tipo: rotina\nestado: fila\n"})
        return nova

    def test_campanha_somente_apos_marco_e_recibo_sem_repetir(self):
        nova = self.armar()
        self.executar()
        self.executar()
        self.fire.assert_called_once_with(["T-nova"], "ficticio")
        self.assertEqual(self.recibo(pub.CAMPANHA)["ultimo_sucesso"]["revisao"], nova)
        self.assertEqual(pub.ler(self.estado / campanha.LIVRO)["ultimo_aceite"]["http"], 200)

    def test_post_ambiguo_sobrevive_a_outra_revisao(self):
        self.armar()
        self.fire.side_effect = TimeoutError()
        self.executar(rc=1)
        self.revisao({campanha.FILA+"T-3.md": b"tipo: campanha\nestado: fila"})
        self.executar(rc=1)
        self.assertEqual(self.recibo(pub.CAMPANHA)["estado"], "aguarda_conciliacao")
        self.fire.assert_called_once()

    def test_conciliacao_aceita_so_a_operacao_pendente_e_nao_repete(self):
        nova = self.armar()
        self.fire.side_effect = TimeoutError()
        self.executar(rc=1)
        op = self.recibo(pub.CAMPANHA)["operacao"]
        with self.assertRaises(ValueError):
            campanha.conciliar(self.estado, "outro", "aceito", "d"*64, DIA.isoformat(), pub.gravar, pub.ler)
        campanha.conciliar(self.estado, op, "aceito", "d"*64, DIA.isoformat(), pub.gravar, pub.ler)
        self.executar()
        self.assertEqual(self.recibo(pub.CAMPANHA)["ultimo_sucesso"]["revisao"], nova)
        self.fire.assert_called_once()

    def test_apenas_dispatch_manual_nos_quatro_yamls(self):
        pasta = Path(__file__).resolve().parents[3] / ".github/workflows"
        for rotina in pub.ROTINAS:
            arquivo = (pasta / (rotina + ".yml")).read_text(encoding="utf-8")
            gatilhos = arquivo.split("\non:\n")[1].split("\n\n")[0]
            self.assertEqual(gatilhos.strip(), "workflow_dispatch:")
            if rotina == pub.CAMPANHA:
                self.assertNotIn("/fire", arquivo)
                self.assertNotIn("secrets.", arquivo)


if __name__ == "__main__":
    unittest.main()
