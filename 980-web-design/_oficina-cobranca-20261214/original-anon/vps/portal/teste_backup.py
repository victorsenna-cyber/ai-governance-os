"""Cópia, validação, restauração e rotação com arquivos reais e PostgreSQL simulado."""
from contextlib import ExitStack
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import backup_conjunto as b


class Backup(unittest.TestCase):
    def test_backup_validacao_e_ensaio(self):
        with tempfile.TemporaryDirectory() as d, ExitStack() as pilha:
            root=Path(d)
            destino,docs,twenty = [root/n for n in ("local","docs","twenty")]
            for p in (destino,docs,twenty): p.mkdir()
            ident="a"*32
            (docs/ident).mkdir()
            (docs/ident/"original").write_bytes(b"documento")
            (twenty/"objeto").write_bytes(b"crm")
            def gerar(pasta, remoto):
                for arq in ("qxfabe.dump","twenty.dump"): (pasta/arq).write_bytes(b"fixture pg")
            def validar(p,imagem):
                self.assertEqual(p.read_bytes(),b"fixture pg")
            info = {"major":16,"roles":["postgres"],"extensoes":{},"imagem":"sha256:"+64*"a"}
            pilha.enter_context(patch.object(b,"metadados",return_value={"qxfabe":info,"twenty":info}))
            dump=pilha.enter_context(patch.object(b,"dumps",side_effect=gerar))
            valida=pilha.enter_context(patch.object(b,"validar_dump",side_effect=validar))
            restaurado=pilha.enter_context(patch.object(b,"restaurar_banco",side_effect=[ident,""]))
            pilha.enter_context(patch.object(b,"executar",return_value="imagem-local"))
            copia=b.guardar(destino,docs,twenty,{})
            b.restaurar(copia,root/"ensaio","imagem-supabase")
            self.assertEqual([c.args[3] for c in restaurado.call_args_list],["imagem-supabase",info["imagem"]])
            self.assertEqual((root/"ensaio/twenty-arquivos/objeto").read_bytes(),b"crm")
            self.assertEqual((root/"ensaio/documentos"/ident/"original").read_bytes(),b"documento")
            with self.assertRaises(FileExistsError): b.restaurar(copia,root/"ensaio")
            antiga=destino/"qxfabe-20000101T000000000000Z"
            shutil.copytree(copia,antiga)
            for mock,normal in ((dump,gerar),(valida,validar)):
                mock.side_effect=RuntimeError("dump interrompido ou ilegível")
                with self.assertRaises(RuntimeError): b.guardar(destino,docs,twenty,{})
                self.assertEqual(set(destino.iterdir()),{copia,antiga})
                mock.side_effect=normal
            nova=b.guardar(destino,docs,twenty,{})
            self.assertEqual(set(destino.iterdir()),{copia,nova})
            (nova/"twenty.dump").write_bytes(b"corrompido")
            with self.assertRaises(ValueError): b.verificar(nova)

    def test_ensaio_remove_somente_o_container_que_criou(self):
        comandos=[]
        def docker(cmd,**kwargs):
            comandos.append(cmd)
            return "id-do-ensaio" if cmd[1]=="run" else ""
        with patch.object(b,"executar",side_effect=docker), patch.object(b.subprocess,"run") as run:
            run.return_value.returncode=0
            with self.assertRaisesRegex(ValueError,"falha de restore"):
                with b.postgres_temporario("postgres:16") as prefixo:
                    self.assertEqual(prefixo,["docker","exec","-i","id-do-ensaio"])
                    raise ValueError("falha de restore")
        self.assertIn("none",comandos[0])
        self.assertEqual(comandos[-1],["docker","rm","-fv","id-do-ensaio"])


if __name__=="__main__": unittest.main()
