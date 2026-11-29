from datetime import datetime, timedelta, timezone
import io
from pathlib import Path
import tempfile
import unittest
from leitores_manual_servico import HEADER, esperado, ler, servido, versao_da_imagem
from vigia_rotinas import catalogo, janelas

JANELA = datetime(2026, 11, 26, 15, tzinfo=timezone.utc)
AGORA = JANELA + timedelta(minutes=4)


class Manual(unittest.TestCase):
    def test_esperado_e_servido_tem_versao_dos_insumos(self):
        dados = b"versao atual"
        versao = "f" * 64
        class Resposta(io.BytesIO):
            status = 200

            def getheader(self, nome):
                return {"Content-Length": str(len(dados)), HEADER: versao}.get(nome)

        class Conexao:
            def request(self, metodo, caminho, headers):
                if (metodo, caminho) != ("GET", "/manual/index.html"):
                    raise AssertionError("rota errada")

            def getresponse(self):
                return Resposta(dados)

            def close(self):
                pass

        class Http:
            def __init__(self, origem, headers):
                self.host, self.port, self.base = "site.example", None, headers

            def connection(self, *a, **k):
                return Conexao()

        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            for nome in ("compose.yml", "Dockerfile"):
                (pasta / nome).write_bytes(dados)
            sha = esperado(pasta, ["Dockerfile", "compose.yml"])
            versao = sha
            (pasta / "Dockerfile").write_bytes(b"alterado")
            self.assertNotEqual(esperado(pasta, ["Dockerfile", "compose.yml"]), sha)
        do_host = servido("https://site.example/manual/index.html", transporte=Http)
        self.assertEqual(do_host, sha)
        fonte, = ler("origem", "manual", sha, JANELA, AGORA)
        destino, = ler("destino", "manual", do_host, JANELA, AGORA)
        self.assertEqual((fonte["id"], fonte["versao"]), (destino["id"], destino["versao"]))

    def test_imagem_sem_label_nao_prova_rebuild(self):
        with self.assertRaisesRegex(ValueError, "sem prova"):
            versao_da_imagem("painel", executar=lambda *args: "sha256:" + "f" * 64 if args[1] == "container" else "")

    def test_agenda_semanal_confirmada(self):
        rows = catalogo(Path(__file__).with_name("rotinas.tsv"))
        linha = next(r for r in rows if r["id"] == "manual-painel-rebuild")
        quarta = datetime(2026, 11, 25).date()
        domingo = datetime(2026, 11, 29).date()
        self.assertEqual(list(janelas(linha, quarta)), [])
        marco, = janelas(linha, domingo)
        self.assertEqual(marco.astimezone(timezone.utc).isoformat(), "2026-11-29T08:30:00+00:00")


if __name__ == "__main__":
    unittest.main()
