"""Marcos de revisão no host do vigia: só dentro do LEAD, com a main do recibo, primeiro marco imutável."""
import json
import subprocess
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import marcar_revisoes as MR
from resolver_revisao import BRT


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


class Marcos(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "x")
        self.sha = git(self.repo, "rev-parse", "HEAD")
        self.marcos = self.tmp / "marcos"
        self.cfg = self.tmp / "leitores.json"
        self.cfg.write_text(json.dumps({"_nota": "x", "amostra-revisao": {
            "revisoes": str(self.marcos), "origem": ["leitores_fila_local.py"], "destino": ["leitores_fila_local.py"]},
            "ordens": {"origem": ["leitores_trabalho.py"], "destino": ["leitores_trabalho.py"]}}), encoding="utf-8")
        self.janela = datetime(2026, 11, 27, 6, 0, tzinfo=BRT)
        self.recibo = self.tmp / "ultima.json"

    def gravar_recibo(self, agora):
        self.recibo.write_text(json.dumps({"main": self.sha, "em": int(agora.timestamp())}), encoding="utf-8")

    def test_fora_do_lead_nao_marca(self):
        agora = (self.janela - timedelta(hours=3)).astimezone(timezone.utc)
        self.gravar_recibo(agora)
        with patch("resolver_revisao.datetime") as d:
            d.now.return_value = agora
            feitos, falhas = MR.marcar(self.cfg, self.repo, self.recibo, agora)
        self.assertEqual((feitos, falhas), ([], []))
        self.assertFalse(self.marcos.exists())

    def test_dentro_do_lead_marca_a_main_do_recibo_e_e_idempotente(self):
        agora = (self.janela - timedelta(minutes=30)).astimezone(timezone.utc)
        self.gravar_recibo(agora)
        feitos, falhas = MR.marcar(self.cfg, self.repo, self.recibo, agora)
        self.assertEqual(falhas, [])
        self.assertEqual([(r, s) for r, _, s in feitos], [("amostra-revisao", self.sha)])
        [arq] = list(self.marcos.rglob("*.json"))
        self.assertEqual(json.loads(arq.read_text())["revisao"], self.sha)
        self.gravar_recibo(agora + timedelta(minutes=5))
        self.assertEqual(MR.marcar(self.cfg, self.repo, self.recibo, agora + timedelta(minutes=5))[1], [])

    def test_recibo_velho_vira_falha_sem_marco(self):
        agora = (self.janela - timedelta(minutes=30)).astimezone(timezone.utc)
        self.gravar_recibo(agora - timedelta(hours=1))
        feitos, falhas = MR.marcar(self.cfg, self.repo, self.recibo, agora)
        self.assertEqual(feitos, [])
        self.assertEqual(len(falhas), 1)


if __name__ == "__main__":
    unittest.main()
