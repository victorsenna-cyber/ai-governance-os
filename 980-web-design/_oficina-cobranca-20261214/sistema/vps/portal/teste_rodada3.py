"""Fronteiras da VPS, sem conexões reais."""
from pathlib import Path
import base64
import io
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

VPS = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(VPS))
import backup_conjunto as backup
import processar


class Rodada3(unittest.TestCase):
    def test_backup_separa_transportes(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(subprocess,"run") as run:
            pasta = Path(tmp)
            backup.dumps(pasta, {"PGHOST":"teste.invalid","PGPASSWORD":"fixture"})
            remoto, compose = run.call_args_list
            self.assertEqual(remoto.args[0][0],"pg_dump")
            self.assertEqual(remoto.kwargs["env"]["PGHOST"],"teste.invalid")
            self.assertNotIn("fixture",str(compose))
            self.assertIn("db",compose.args[0])
            self.assertIn("-T",compose.args[0])
            self.assertTrue(compose.kwargs["check"])

    def test_apenas_a_entrada_e_a_comparacao_do_pedido(self):
        def cli(cmd, **kwargs):
            raiz=kwargs["cwd"]
            self.assertEqual({p.name for p in raiz.iterdir()},{"entrada.csv","anterior.md","saida"})
            self.assertEqual((raiz/"entrada.csv").read_bytes(),b"atual")
            self.assertEqual((raiz/"anterior.md").read_bytes(),b"anterior")
            self.assertEqual(Path(kwargs["input"]),raiz/"entrada.csv")
            self.assertEqual(set(kwargs["env"]),{"HOME","PATH","ANTHROPIC_API_KEY","DISABLE_AUTOUPDATER"})
            self.assertNotIn("fixture-chave",str(cmd))
            (raiz/"saida/leitura.md").write_text("resultado",encoding="utf-8")
            (raiz/"saida/leitura.json").write_text('{"linhas":[]}',encoding="utf-8")
            return subprocess.CompletedProcess(cmd,0,stdout="RESUMO: teste")
        pedido={"ext":".csv","entrada":base64.b64encode(b"atual").decode(),
                "anterior":base64.b64encode(b"anterior").decode(),"prompt":"/tarefa/entrada.csv"}
        with patch.dict(os.environ,{"ANTHROPIC_API_KEY":"fixture-chave"}), patch.object(os.path,"isfile",return_value=True), patch.object(subprocess,"run",side_effect=cli):
            saida=processar.leitura_isolada(pedido)
        self.assertEqual(saida["estado"],"lido")
        self.assertEqual(base64.b64decode(saida["md"]),b"resultado")
        with self.assertRaises(ConnectionError): processar.receber(io.BytesIO(b""))

    def test_restauro_consulta_apenas_o_container_criado(self):
        from contextlib import nullcontext
        info={"major":16,"roles":["postgres","leitura","supabase_admin"],"preload":"","extensoes":{"supabase_vault":"0.3.1","uuid-ossp":"1.1"}}
        comandos=[]
        def executar(cmd,**kwargs):
            comandos.append(cmd)
            if "server_version_num" in cmd[-1]: return "16"
            if "json_object_agg(extname" in cmd[-1]: return '{"supabase_vault":"0.3.1","uuid-ossp":"1.1"}'
            if "json_agg(rolname)" in cmd[-1]: return '["postgres"]'
            return ""
        # 09/12/2026: o restauro passa o SQL do dump do pg_restore ao psql, fixando a versão de cada extensão na da origem
        aplicado=io.BytesIO()
        class Processo:
            def __init__(self,cmd,stdin=None,stdout=None):
                comandos.append(cmd); self.cmd=cmd
                if "pg_restore" in cmd:
                    self.stdout=iter([b"CREATE SCHEMA vault;\n",b"CREATE EXTENSION IF NOT EXISTS supabase_vault WITH SCHEMA vault;\n",
                                      b'CREATE EXTENSION IF NOT EXISTS "uuid-ossp" WITH SCHEMA extensions;\n',b"CREATE EXTENSION IF NOT EXISTS outra;\n"])
                else:
                    self.stdin=aplicado; aplicado.close=lambda:None
            def wait(self): return 0
        with tempfile.TemporaryDirectory() as tmp:
            pasta=Path(tmp)
            (pasta/"qxfabe.dump").write_bytes(b"fixture")
            with patch.object(backup,"postgres_temporario",return_value=nullcontext(["docker","exec","-i","efemero"])), patch.object(backup,"executar",side_effect=executar), patch.object(subprocess,"Popen",side_effect=Processo):
                backup.restaurar_banco("qxfabe",info,pasta,"imagem")
            self.assertTrue(all(c[:4]==["docker","exec","-i","efemero"] for c in comandos))
            restore=[c for c in comandos if "pg_restore" in c][0]
            psql=[c for c in comandos if "psql" in c and "-Xq" in c][0]
            self.assertIn("--exit-on-error",restore)
            self.assertIn("ON_ERROR_STOP=1",psql); self.assertIn("-1",psql)
            sql=aplicado.getvalue()
            self.assertIn(b"CREATE EXTENSION IF NOT EXISTS supabase_vault WITH SCHEMA vault VERSION '0.3.1';",sql)
            self.assertIn(b"CREATE EXTENSION IF NOT EXISTS \"uuid-ossp\" WITH SCHEMA extensions VERSION '1.1';",sql)
            self.assertIn(b"CREATE EXTENSION IF NOT EXISTS outra;\n",sql)
            self.assertTrue(any('CREATE ROLE "supabase_admin" NOLOGIN SUPERUSER' in c[-1] for c in comandos))
            self.assertTrue(any('CREATE ROLE "leitura" NOLOGIN' == c[-1] for c in comandos))

    def test_ia_sem_acesso_ao_broker(self):
        worker = (VPS/"portal/systemd/qxfabe-ia@.service").read_text(encoding="utf-8")
        for regra in ("DynamicUser=yes","ProtectSystem=strict","InaccessiblePaths=","PrivateTmp=yes","NoNewPrivileges=yes","StandardInput=socket"):
            self.assertIn(regra,worker)
        self.assertNotIn("bwrap",Path(processar.__file__).read_text(encoding="utf-8"))
        self.assertNotIn("ia.env",(VPS/"portal/systemd/qxfabe-processar.service").read_text(encoding="utf-8"))

if __name__=="__main__": unittest.main()
