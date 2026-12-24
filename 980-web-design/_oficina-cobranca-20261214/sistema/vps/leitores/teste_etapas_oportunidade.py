"""Oportunidade e funil sem as duas etapas retiradas (etapas_oportunidade.py), contra um Twenty sintético; e o Ligar
criando em «Entender o pedido». Nenhum dado real: ids e nomes fictícios."""
import copy
import json
import os
import re
import tempfile
from unittest import TestCase, main
from unittest.mock import Mock

from crm_twenty import MAPA, RETIRADAS
from etapas_oportunidade import desfazer, executar, ler, plano, vazio
from ligar_twenty import Twenty

DOZE = list(MAPA)       # a ordem do select de hoje no CRM da Qxfaby


class TwentyFalso:
    """Metadados (objeto e campo stage) e dados (cartões) em memória. recusa_com_cartao: o Twenty recusa tirar opção
    que ainda tem cartão (a hipótese mais dura sobre a API)."""

    def __init__(self, recusa_com_cartao=True):
        self.obj = {"id": "obj", "nameSingular": "opportunity", "labelSingular": "Orçamento", "labelPlural": "Orçamentos"}
        self.stage = {"id": "f-stage", "name": "stage", "type": "SELECT", "isActive": True, "defaultValue": "'NOVO_CONTATO'",
                      "options": [{"id": f"op-{i}", "value": v, "label": v.title(), "color": "gray", "position": i}
                                  for i, v in enumerate(DOZE)]}
        self.cartoes = {f"c{i}": {"id": f"c{i}", "name": f"Cartão {i}", "stage": e}
                        for i, e in enumerate(["NOVO_CONTATO", "MONTANDO_ORCAMENTO", "MONTANDO_ORCAMENTO",
                                               "FATURA_PAGAMENTO", "PEDIDO_FECHADO", "NEGOCIACAO", "ENTREGUE"])}
        self.recusa_com_cartao = recusa_com_cartao
        self.mutacoes = []
        self.ao_mover = None          # gancho: simula alguém pondo um cartão numa etapa retirada no meio da rodada

    # /metadata
    def meta(self, query, variables=None):
        v = variables or {}
        if query.startswith("{objects"):
            campos = [{"id": "f-name", "name": "name", "type": "TEXT", "options": None, "defaultValue": None, "isActive": True},
                      copy.deepcopy(self.stage)]
            obj = dict(copy.deepcopy(self.obj), fields={"pageInfo": {"hasNextPage": False},
                                                        "edges": [{"node": c} for c in campos]})
            return {"objects": {"edges": [{"node": {"id": "outro", "nameSingular": "company"}}, {"node": obj}]}}
        self.mutacoes.append(query)
        if "updateOneField(input:" in query:
            assert v["i"]["id"] == self.stage["id"] and set(v["i"]) == {"id", "update"}
            novos = v["i"]["update"].get("options")
            if novos is not None:
                tirados = {o["value"] for o in self.stage["options"]} - {o["value"] for o in novos}
                if self.recusa_com_cartao and any(c["stage"] in tirados for c in self.cartoes.values()):
                    raise RuntimeError("Twenty recusou: opção em uso")
                for c in self.cartoes.values():          # o que o Twenty faria com cartão em opção tirada
                    if c["stage"] in tirados:
                        c["stage"] = None
            self.stage.update(copy.deepcopy(v["i"]["update"]))
            return {"updateOneField": {"id": self.stage["id"]}}
        if "updateOneObject(input:" in query:
            assert v["i"]["id"] == "obj" and set(v["i"]["update"]) <= {"labelSingular", "labelPlural"}
            self.obj.update(v["i"]["update"])
            return {"updateOneObject": {"id": "obj"}}
        raise AssertionError(query)

    # /graphql
    def dados(self, query, variables=None):
        v = variables or {}
        if query.startswith("query"):
            todos = sorted(self.cartoes.values(), key=lambda c: c["id"])
            inicio = int(v.get("c") or 0)
            pagina = todos[inicio:inicio + 3]              # páginas pequenas: exercita a paginação
            fim = inicio + len(pagina)
            return {"opportunities": {"edges": [{"node": dict(c)} for c in pagina],
                                      "pageInfo": {"hasNextPage": fim < len(todos), "endCursor": str(fim)}}}
        de, para = re.search(r"stage:\{eq:([A-Z_]+)\}\},data:\{stage:([A-Z_]+)\}", query).groups()
        assert "updateOpportunities(filter:{id:{eq:$id}," in query
        self.mutacoes.append(query)
        if para not in {o["value"] for o in self.stage["options"]}:
            raise RuntimeError("Twenty recusou: etapa inexistente")
        c = self.cartoes.get(v["id"])
        if not c or c["stage"] != de:
            return {"r": []}
        c["stage"] = para
        if self.ao_mover:
            self.ao_mover(self)
        return {"r": [{"id": c["id"], "stage": para}]}

    def etapas(self):
        return [o["value"] for o in self.stage["options"]]

    def onde(self):
        return {k: c["stage"] for k, c in self.cartoes.items()}


