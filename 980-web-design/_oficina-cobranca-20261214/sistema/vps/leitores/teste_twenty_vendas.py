"""Contrato de configuração com metadados e cartões sintéticos."""
from unittest import TestCase, main
from unittest.mock import Mock

from crm_twenty import CAMPOS_VENDA
from twenty_vendas import configurar, exibir, plano


def campos_instalados():
    return {nome: dict(dados, id=nome, isActive=True)
            for nome, dados, _ in plano({}, "instalar")}


class Configuracao(TestCase):
    def test_instalacao_cria_dois_selects_sem_default(self):
        campos = campos_instalados()
        self.assertEqual(set(campos), {"tipoClienteVenda", "origemContato"})
        for campo in campos.values():
            self.assertEqual(campo["type"], "SELECT")
            self.assertTrue(campo["isNullable"])
            self.assertNotIn("defaultValue", campo)
        self.assertEqual(list(plano(campos, "instalar")), [])

    def test_exige_preenchimento_historico_antes_de_mudar_metadados(self):
        campos = campos_instalados()

        def api(query, variables=None):
            if query.startswith("mutation"):
                entrada = variables["i"]
                campos[entrada["id"]].update(entrada["update"])
                return {}
            objeto = {"id": "objeto", "nameSingular": "opportunity",
                      "fields": {"pageInfo": {"hasNextPage": False}, "edges": [{"node": campo} for campo in campos.values()]}}
            return {"objects": {"edges": [{"node": objeto}]}}

        gql = Mock(side_effect=api)
        with self.assertRaisesRegex(RuntimeError, "histórica"):
            configurar(gql, lambda: [{"tipoClienteVenda": "CLIENTE_NOVO"}], "obrigar")
        self.assertEqual(gql.call_count, 1)

        completo = {nome: next(iter(opcoes)) for nome, _, opcoes in CAMPOS_VENDA.values()}
        configurar(gql, lambda: [completo], "obrigar")
        self.assertTrue(all(not c["isNullable"] for c in campos.values()))
        configurar(gql, Mock(side_effect=AssertionError), "opcional")
        self.assertTrue(all(c["isNullable"] for c in campos.values()))

    def test_visoes_preservam_campo_visivel_e_mostram_autoria_e_classificacao(self):
        campos = {**campos_instalados(), "createdBy": {"id": "autor", "isActive": True},
                  "owner": {"id": "responsavel", "isActive": True}}
        visoes = {"getViews": [
            {"id": "padrao", "name": "Todos os orçamentos", "type": "TABLE", "viewFields": [
                {"id": "v1", "fieldMetadataId": "autor", "isVisible": False, "position": 0},
                {"id": "v2", "fieldMetadataId": "responsavel", "isVisible": True, "position": 1},
            ]},
            {"id": "customizada", "name": "Minha visão", "type": "TABLE", "viewFields": []},
            {"id": "quadro", "name": "Por etapa", "type": "KANBAN", "viewFields": []},
        ]}
        gql = Mock(return_value=visoes)
        exibir(gql, "objeto", campos)
        alteracao, tipo, origem = (c.args[1] for c in gql.call_args_list[1:4])
        self.assertEqual(alteracao, {"i": {"id": "v1", "update": {"isVisible": True}}})
        self.assertIn("updateViewField(input:", gql.call_args_list[1].args[0])
        self.assertEqual([i["i"]["fieldMetadataId"] for i in (tipo, origem)],
                         ["tipoClienteVenda", "origemContato"])
        self.assertTrue(all(i["i"]["viewId"] == "padrao" and i["i"]["isVisible"] for i in (tipo, origem)))
        quadro = [c.args[1]["i"] for c in gql.call_args_list[4:]]
        self.assertEqual([i["fieldMetadataId"] for i in quadro],
                         ["autor", "tipoClienteVenda", "origemContato"])
        self.assertTrue(all(i["viewId"] == "quadro" for i in quadro))
        # 01/12/2026: três quadros com nome do funil (o CRM da Qxfaby desde 18/11): todos recebem, nada para
        visoes["getViews"] += [{"id": "q2", "name": "Todos os orçamentos", "type": "KANBAN", "viewFields": []},
                               {"id": "q3", "name": "Todos os orçamentos", "type": "KANBAN", "viewFields": []}]
        gql.reset_mock()
        exibir(gql, "objeto", campos)
        criados = [c.args[1]["i"] for c in gql.call_args_list[1:] if "createViewField" in c.args[0]]
        self.assertEqual({i["viewId"] for i in criados}, {"padrao", "quadro", "q2", "q3"})
        self.assertFalse(any(i["viewId"] in ("q2", "q3") and i["fieldMetadataId"] == "responsavel" for i in criados))
        visoes["getViews"] = [v for v in visoes["getViews"] if v["type"] != "KANBAN"]
        gql.reset_mock()
        with self.assertRaisesRegex(RuntimeError, "ausente"):
            exibir(gql, "objeto", campos)
        self.assertEqual(gql.call_count, 1)


if __name__ == "__main__":
    main()
