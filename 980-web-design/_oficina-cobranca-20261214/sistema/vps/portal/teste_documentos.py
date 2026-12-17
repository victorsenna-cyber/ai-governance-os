"""Documentos fiscais com arquivos sintéticos e armazenamento temporário."""
from pathlib import Path
from io import BytesIO
import secrets
import shutil
import unittest
from unittest.mock import Mock, patch

import documentos_carga as d
import portal


def pdf_sintetico():
    from pypdf import PdfWriter
    pdf = PdfWriter()
    pdf.add_blank_page(width=100,height=100)
    dados = BytesIO()
    pdf.write(dados)
    return dados.getvalue()


class Documentos(unittest.TestCase):
    def setUp(self):
        tmp = Path.cwd() / ("teste-documentos-" + secrets.token_hex(12))
        tmp.mkdir()
        self.addCleanup(shutil.rmtree, tmp)
        ambiente = patch.dict(d.os.environ, QXFABE_BASE=str(tmp))
        ambiente.start()
        self.addCleanup(ambiente.stop)

    def test_nf_original_itens_e_download(self):
        chave = "1" * 44
        xml = f"""<nfeProc xmlns="urn:teste"><NFe><infNFe Id="NFe{chave}">
        <ide><nNF>12</nNF></ide><dest><xNome>Comprador</xNome></dest>
        <det><prod><xProd>Poste</xProd><qCom>2.0000</qCom></prod></det>
        <transp><vol><pesoB>12.1</pesoB></vol><vol><pesoB>1</pesoB></vol></transp>
        <total><ICMSTot><vNF>99.90</vNF></ICMSTot></total></infNFe></NFe></nfeProc>""".encode()
        m = d.guardar(xml, "NF", "../orig.xml", "autor")
        self.assertEqual([m[k] for k in ("numero", "nome", "chave", "peso", "valor", "cliente")],
                         ["12", "orig.xml", chave, "13.1", "99.90", "Comprador"])
        self.assertEqual(m["itens"], [{"produto": "Poste", "quantidade": "2.0000"}])
        entrega = dict(cliente="Comprador", modo="retirada", documentos=[m])
        self.assertEqual(d.baixar(entrega, m["id"]), (xml, "Comprador - Retirada - NF 12.xml", "application/xml"))
        with self.assertRaises(d.Erro):
            d.baixar(dict(documentos=[]), m["id"])

    def test_G09_cliente_e_reenvio(self):
        xml=b"<NFe><infNFe><ide><nNF>1</nNF></ide><dest><xNome>Cliente A</xNome></dest></infNFe></NFe>"
        a=d.guardar(xml,"NF","nf.xml","autor")
        b=d.guardar(xml,"NF","outra.xml","autor")
        with self.assertRaises(d.Erro):
            d.validar([a],"autor",[],cliente="Cliente B")
        with self.assertRaises(d.Erro):
            d.validar([a,b],"autor",[],cliente="Cliente A")

    def test_G23_pdf_truncado(self):
        with self.assertRaises(d.Erro):
            d.guardar(b"%PDF-1.4\n%%EOF","NF","nf.pdf","autor")

    def test_cte(self):
        xml = b"""<CTe><infCte><ide><nCT>91</nCT></ide><dest><xNome>Destinatario</xNome></dest><vPrest><vTPrest>80</vTPrest></vPrest>
        <infCTeNorm><infCarga><infQ><cUnid>02</cUnid><tpMed>PESO BRUTO</tpMed><qCarga>1.2</qCarga>
        </infQ></infCarga></infCTeNorm></infCte></CTe>"""
        m = d.guardar(xml, "CT-e", "a.xml", "autor")
        self.assertEqual([m[k] for k in ("numero", "valor", "peso", "chave", "itens")], ["91", "80", "1200.0", "", []])
        self.assertEqual(m["cliente"], "")

    def test_pdf_numero_manual_e_permissoes(self):
        m = d.guardar(pdf_sintetico(), "CT-e", "cte.pdf", "autor")
        enviado = dict(id=m["id"], valor="999", numero="0045")
        self.assertEqual(d.validar([enviado], "autor", []), [dict(m, numero="0045")])
        self.assertEqual(d.validar([enviado], "colega", [m]), [dict(m, numero="0045")])
        for docs in ([enviado], [dict(id="../registro")], [dict(id="a"*32)]):
            with self.assertRaises(d.Erro):
                d.validar(docs, "colega", [])
        with self.assertRaises(d.Erro):
            d.validar([enviado, enviado], "autor", [])
        with self.assertRaises(d.Erro):
            d.validar([m], "autor", [])

    def test_rejeita_arquivo_invalido(self):
        for nome, dados in (("a.pdf", b"<infNFe/>"), ("a.xml", b"<CTe/>"),
                            ("a.xml", b"<documento><infNFe/></documento>"),
                            ("a.xml", b"<nfeProc><infNFe/></nfeProc>"),
                            ("a.txt", b""), ("a.xml", b"<!DOCTYPE z [<!ENTITY x 'y'>]><NFe><infNFe>&x;</infNFe></NFe>")):
            with self.subTest(nome=nome, dados=dados), self.assertRaises(d.Erro):
                d.guardar(dados, "NF", nome, "autor")

    def test_rotas_usam_permissao_e_token_da_pessoa(self):
        pdf = pdf_sintetico()
        req = Mock(path="/api/entregas/documentos?tipo=NF&nome=nota.pdf",
                   headers={"Content-Length": str(len(pdf))}, rfile=BytesIO(pdf))
        req.exigir.return_value = {"email": "autor"}
        portal.Porta.rotear_post(req)
        req.exigir.assert_called_once_with("entregas:programar")
        codigo, m = req.responder.call_args.args
        self.assertEqual(codigo, 201)
        m["numero"] = "65"
        req.reset_mock()
        req.path = "/api/entregas/42/documentos/" + m["id"]
        req.cookies.return_value = {"gs_acesso": "sessao-de-teste"}
        entrega = {"cliente": "Cliente", "veiculo": "Caminhão", "documentos": [m]}
        with patch.object(portal, "rest_ler", return_value=([entrega], None)) as ler:
            portal.Porta.rotear_get(req)
            ler.assert_called_once_with("ops", "entrega?select=documentos,cliente,veiculo,modo&id=eq.42", "sessao-de-teste")
        req.exigir.assert_called_once_with("entregas:original")
        req.responder.assert_called_once_with(200, pdf, "application/pdf", anexo="Cliente - Caminhão - NF 65.pdf")

    def test_rota_limita_tamanho_antes_da_leitura(self):
        req = Mock(path="/api/entregas/documentos", headers={"Content-Length": str(d.TETO + 1)})
        with self.assertRaises(portal.Falha) as falha:
            portal.Porta.rotear_post(req)
        self.assertEqual(falha.exception.codigo, 413)
        req.rfile.read.assert_not_called()


if __name__ == "__main__":
    unittest.main()
