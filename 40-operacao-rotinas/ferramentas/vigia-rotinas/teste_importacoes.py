from datetime import timedelta
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import coletar_importacoes as ci
import vigia_rotinas as v


class Importacoes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.j = v.instante("2026-11-23T13:30:00-04:00")
        self.agora = self.j + timedelta(minutes=41)
        self.ev = self.base/"evidencias"
        self.reg = self.base/"registros"
        self.lei = self.base/"leituras"
        self.reg.mkdir()
        self.lei.mkdir()
        self.ident = "20261123-131717-aaaa01"
        self.sha = "f"*64
        self.texto = b"Leitura sintetica completa"
        self.rec = dict(id=self.ident,http=201,sha256=self.sha,tela="importar",exige_banco=False,
                        recebido_em=(self.j-timedelta(minutes=13)).isoformat())
        self.chec = dict(na_lista_dono=True,leitura_dono_sha256=hashlib.sha256(self.texto).hexdigest(),
                         linhas_visiveis_dono={},linhas_banco=None)
        self.r = next(r for r in v.catalogo(v.PASTA/"rotinas.tsv") if r["id"]==ci.ROTINA)

    def recibo(self, **kw):
        self.rec.update(kw)
        self.exportar("origem", desde=(self.j-timedelta(minutes=15)).isoformat(),aceitos=[self.rec])

    def exportar(self, lado, **kwargs):
        obs=dict(rotina=ci.ROTINA,janela=self.j.isoformat(),observado_em=self.j.isoformat(),completa=True)
        obs.update(kwargs)
        p=self.base/(lado+".json")
        p.write_text(json.dumps(obs),encoding="utf8")
        ci.coletar(lado,p,self.ev,self.reg,self.lei)

    def artefato(self, estado="lido", n=1):
        (self.reg/(self.ident+".json")).write_text(json.dumps(dict(id=self.ident,estado=estado,sha256=self.sha)),encoding="utf8")
        (self.lei/(self.ident+".json")).write_text(json.dumps(dict(linhas=[{}]*n)),encoding="utf8")
        (self.lei/(self.ident+".md")).write_bytes(self.texto)

    def destino(self, **kw):
        self.chec.update(kw)
        self.exportar("destino",papel="dono",checagens={self.ident:self.chec})

    def comparar(self):
        return v.comparar(self.r,self.j,self.agora,self.ev)

    def test_201_com_leitura_e_exibicao(self):
        self.recibo()
        self.artefato()
        self.destino()
        self.assertEqual(self.comparar()[0],"ENTREGUE")

    def test_201_sem_processamento_ou_sem_registro(self):
        self.recibo()
        self.destino()
        self.assertIn("sem registro",self.comparar()[1])
        for estado in ("aguardando_ia","erro","lendo","recebido"):
            self.artefato(estado=estado)
            self.destino()
            self.assertIn("processamento pendente ou falho",self.comparar()[1])

    def test_lido_zero_linhas_mesmo_aparecendo(self):
        self.recibo()
        self.artefato(n=0)
        self.destino()
        self.assertEqual(self.comparar(),("FALTOU","1 sem linha normalizada"))

    def test_linhas_locais_sem_gravacao_no_banco_ou_projecao(self):
        self.recibo(exige_banco=True,tela="financeiro")
        self.artefato()
        self.destino(linhas_banco=0,linhas_visiveis_dono={})
        e,m=self.comparar()
        self.assertEqual(e,"FALTOU")
        self.assertIn("sem linha gravada no banco",m)
        self.assertIn("sem resultado visível",m)
        self.destino(linhas_banco=None,linhas_visiveis_dono={"financeiro":1})
        self.assertIn("sem prova de gravação",self.comparar()[1])
        self.destino(linhas_banco=1)
        self.assertEqual(self.comparar()[0],"ENTREGUE")

    def test_arquivo_listado_sem_abertura_pelo_dono(self):
        self.recibo()
        self.artefato()
        for ok,sha in [(False,self.chec["leitura_dono_sha256"]),(True,None),(True,"d"*64)]:
            self.destino(na_lista_dono=ok,leitura_dono_sha256=sha)
            self.assertIn("sem resultado visível",self.comparar()[1])

    def test_hoje_e_financeiro_devem_ambos_exibir_o_resultado(self):
        self.recibo(exige_banco=True,tela="importar",telas=["importar","hoje","financeiro"])
        self.artefato()
        self.destino(linhas_banco=1,linhas_visiveis_dono={"financeiro":1})
        self.assertIn("sem resultado visível",self.comparar()[1])
        self.destino(linhas_visiveis_dono={"hoje":1,"financeiro":1})
        self.assertEqual(self.comparar()[0],"ENTREGUE")

    def test_exige_mesmo_arquivo_e_papel(self):
        self.artefato()
        self.destino()
        self.recibo(sha256="e"*64)
        self.assertIn("sem registro",self.comparar()[1])
        with self.assertRaises(ValueError):
            self.exportar("destino",papel="admin",checagens={})
        self.assertEqual(self.comparar()[0],"SEM PROVA")

    def test_recusas_de_escopo_e_recibo_incompleto(self):
        with self.assertRaises(ValueError):
            self.recibo(recebido_em=(self.j-timedelta(minutes=15)).isoformat())
        self.assertEqual(self.comparar()[0],"SEM PROVA")
        with self.assertRaises(ValueError):
            self.recibo(recebido_em=self.j.isoformat(),http=200)


if __name__ == "__main__":
    unittest.main()
