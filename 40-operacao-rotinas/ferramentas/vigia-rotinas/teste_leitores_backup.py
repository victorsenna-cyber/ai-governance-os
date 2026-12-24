from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

from leitores_backup import arquivo_da_vez, copia_sistema, copia_twenty, ler


class Backup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.arq = self.base / "backup-2026-11-26.gz"

    def preparar_sql(self, conteudo):
        self.arq.write_bytes(gzip.compress(conteudo))
        digest = hashlib.sha256(self.arq.read_bytes()).hexdigest()
        self.arq.with_name(self.arq.name + ".sha256").write_text(digest, encoding="ascii")

    def test_gzip_valido_sem_final_do_pg_dump_nao_atesta(self):
        sql = b"-- PostgreSQL database dump\nCREATE TABLE synthetic (id int);\n"
        self.preparar_sql(sql)
        self.assertEqual(copia_twenty(self.arq), {})
        self.preparar_sql(sql + b"-- PostgreSQL database dump complete\n")
        self.assertEqual(set(copia_twenty(self.arq)), {"sha_conferido", "copia_aberta"})
        self.arq.write_bytes(self.arq.read_bytes()[:30])
        self.assertEqual(copia_twenty(self.arq), {})

    def montar_tar(self, nome, bytes_, sha_membro):
        with tarfile.open(self.arq, "w:gz") as tar:
            membro = tarfile.TarInfo(nome)
            membro.size = len(bytes_)
            tar.addfile(membro, io.BytesIO(bytes_))
        doc = dict(dia="2026-11-26", sha256=hashlib.sha256(self.arq.read_bytes()).hexdigest(),
                   arquivos={nome: sha_membro})
        self.arq.with_name(self.arq.name + ".manifesto.json").write_text(json.dumps(doc), encoding="utf-8")

    def test_manifesto_exige_bytes_corretos_e_caminho_seguro(self):
        bytes_ = b"dump sem dados reais"
        self.montar_tar("db/dump", bytes_, hashlib.sha256(bytes_).hexdigest())
        self.assertEqual(set(copia_sistema(self.arq, "2026-11-26")), {"copia_aberta", "manifesto_conferido"})
        self.montar_tar("db/dump", bytes_, "0" * 64)
        self.assertEqual(copia_sistema(self.arq, "2026-11-26"), {})
        self.montar_tar("../fora", bytes_, hashlib.sha256(bytes_).hexdigest())
        with self.assertRaises(ValueError):
            copia_sistema(self.arq, "2026-11-26")

    def test_expectativa_independe_do_diretorio_de_backup(self):
        instante = datetime(2026, 11, 26, 6, 30, tzinfo=timezone.utc)
        linha = {"id": "twenty-backup", "fuso": "America/Cuiaba"}
        fonte, = ler(linha, "origem", instante, instante)
        self.assertEqual(fonte["devido_em"], instante.isoformat())
        self.assertEqual(list(ler(linha, "destino", instante, instante,
                                  self.base, "backup-{dia}.gz")), [])
        with self.assertRaises(ValueError):
            arquivo_da_vez(self.base, "../backup-{dia}.gz", "2026-11-26")


if __name__ == "__main__":
    unittest.main()
