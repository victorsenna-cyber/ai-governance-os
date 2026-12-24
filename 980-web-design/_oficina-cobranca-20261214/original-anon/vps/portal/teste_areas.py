"""Matriz das novas telas e contrato entre o menu e o forward_auth. Dados sintéticos."""
import unittest
from unittest.mock import patch
import portal


def perfil(nivel, *setores):
    return dict(nivel=nivel, setores=list(setores), email="", nome="", id="")


class Requisicao:
    exigir = portal.Porta.exigir

    def __init__(self, acesso, path, headers):
        self.perfil, self.path, self.headers = acesso, path, headers

    def acesso(self):
        return self.perfil

    def responder(self, status, dados):
        return status, dados


class Areas(unittest.TestCase):
    def chamar(self, perfil, caminho, tela=""):
        req = Requisicao(perfil, caminho, {"X-Qxfabe-Tela": tela, "X-Forwarded-Uri": "/v0.5/"})
        with patch.object(portal, "CONECTAR_LISTA", ""):
            try:
                return portal.Porta.rotear_get(req)
            except portal.Falha as erro:
                return erro.codigo, None

    def test_menu_e_entrada_direta(self):
        financeiro = {"dre","fluxo","contas","entradas","saidas","pagar","receber","conciliacao","custos","dividas","parceiros","faturado","clientes"}
        patio = {"sabado","estoque","prioridade","saida-cargas"}
        todos = set(portal.AREAS)
        self.assertEqual(len(todos), 27)
        for acesso, esperadas in [
                (perfil("dono"), todos),
                (perfil("administrador"), todos - {"executivo","relatorios","juridico"}),
                (perfil("gestao","financeiro","producao"), financeiro | patio | {"tarefas","juridico"}),
                (perfil("leitura","producao"), patio | {"tarefas"}),
                (perfil("leitura","logistica"), {"saida-cargas","frota","abastecimento","tarefas"}),
                (perfil("operador","faturamento"), {"faturado","tarefas"}),
                (perfil("leitura","vendas"), {"pedidos","clientes","catalogo","tarefas"}),
                (perfil("gestao","juridico","compras","pessoas"), {"juridico","compras","ponto","tarefas"}),
                (perfil("leitura"), {"tarefas"})]:
            with self.subTest(perfil=acesso):
                status, eu = self.chamar(acesso, "/api/eu")
                self.assertEqual(status, 200)
                self.assertEqual({a["id"] for a in eu["areas"]}, esperadas)
                for ident in todos:
                    codigo, _ = self.chamar(acesso, "/api/sessao", "/areas/" + ident)
                    self.assertEqual(codigo, 200 if ident in esperadas else 403, ident)

    def test_caminho_classificado_antes_do_arquivo(self):
        for tela in ("/area", "/area.html", "/areas/desconhecida"):
            self.assertEqual(self.chamar(perfil("dono"), "/api/sessao", tela)[0], 403)
        for tela in ("/acessos", "/acessos.html", "/conectar", "/importar", "/ligar"):
            self.assertEqual(self.chamar(perfil("leitura","producao"), "/api/sessao", tela)[0], 403)
            self.assertEqual(self.chamar(perfil("nenhum"), "/api/sessao", tela)[0], 401)
        self.assertEqual(self.chamar(perfil("dono"), "/api/sessao", "/acessos")[0], 200)


if __name__ == "__main__":
    unittest.main()