def carregar(arq):
    with open(arq, encoding="utf-8") as f:
        return json.load(f)


def rodar(tw, modo, destino=None):
    return executar(tw.meta, tw.dados, modo, destino)


class Etapas(TestCase):
    def test_conferir_nao_muda_nada_e_mostra_o_plano(self):
        tw = TwentyFalso()
        antes = (copy.deepcopy(tw.stage), copy.deepcopy(tw.obj), tw.onde())
        p = rodar(tw, "conferir")
        self.assertEqual(tw.mutacoes, [])
        self.assertEqual((tw.stage, tw.obj, tw.onde()), antes)
        self.assertEqual(sorted((m["id"], m["de"], m["para"]) for m in p["mover"]),
                         [("c1", "MONTANDO_ORCAMENTO", "ENTENDER_PEDIDO"), ("c2", "MONTANDO_ORCAMENTO", "ENTENDER_PEDIDO"),
                          ("c3", "FATURA_PAGAMENTO", "PEDIDO_FECHADO")])
        self.assertEqual(p["rotulos"], {"labelSingular": "Oportunidade", "labelPlural": "Oportunidades"})
        self.assertEqual([o["value"] for o in p["opcoes"]], [e for e in DOZE if e not in RETIRADAS])

    def test_aplicar_move_primeiro_tira_depois_e_troca_o_rotulo(self):
        tw = TwentyFalso(recusa_com_cartao=True)
        antes = tw.onde()
        with tempfile.TemporaryDirectory() as d:
            arq = os.path.join(d, "sub", "c.json")
            rodar(tw, "aplicar", arq)
            guardado = carregar(arq)
        self.assertEqual(tw.etapas(), [e for e in DOZE if e not in RETIRADAS])
        self.assertEqual([o["position"] for o in tw.stage["options"]], list(range(10)))
        self.assertEqual((tw.obj["labelSingular"], tw.obj["labelPlural"]), ("Oportunidade", "Oportunidades"))
        depois = tw.onde()
        self.assertEqual(len(depois), len(antes))                         # nenhum cartão se perde
        for k, e in antes.items():
            self.assertEqual(depois[k], RETIRADAS.get(e, e))
            self.assertEqual(MAPA[depois[k]], MAPA[e])                    # o espelho no banco não muda de estágio
        # ordem: todas as mudanças de cartão antes da primeira de metadado
        tipos = ["cartao" if "updateOpportunities" in q else "meta" for q in tw.mutacoes]
        self.assertEqual(tipos, ["cartao"] * 3 + ["meta"] * 2)
        self.assertEqual(guardado["stage"]["options"][2]["value"], "MONTANDO_ORCAMENTO")
        self.assertEqual(guardado["objeto"]["labelPlural"], "Orçamentos")
        self.assertEqual(sorted(m["id"] for m in guardado["movidos"]), ["c1", "c2", "c3"])
        self.assertTrue(vazio(plano(*ler(tw.meta, tw.dados))))

    def test_segunda_aplicacao_nao_muda_nada(self):
        tw = TwentyFalso()
        rodar(tw, "aplicar")
        n = len(tw.mutacoes)
        with tempfile.TemporaryDirectory() as d:
            arq = os.path.join(d, "c.json")
            self.assertTrue(vazio(rodar(tw, "aplicar", arq)))
            self.assertFalse(os.path.exists(arq))                         # sem mudança, nem cópia
        self.assertEqual(len(tw.mutacoes), n)

    def test_desfazer_restaura_etapas_rotulo_e_cartoes(self):
        tw = TwentyFalso()
        antes = (copy.deepcopy(tw.stage), copy.deepcopy(tw.obj), tw.onde())
        with tempfile.TemporaryDirectory() as d:
            arq = os.path.join(d, "c.json")
            rodar(tw, "aplicar", arq)
            guardado = carregar(arq)
        tw.cartoes["c2"]["stage"] = "ORCAMENTO_ENVIADO"                  # a vendedora andou com um cartão depois
        self.assertEqual(desfazer(tw.meta, tw.dados, guardado), 2)
        self.assertEqual((tw.stage, tw.obj), antes[:2])
        self.assertEqual(tw.onde(), dict(antes[2], c2="ORCAMENTO_ENVIADO"))   # o que andou fica onde está
        n = len(tw.mutacoes)
        self.assertEqual(desfazer(tw.meta, tw.dados, guardado), 0)         # desfazer de novo: só os filtros, nada muda
        self.assertEqual((tw.stage, tw.obj), antes[:2])
        self.assertFalse([q for q in tw.mutacoes[n:] if "updateOne" in q])

    def test_cartao_que_cai_em_etapa_retirada_durante_a_rodada_tambem_vai(self):
        tw = TwentyFalso()

        def gravador_antigo(t):
            t.ao_mover = None
            t.cartoes["c9"] = {"id": "c9", "name": "Do Ligar antigo", "stage": "MONTANDO_ORCAMENTO"}
        tw.ao_mover = gravador_antigo
        with tempfile.TemporaryDirectory() as d:
            arq = os.path.join(d, "c.json")
            rodar(tw, "aplicar", arq)
            guardado = carregar(arq)
        self.assertEqual(tw.cartoes["c9"]["stage"], "ENTENDER_PEDIDO")
        self.assertIn("c9", [m["id"] for m in guardado["movidos"]])
        self.assertNotIn("MONTANDO_ORCAMENTO", tw.etapas())

    def test_padrao_na_etapa_retirada_muda_junto(self):
        tw = TwentyFalso()
        tw.stage["defaultValue"] = "'MONTANDO_ORCAMENTO'"
        rodar(tw, "aplicar")
        self.assertEqual(tw.stage["defaultValue"], "'ENTENDER_PEDIDO'")

    def test_sem_etapa_de_destino_para_sem_mexer(self):
        tw = TwentyFalso()
        tw.stage["options"] = [o for o in tw.stage["options"] if o["value"] != "PEDIDO_FECHADO"]
        with self.assertRaisesRegex(RuntimeError, "PEDIDO_FECHADO"):
            rodar(tw, "aplicar")
        self.assertEqual(tw.mutacoes, [])


class LigarCriaEmEntenderPedido(TestCase):
    def etapa(self, valores):
        crm = Twenty.__new__(Twenty)
        crm.graphql = Mock(side_effect=[{"__type": {"fields": [{"name": "stage", "type": {"name": "OpportunityStageEnum"}}]}},
                                        {"__type": {"enumValues": [{"name": x} for x in valores]}}])
        return crm.etapa()

    def test_antes_e_depois_de_aplicar(self):
        tw = TwentyFalso()
        self.assertEqual(self.etapa(tw.etapas()), "ENTENDER_PEDIDO")
        rodar(tw, "aplicar")
        self.assertEqual(self.etapa(tw.etapas()), "ENTENDER_PEDIDO")

    def test_nunca_cria_em_etapa_retirada(self):
        self.assertEqual(self.etapa(["MONTANDO_ORCAMENTO", "FATURA_PAGAMENTO", "ORCAMENTO_ENVIADO"]), "ORCAMENTO_ENVIADO")


if __name__ == "__main__":
    main()
