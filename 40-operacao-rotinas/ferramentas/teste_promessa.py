from datetime import date
import unittest

import promessa as p


class T(dict):
    def __init__(self, id, pasta="fila", **k):
        super().__init__({"tipo": "entregavel", "conta": "Conta A", "destinatario": "Pessoa A", "forma": "documento",
                          "prometido_para": "2026-12-16", "fonte": "conversa, 16/12 09:14"} | k)
        self.id, self.pasta = id, pasta


HOJE = date(2026, 12, 16)


class Promessa(unittest.TestCase):
    def test_par_da_mesma_fala_vira_uma(self):
        a = T("T-516")
        b = T("T-006", destinatario="Pessoa", fonte="DESTILACAO P-EX-02 (09:14:02 'Preparo') · P-EX-03 ([09:02:28])")
        self.assertEqual([[t.id for t in g] for g in p.agrupar([a, b])], [["T-006", "T-516"]])
        b["enviado_em"] = "2026-12-16"
        self.assertEqual(p.agrupar([a, b]), [])

    def test_promessas_diferentes_nao_se_juntam(self):
        outra = [T("T-2", conta="Conta B"), T("T-3", prometido_para="2026-12-17"), T("T-4", forma="mensagem"),
                 T("T-5", fonte="conversa, 16/12 10:40")]
        self.assertEqual(len(p.agrupar([T("T-1"), *outra])), 5)
        self.assertEqual(len(p.agrupar([T("T-1"), T("T-9", conta="Conta B", mesma_promessa="T-1")])), 1)

    def test_data_nao_passa_por_hora(self):
        self.assertEqual(p.marcas("conversa, 16/12 09:14"), {"09:14"})
        self.assertEqual(p.marcas("DEC 14/12/2026 14h27, P-EX-03"), {"14:27", "P-EX-03"})
        self.assertEqual(p.marcas(""), set())

    def test_do_dia(self):
        self.assertTrue(p.do_dia(T("T-1"), HOJE))
        self.assertTrue(p.do_dia(T("T-1"), date(2026, 12, 18)))
        for k in (dict(prometido_para="2026-12-17"), dict(prometido_para="2026-12-04"), dict(prometido_para=""),
                  dict(enviado_em="2026-12-16"), dict(desfecho="cancelada"), dict(destinatario="Operador"),
                  dict(tipo="rotina"), dict(estado="cancelada")):
            self.assertFalse(p.do_dia(T("T-1", **k), HOJE), k)
        self.assertTrue(p.do_dia(T("T-1", estado="pronto", pronto_em="2026-12-16"), HOJE))


if __name__ == "__main__":
    unittest.main()
