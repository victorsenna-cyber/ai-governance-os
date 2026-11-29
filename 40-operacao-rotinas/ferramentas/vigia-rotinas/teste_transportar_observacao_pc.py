from collections import Counter
from datetime import timedelta, timezone
import hashlib
import io
from importlib.util import find_spec
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import Mock, patch

from coletar_controles import conciliar, omite_ids, publicar
from transportar_observacao_pc import (
    ROTINAS, caminho, enviar, janelas_transportaveis, main, receber, validar,
)
from vigia_rotinas import catalogo, comparar, instante

ID = "amostra-revisao"
JANELA = instante("2026-11-26T06:00:00-03:00")
AGORA = JANELA + timedelta(minutes=5)
MOTIVO = "obrigação ausente no destino"
POSIX = unittest.skipUnless(find_spec("fcntl"), "o receptor roda na VPS Linux")


class Transporte(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pasta = Path(tmp.name)
        self.evidencias = self.pasta / "servidor"
        self.linhas = {r["id"]: r for r in catalogo(Path(__file__).with_name("rotinas.tsv"))}
        self.linha = self.linhas[ID]
        self.doc = omite_ids(ID, JANELA, AGORA, True, Counter({MOTIVO: 2}))

    def bytes(self, **campos):
        return json.dumps({**self.doc, **campos}, ensure_ascii=False).encode("utf-8")

    def provisionar(self):
        pasta = self.evidencias / ID
        pasta.mkdir(parents=True)
        pasta.chmod(0o2750)
        return pasta

    def test_lista_fechada_exclui_espelho_e_rotinas_da_vps(self):
        self.assertEqual(len(ROTINAS), 11)
        self.assertTrue(all(self.linhas[r]["adaptador"] == "conciliar" for r in ROTINAS))
        for rotina in ("governanca-backup", "n0-pontuais", "producao-entregaveis", "../../x"):
            with self.subTest(rotina=rotina), self.assertRaisesRegex(ValueError, "lista"):
                validar(self.bytes(rotina=rotina), self.linhas, AGORA)

    def test_rejeita_payloads_extras_duplicados_e_grandes(self):
        for dados in (self.bytes(revisao="a" * 40), self.bytes(completa=1),
                      self.bytes(completa=False), self.bytes(itens=[]),
                      self.bytes()[:-1] + b', "itens": {}}',
                      self.bytes() + b" " * 4096):
            with self.subTest(dados=dados[:50]), self.assertRaises(ValueError):
                validar(dados, self.linhas, AGORA)
        self.assertFalse(self.evidencias.exists())

    def test_motivo_e_contagem_tem_o_mesmo_contrato_do_conciliador(self):
        valido = conciliar({"a": "1", "b": "1", "c": "1"},
                           {"b": ("2", {}), "c": ("1", {})}, [{"recibo"}], "nao")
        doc = omite_ids(ID, JANELA, AGORA, True, valido)
        dados = self.bytes(itens=doc["itens"])
        self.assertEqual(validar(dados, self.linhas, AGORA)[0]["itens"], doc["itens"])
        chave = next(iter(doc["itens"]))
        for item in (dict(motivo="dado indevido", n=1), dict(doc["itens"][chave], n=True)):
            with self.assertRaisesRegex(ValueError, "conciliador"):
                validar(self.bytes(itens={chave: item}), self.linhas, AGORA)

    def test_catalogo_tolerancia_e_frescor_valem_independentemente(self):
        fora_agenda = JANELA + timedelta(minutes=1)
        tarde = JANELA + timedelta(minutes=31)
        self.assertIn(JANELA, list(janelas_transportaveis(self.linha, tarde)))
        casos = (
            (self.bytes(janela=fora_agenda.isoformat()), AGORA, "catálogo"),
            (self.bytes(observado_em=tarde.isoformat()), tarde, "transporte"),
            (self.bytes(), AGORA + timedelta(minutes=31), "transporte"),
            (self.bytes(), AGORA - timedelta(seconds=1), "transporte"),
        )
        for dados, agora, erro in casos:
            with self.subTest(erro=erro), self.assertRaisesRegex(ValueError, erro):
                validar(dados, self.linhas, agora)
        doc, janela, em = validar(self.bytes(), self.linhas, tarde)
        self.assertEqual((doc["rotina"], janela, em), (ID, JANELA, AGORA))

    def test_envia_os_bytes_pelo_stdin_sem_comando_remoto(self):
        arq = publicar(self.linha, JANELA, AGORA, self.pasta / "pc", lambda: Counter({MOTIVO: 1}))
        exec_ssh = Mock()
        exec_ssh.return_value.returncode = 0
        recibo = dict(rotina=ID, janela=JANELA.astimezone(timezone.utc).isoformat(),
                      sha256=hashlib.sha256(arq.read_bytes()).hexdigest(), recebido_em=AGORA.isoformat())
        exec_ssh.return_value.stdout = json.dumps(recibo).encode()
        identidade = self.pasta / "vigia_pc_observacoes"
        hosts = self.pasta / "chaves do vigia" / "known_hosts_vigia_pc_observacoes"
        enviar(arq, ID, JANELA, self.linhas, AGORA, "coletor@example.com", identidade, hosts, exec_ssh)
        chamada = exec_ssh.call_args
        self.assertEqual(chamada.kwargs["input"], arq.read_bytes())
        argv = chamada.args[0]
        self.assertEqual(json.loads(arq.with_name("recibo-transporte.json").read_bytes()),recibo)
        self.assertEqual(argv[-1], "coletor@example.com")
        self.assertIn(str(identidade), argv)
        self.assertIn("StrictHostKeyChecking=yes", argv)
        self.assertIn("IdentitiesOnly=yes", argv)
        self.assertIn(f'UserKnownHostsFile="{hosts.resolve().as_posix()}"', argv)
        with self.assertRaises(ValueError):
            enviar(arq, ID, JANELA, self.linhas, AGORA, "ordens@example.com", identidade, hosts, exec_ssh)
        with self.assertRaises(ValueError):
            enviar(arq, ID, JANELA - timedelta(days=1), self.linhas, AGORA, "coletor@example.com",
                   identidade, hosts, exec_ssh)
        self.assertEqual(exec_ssh.call_count, 1)

    def test_ssh_zero_com_recibo_invalido_nao_atesta_entrega(self):
        arq = publicar(self.linha,JANELA,AGORA,self.pasta/"pc",lambda: Counter())
        for saida in (b"", b"{}", b"x"*4097,
                      json.dumps(dict(rotina=ID,janela=JANELA.isoformat(),sha256="a"*64,recebido_em=AGORA.isoformat())).encode()):
            ssh=Mock()
            ssh.return_value.returncode=0
            ssh.return_value.stdout=saida
            with self.assertRaises(ValueError):
                enviar(arq,ID,JANELA,self.linhas,AGORA,"coletor@fixture",self.pasta/"key",self.pasta/"hosts",ssh)
            self.assertFalse(arq.with_name("recibo-transporte.json").exists())

    def test_trafego_admitido_apenas_em_lista_habilitada(self):
        dados=self.bytes(rotina="trafego-painel")
        self.assertEqual(validar(dados,self.linhas,AGORA)[0]["rotina"],"trafego-painel")
        with self.assertRaises(ValueError):
            validar(dados,self.linhas,AGORA,permitidas={ID})

    @POSIX
    def test_confirmacao_repetida_repara_falha_e_preserva_primeiro_recibo(self):
        self.provisionar()
        dados=self.bytes()
        with patch("transportar_observacao_pc.confirmar_recibo", side_effect=OSError()), self.assertRaises(OSError):
            receber(self.evidencias,dados,self.linhas,AGORA)
        self.assertFalse(caminho(self.evidencias,ID,JANELA).with_name("recibo.json").exists())
        arq=receber(self.evidencias,dados,self.linhas,AGORA+timedelta(seconds=1))
        rec=arq.with_name("recibo.json")
        primeiro=rec.read_bytes()
        receber(self.evidencias,dados,self.linhas,AGORA+timedelta(seconds=2))
        self.assertEqual(rec.read_bytes(),primeiro)
        self.assertEqual(stat.S_IMODE(rec.stat().st_mode),0o640)

    @POSIX
    def test_gancho_recebe_caminho_e_devolve_valor_sob_a_trava(self):
        import fcntl
        self.provisionar()
        def confirmar(arq):
            fd = os.open(arq.parent, os.O_RDONLY)
            try:
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            finally:
                os.close(fd)
            return json.loads(arq.with_name("recibo.json").read_bytes())
        recibo = receber(self.evidencias,self.bytes(),self.linhas,AGORA,permitidas={ID},confirmar=confirmar)
        self.assertEqual(recibo["sha256"],hashlib.sha256(self.bytes()).hexdigest())

    @POSIX
    def test_recibo_do_comando_forcado_confere_nos_dois_lados(self):
        self.provisionar()
        local = publicar(self.linha, JANELA, AGORA, self.pasta / "pc", lambda: Counter())
        argv = ["transportar_observacao_pc.py", "receber", "--evidencias", str(self.evidencias)]
        def ssh(_cmd, **args):
            saida = io.BytesIO()
            with patch("sys.argv", argv), patch("sys.stdin") as entrada, patch("sys.stdout") as stdout, patch(
                    "transportar_observacao_pc.datetime") as relogio, patch.dict(os.environ, {"SSH_ORIGINAL_COMMAND": ""}):
                relogio.now.return_value = AGORA
                entrada.buffer = io.BytesIO(args["input"])
                stdout.buffer = saida
                mascara = os.umask(0o027)
                try:
                    main()
                finally:
                    os.umask(mascara)
            return Mock(returncode=0, stdout=saida.getvalue())
        enviar(local, ID, JANELA, self.linhas, AGORA, "coletor@fixture", self.pasta/"id", self.pasta/"hosts", ssh)
        remoto = caminho(self.evidencias, ID, JANELA)
        self.assertEqual(remoto.read_bytes(), local.read_bytes())
        self.assertEqual(local.with_name("recibo-transporte.json").read_bytes(), remoto.with_name("recibo.json").read_bytes())

    def test_comando_forcado_recusa_comando_cliente_antes_do_stdin(self):
        argv = ["transportar_observacao_pc.py", "receber", "--evidencias", str(self.evidencias)]
        with patch("sys.argv", argv), patch.dict(os.environ, {"SSH_ORIGINAL_COMMAND": "outro"}), patch(
                "transportar_observacao_pc.receber") as receptor, patch("sys.stderr"):
            with self.assertRaises(SystemExit) as erro:
                main()
        self.assertEqual(erro.exception.code, 1)
        receptor.assert_not_called()

    def test_cliente_prossegue_quando_uma_rotina_falha(self):
        segunda = "t-2026-11-09-001"
        argv = ["transportar_observacao_pc.py", "enviar", "--rotina", ID, "--rotina", segunda,
                "--evidencias", str(self.pasta), "--destino", "coletor@example.com",
                "--identidade", "identidade", "--known-hosts", "hosts"]
        with patch("sys.argv", argv), patch("transportar_observacao_pc.datetime") as relogio, patch(
                "transportar_observacao_pc.enviar", side_effect=[OSError(), None]) as enviar_obs, patch("sys.stderr"):
            relogio.now.return_value = AGORA
            with self.assertRaises(SystemExit) as erro:
                main()
        self.assertEqual(erro.exception.code, 1)
        self.assertEqual([c.args[1] for c in enviar_obs.call_args_list], [ID, segunda])

    @POSIX
    def test_receptor_grava_observacao_que_o_vigia_consume_com_leitura_de_grupo(self):
        pasta = self.provisionar()
        arq = receber(self.evidencias, self.bytes(), self.linhas, AGORA)
        self.assertEqual(arq.relative_to(self.evidencias).as_posix(), f"{ID}/20261126T0900Z/observacao.json")
        self.assertEqual(stat.S_IMODE(arq.stat().st_mode), 0o640)
        self.assertEqual(arq.stat().st_gid, pasta.stat().st_gid)
        self.assertEqual(stat.S_IMODE(arq.parent.stat().st_mode), 0o2750)
        self.assertEqual(comparar(self.linha, JANELA, AGORA, self.evidencias), ("FALTOU", f"2 {MOTIVO}"))
        self.assertEqual({p.name for p in arq.parent.iterdir()}, {"observacao.json","recibo.json"})
        rec=json.loads(arq.with_name("recibo.json").read_bytes())
        self.assertEqual(rec["sha256"],hashlib.sha256(arq.read_bytes()).hexdigest())
        self.assertEqual(rec["rotina"],ID)
        nova = AGORA + timedelta(seconds=1)
        receber(self.evidencias, self.bytes(observado_em=nova.isoformat(), itens={}), self.linhas, nova)
        self.assertEqual(comparar(self.linha, JANELA, nova, self.evidencias)[0], "ENTREGUE")

    @POSIX
    def test_reenvio_mantem_observacao_mais_recente_e_sem_prova_continua_incompleta(self):
        self.provisionar()
        antigo = self.bytes()
        receber(self.evidencias, antigo, self.linhas, AGORA)
        proximo = AGORA + timedelta(minutes=2)
        novo = self.bytes(observado_em=proximo.isoformat(), completa=False, itens={})
        arq = receber(self.evidencias, novo, self.linhas, proximo)
        inode = arq.stat().st_ino
        self.assertEqual(receber(self.evidencias, novo, self.linhas, proximo).stat().st_ino, inode)
        self.assertEqual(comparar(self.linha, JANELA, proximo, self.evidencias)[0], "SEM PROVA")
        with self.assertRaisesRegex(ValueError, "anterior"):
            receber(self.evidencias, antigo, self.linhas, proximo)
        self.assertEqual(arq.read_bytes(), novo)

    @POSIX
    def test_receptor_exige_pasta_provisionada_e_recusa_atalho_de_janela(self):
        with self.assertRaisesRegex(ValueError, "provisionada"):
            receber(self.evidencias, self.bytes(), self.linhas, AGORA)
        self.provisionar()
        alvo = self.pasta / "fora"
        alvo.mkdir()
        caminho(self.evidencias, ID, JANELA).parent.symlink_to(alvo, target_is_directory=True)
        with self.assertRaises(OSError):
            receber(self.evidencias, self.bytes(), self.linhas, AGORA)
        self.assertFalse(list(alvo.iterdir()))


if __name__ == "__main__":
    unittest.main()
