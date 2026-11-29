"""Passada do PC: as quatro fases na ordem, com os mesmos IDs, e nada sem configuração."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import vigia_pc as V


class PassadaPC(unittest.TestCase):
    def test_fases_na_ordem_com_os_mesmos_ids(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "leitores.json"
            cfg.write_text(json.dumps({"_nota": "x", "t-2026-11-09-020": {}, "t-2026-11-09-001": {}}), encoding="utf-8")
            fs = V.fases(cfg)
        self.assertEqual([Path(f[4]).name for f in fs],
                         ["marcar_revisoes.py", "rodar_leitores.py", "rodar_coletores.py", "transportar_observacao_pc.py"])
        self.assertEqual([fs[2][i + 1] for i, a in enumerate(fs[2]) if a == "--habilitar"], ["t-2026-11-09-020", "t-2026-11-09-001"])
        self.assertEqual([fs[3][i + 1] for i, a in enumerate(fs[3]) if a == "--rotina"], ["t-2026-11-09-020", "t-2026-11-09-001"])

    def test_sem_configuracao_nao_roda_nada(self):
        with tempfile.TemporaryDirectory() as d, patch.object(V, "BASE", Path(d)), \
                patch.object(V.subprocess, "run", side_effect=AssertionError("não deveria rodar")):
            self.assertEqual(V.main(), 0)


if __name__ == "__main__":
    unittest.main()
