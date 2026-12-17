"""Quadro com menos campos e Valor em real, contra um CRM sintético no formato dos metadados do Twenty."""
import copy
import json
import os
import tempfile
from unittest import TestCase, main

from crm_twenty import CAMPOS_VENDA
from twenty_quadro import CARTAO, MOEDA_BRL, desfazer, executar, plano, ler

NOMES = ["name", "amount", "createdBy", "closeDate", "company", "pointOfContact", "produtos", "prazoEntrega",
         "proximoContato", "frete", "comoPaga"]


class CRMFalso:
    """O estado de 30/11 em miniatura: Valor sem moeda padrão, «Por etapa» com 6 campos, um quadro duplicado com todos."""

    def __init__(self, com_vendas=False):
        nomes = NOMES + ([n for n, _, _ in CAMPOS_VENDA.values()] if com_vendas else [])
        self.campos = {n: {"id": "f-" + n, "name": n, "type": "CURRENCY" if n in ("amount", "frete") else "TEXT",
                           "defaultValue": MOEDA_BRL if n == "frete" else None, "isActive": True} for n in nomes}
        self.visoes = [
            {"id": "por-etapa", "name": "Por etapa", "type": "KANBAN",
             "viewFields": [self.vf("pe", n, i) for i, n in enumerate(["name", "amount", "createdBy", "closeDate", "company", "pointOfContact"])]},
            {"id": "dup", "name": "Todos os orçamentos", "type": "KANBAN",
             "viewFields": [self.vf("du", n, i) for i, n in enumerate(nomes)]},
            {"id": "tabela", "name": "Todos os orçamentos", "type": "TABLE",
             "viewFields": [self.vf("ta", n, i) for i, n in enumerate(nomes)]},
        ]
        self.mutacoes = 0

    @staticmethod
    def vf(prefixo, nome, pos):
        return {"id": f"{prefixo}-{nome}", "fieldMetadataId": "f-" + nome, "isVisible": True, "position": pos}

    def __call__(self, query, variables=None):
        v = variables or {}
        if query.startswith("{objects"):
            obj = {"id": "obj", "nameSingular": "opportunity", "labelIdentifierFieldMetadataId": "f-name",
                   "fields": {"pageInfo": {"hasNextPage": False}, "edges": [{"node": copy.deepcopy(c)} for c in self.campos.values()]}}
            return {"objects": {"edges": [{"node": obj}]}}
        if query.startswith("query"):
            return {"getViews": copy.deepcopy(self.visoes)}
        self.mutacoes += 1
        if "updateOneField" in query:
            campo = next(c for c in self.campos.values() if c["id"] == v["i"]["id"])
            campo.update(v["i"]["update"])
        elif "createViewField" in query:
            visao = next(x for x in self.visoes if x["id"] == v["i"]["viewId"])
            visao["viewFields"].append({"id": "novo-" + v["i"]["fieldMetadataId"] + visao["id"], **{k: v["i"][k] for k in ("fieldMetadataId", "isVisible", "position")}})
        else:
            assert "updateViewField(input:" in query and set(v["i"]) == {"id", "update"}, query
            f = next(f for x in self.visoes for f in x["viewFields"] if f["id"] == v["i"]["id"])
            f.update(v["i"]["update"])
        return {}

    def cartao(self, visao):
        x = next(x for x in self.visoes if x["id"] == visao)
        return [f["fieldMetadataId"][2:] for f in sorted(x["viewFields"], key=lambda f: f["position"]) if f["isVisible"]]


class Quadro(TestCase):
    def test_seco_nao_muda_nada(self):
        crm = CRMFalso()
        ops = executar(crm, "seco")
        self.assertTrue(ops)
        self.assertEqual(crm.mutacoes, 0)

    def test_aplica_moeda_e_cartao_em_todo_quadro_e_nao_mexe_na_tabela(self):
        crm = CRMFalso()
        tabela_antes = copy.deepcopy(crm.visoes[2])
        with tempfile.TemporaryDirectory() as d:
            executar(crm, "aplicar", os.path.join(d, "c.json"))
        self.assertEqual(crm.campos["amount"]["defaultValue"], MOEDA_BRL)
        esperado = ["name", *CARTAO]
        self.assertEqual(crm.cartao("por-etapa"), esperado)
        self.assertEqual(crm.cartao("dup"), esperado)
        self.assertEqual(crm.visoes[2], tabela_antes)
        self.assertEqual(plano(*ler(crm)), [])

    def test_segunda_passada_nao_muda_nada(self):
        crm = CRMFalso()
        executar(crm, "aplicar")
        n = crm.mutacoes
        self.assertEqual(executar(crm, "aplicar"), [])
        self.assertEqual(crm.mutacoes, n)

    def test_campos_da_venda_entram_no_cartao_quando_existem(self):
        crm = CRMFalso(com_vendas=True)
        executar(crm, "aplicar")
        self.assertEqual(crm.cartao("por-etapa"), ["name", *CARTAO, *(n for n, _, _ in CAMPOS_VENDA.values())])

    def test_desfazer_volta_o_estado_guardado(self):
        crm = CRMFalso()
        antes = (copy.deepcopy(crm.campos["amount"]["defaultValue"]), crm.cartao("por-etapa"), crm.cartao("dup"))
        with tempfile.TemporaryDirectory() as d:
            arq = os.path.join(d, "c.json")
            executar(crm, "aplicar", arq)
            desfazer(crm, json.load(open(arq, encoding="utf-8")))
        self.assertEqual((crm.campos["amount"]["defaultValue"], crm.cartao("por-etapa"), crm.cartao("dup")), antes)

    def test_campo_do_cartao_ausente_para_sem_mexer(self):
        crm = CRMFalso()
        del crm.campos["prazoEntrega"]
        with self.assertRaisesRegex(RuntimeError, "prazoEntrega"):
            executar(crm, "aplicar")
        self.assertEqual(crm.mutacoes, 0)


if __name__ == "__main__":
    main()
