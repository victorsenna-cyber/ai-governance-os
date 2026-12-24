from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from coletar_anexos import carregar
from coletar_controles import anterior, coletar
from coletar_retencao_host import conferir
from vigia_rotinas import catalogo, comparar


def sha(texto):
    return hashlib.sha256(texto.encode()).hexdigest()


class Coleta(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.janela = datetime(2026, 11, 26, 15, 0, tzinfo=timezone.utc)
        self.agora = self.janela + timedelta(minutes=6)
        self.linha = next(r for r in catalogo(Path(__file__).with_name("rotinas.tsv"))
                          if r["id"] == "atendente")
        self.perfis = carregar(Path(__file__).with_name("perfis-coleta-lote-1.json"))["atendente"]
        self.origem = self.base / "origem.json"
        self.destino = self.base / "destino.json"
        self.evidencias = self.base / "evidencias"
        self.envelope = dict(rotina="atendente", desde=anterior(self.linha, self.janela).isoformat(),
                             janela=self.janela.isoformat(), observado_em=self.agora.isoformat(), completa=True)
        self.item = dict(id=sha("turno 1"), versao=sha("revisão 1"))
        self.escrever(self.origem, [dict(self.item, devido_em=self.janela.isoformat())])

    def escrever(self, arquivo, itens, **dados):
        doc = dict(self.envelope, lado=arquivo.stem, total=len(itens),
                   paginas=[dict(numero=1, ultima=True, itens=itens)])
        doc.update(dados)
        arquivo.write_text(json.dumps(doc), encoding="utf-8")

    def prova(self, **provas):
        return dict(self.item, provas={p: sha(v) for p, v in provas.items()},
                    efetivado_em=self.agora.isoformat())

    def rodar(self):
        return coletar(self.linha, self.perfis, self.janela, self.agora,
                       self.origem, self.destino, self.evidencias)

    def estado(self):
        return comparar(self.linha, self.janela, self.agora, self.evidencias)[0]

    def test_recibo_ou_retencao_e_sem_identificadores_na_saida(self):
        for prova in ({"recibo_de_resposta": "recibo"}, {"caso_persistido": "caso"}):
            self.escrever(self.destino, [self.prova(**prova)])
            obs = self.rodar()
            self.assertEqual(self.estado(), "ENTREGUE")
            self.assertNotIn(self.item["id"], obs.read_text("utf-8"))

    def test_falha_com_dois_lados_completos(self):
        for itens in ([], [self.prova()], [dict(self.prova(recibo_de_resposta="ok"), versao=sha("antiga"))]):
            self.escrever(self.destino, itens)
            self.rodar()
            self.assertEqual(self.estado(), "FALTOU")

    def test_truncamento_e_duplicatas_invalidam_publicacao_anterior(self):
        prova = self.prova(recibo_de_resposta="recibo")
        self.escrever(self.destino, [prova])
        self.rodar()
        for itens, dados in (([prova], {"total": 2}), ([prova, prova], {}), ([prova], {"completa": False})):
            self.escrever(self.destino, itens, **dados)
            with self.assertRaisesRegex(ValueError, "incompleta"):
                self.rodar()
            self.assertEqual(self.estado(), "SEM PROVA")

    def test_fonte_trocada_e_prova_alem_da_leitura(self):
        self.escrever(self.destino, [self.prova(recibo_de_resposta="ok")], lado="origem")
        with self.assertRaises(ValueError):
            self.rodar()
        self.escrever(self.destino, [dict(self.prova(), efetivado_em=(self.agora + timedelta(seconds=1)).isoformat())])
        with self.assertRaises(ValueError):
            self.rodar()
        self.assertEqual(self.estado(), "SEM PROVA")

    def test_sem_eventos_so_fica_verde_quando_permitido(self):
        self.escrever(self.origem, [])
        self.escrever(self.destino, [])
        self.rodar()
        self.assertEqual(self.estado(), "ENTREGUE")
        self.linha["vazio"] = "nao"
        self.rodar()
        self.assertEqual(self.estado(), "FALTOU")


class RetencaoHost(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.arq = Path(tmp.name) / "retencao.sqlite3"
        with sqlite3.connect(self.arq) as db:
            db.executescript("""
                CREATE TABLE casos (id TEXT PRIMARY KEY, doc TEXT);
                CREATE TABLE acoes (id TEXT PRIMARY KEY, caso TEXT, tipo TEXT, estado TEXT, doc TEXT);
                CREATE TABLE operacoes (id TEXT PRIMARY KEY, nome TEXT);
            """).close()
        db.close()

    def registrar(self, *, estado, historico=True, operacao=True, criado=120):
        resultado = {"operacao": "op"} if estado == "executada" else {"motivo": "alçada"}
        acao = dict(estado=estado, resultado=resultado, criado_em=criado)
        prova = [dict(acao="a", estado=estado, resultado=resultado, em=132)] if historico else []
        with sqlite3.connect(self.arq) as db:
            db.execute("INSERT OR REPLACE INTO casos VALUES (?,?)", ("c", json.dumps({"historico": prova})))
            db.execute("INSERT OR REPLACE INTO acoes VALUES (?,?,?,?,?)",
                       ("a", "c", "operacao", estado, json.dumps(acao)))
            db.execute("DELETE FROM operacoes")
            if operacao:
                db.execute("INSERT INTO operacoes VALUES (?,?)", ("a", "op"))
        db.close()

    def test_executada_precisa_de_historico_e_efeito(self):
        self.registrar(estado="executada")
        self.assertFalse(conferir(self.arq, 100, 130, 140))
        self.registrar(estado="executada", historico=False, operacao=False)
        self.assertEqual(sum(conferir(self.arq, 100, 130, 140).values()), 2)

    def test_pendente_anterior_e_recusa_com_historico(self):
        self.registrar(estado="pendente", criado=80)
        self.assertEqual(conferir(self.arq, 100, 130, 140)["ação do host pendente"], 1)
        self.registrar(estado="recusada", operacao=False)
        self.assertFalse(conferir(self.arq, 100, 130, 140))

    def test_banco_ausente_nao_e_criado_e_legado_pendente_nao_atesta(self):
        ausente = self.arq.with_name("ausente.sqlite")
        with self.assertRaises(ValueError):
            conferir(ausente, 100, 130, 140)
        self.assertFalse(ausente.exists())
        self.registrar(estado="pendente", criado=None)
        with self.assertRaises(ValueError):
            conferir(self.arq, 100, 130, 140)


if __name__ == "__main__":
    unittest.main()
