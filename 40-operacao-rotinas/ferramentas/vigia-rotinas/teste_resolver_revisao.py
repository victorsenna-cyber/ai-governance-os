import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import resolver_revisao as RR
import rodar_leitores as RL
from vigia_rotinas import catalogo, instante


JANELA = instante("2026-11-26T09:00:00Z")
ANTES = instante("2026-11-26T08:00:00Z")
AGORA = instante("2026-11-26T09:05:00Z")
PERFIL = "amostra-revisao"


class Resolver(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.base = Path(pasta.name)
        self.marcos = self.base / "marcos"
        self.repo = self.base / "produtor"
        self.repo.mkdir()
        self.cmd("init", "--quiet", "--initial-branch=main")
        self.linhas = {r["id"]: r for r in catalogo(RL.AQUI / "rotinas.tsv")}
        self.linha = self.linhas[PERFIL]
        self.primeira = self.commit("fila anterior")
        self.apontar(self.primeira)

    def cmd(self, *args, entrada=None):
        return subprocess.run(
            ["git", "-C", str(self.repo), *args], input=None if entrada is None else entrada.encode(),
            capture_output=True, check=True, timeout=15,
        ).stdout.decode().strip()

    def arvore(self, arquivos):
        filhos, linhas = {}, []
        for rel, texto in arquivos.items():
            nome, sep, abaixo = rel.partition("/")
            if sep:
                filhos.setdefault(nome, {})[abaixo] = texto
            else:
                blob = self.cmd("hash-object", "-w", "--stdin", entrada=texto)
                linhas.append(f"100644 blob {blob}\t{nome}\n")
        for nome, entradas in filhos.items():
            linhas.append(f"040000 tree {self.arvore(entradas)}\t{nome}\n")
        return self.cmd("mktree", entrada="".join(linhas))

    def commit(self, texto, pai=None, arquivos=None):
        tree = self.arvore(arquivos if arquivos is not None else {"fila.txt": texto + "\n"})
        dados = f"tree {tree}\n" + (f"parent {pai}\n" if pai else "")
        # As duas revisões têm data de commit anterior ao corte.
        dados += "author Teste <teste@example.com> 1700000000 +0000\n"
        dados += "committer Teste <teste@example.com> 1700000000 +0000\n\nensaio\n"
        return self.cmd("hash-object", "-t", "commit", "-w", "--stdin", entrada=dados)

    def apontar(self, sha, ref="refs/heads/main"):
        arquivo = self.repo / ".git" / ref
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(sha + "\n", encoding="ascii")
        if ref == "refs/heads/main":
            self.apontar(sha, RR.MAIN)

    def gravar(self, linha=None, janela=JANELA, em=ANTES):
        return RR.registrar(self.marcos, self.repo, linha or self.linha, janela, em)

    def config(self, produz=False):
        rotina = "producao-entregaveis" if produz else PERFIL
        leitor = "leitores_entregas_locais.py" if produz else "leitores_fila_local.py"
        cfg = dict(revisoes=str(self.marcos))
        cfg["repo_github"] = str(self.repo)
        for lado in ("origem", "destino"):
            cfg[lado] = [leitor, rotina, lado]
            if not produz:
                cfg[lado] += ["--repo", str(self.repo)]
            elif lado == "destino":
                cfg[lado] += ["--repo-atual", str(self.repo)]
        arquivo = self.base / "leitores.json"
        arquivo.write_text(json.dumps({rotina: cfg}), encoding="utf-8")
        return arquivo, cfg

    def test_main_avanca_apos_o_corte_mesmo_com_commit_antigo(self):
        self.assertEqual(self.gravar(), self.primeira)
        nova = self.commit("entrega depois da rodada", self.primeira)
        self.apontar(nova)
        self.assertEqual(RR.ler_marco(self.marcos, self.linha, JANELA), self.primeira)
        self.assertEqual(RR.oid(self.repo, RR.MAIN), nova)

    def test_janelas_consecutivas_sem_mudanca_reutilizam_a_revisao(self):
        self.gravar()
        outra = instante("2026-11-27T09:00:00Z")
        self.gravar(janela=outra, em=instante("2026-11-27T08:00:00Z"))
        self.assertEqual(RR.ler_marco(self.marcos, self.linha, outra), self.primeira)
        self.assertEqual(len(list(self.marcos.rglob("*.json"))), 2)

    def test_registro_repetido_preserva_o_primeiro_e_reprova_outro_sha(self):
        self.gravar()
        arq = RR.arquivo(self.marcos, PERFIL, JANELA)
        original = arq.read_bytes()
        self.gravar(em=instante("2026-11-26T08:55:00Z"))
        self.apontar(self.commit("fila divergente", self.primeira))
        with self.assertRaisesRegex(RR.SemRevisao, "outra revisão"):
            self.gravar(em=instante("2026-11-26T08:58:00Z"))
        self.assertEqual(arq.read_bytes(), original)

    def test_recusa_fora_do_intervalo_de_registro_e_head_local_divergente(self):
        with self.assertRaisesRegex(RR.SemRevisao, "fora do intervalo"):
            self.gravar(em=AGORA)
        with self.assertRaisesRegex(RR.SemRevisao, "fora do catálogo"):
            self.gravar(janela=ANTES, em=ANTES)
        self.apontar(self.commit("HEAD remoto novo", self.primeira), RR.MAIN)
        with self.assertRaisesRegex(RR.SemRevisao, "diverge"):
            self.gravar()
        self.assertFalse(list(self.marcos.rglob("*.json")))

    def test_normaliza_fuso_e_calcula_janela_do_catalogo(self):
        self.assertEqual(RR.proxima(self.linha, ANTES), JANELA)
        self.gravar(janela=instante("2026-11-26T06:00:00-03:00"))
        self.assertEqual(RR.ler_marco(self.marcos, self.linha, JANELA), self.primeira)

    def test_vps_usa_recibo_local_mesmo_com_refspec_personalizado(self):
        segunda = self.commit("HEAD confirmado", self.primeira)
        self.apontar(segunda)
        self.apontar(self.primeira, RR.MAIN)
        sync = self.base / "ultima.json"
        sync.write_text(json.dumps({"main": segunda, "em": int(ANTES.timestamp()) - 10}), "utf-8")
        self.assertEqual(RR.registrar(self.marcos, self.repo, self.linha, JANELA, ANTES, sync), segunda)

    def test_vps_recusa_recibo_antigo_mesmo_se_head_confere(self):
        sync = self.base / "ultima.json"
        sync.write_text(json.dumps({"main": self.primeira, "em": int(ANTES.timestamp()) - 181}), "utf-8")
        with self.assertRaisesRegex(RR.SemRevisao, "sem confirmação recente"):
            RR.registrar(self.marcos, self.repo, self.linha, JANELA, ANTES, sync)

    def test_marco_da_janela_com_corte_futuro_e_recusado(self):
        self.gravar()
        arq = RR.arquivo(self.marcos, PERFIL, JANELA)
        dados = json.loads(arq.read_text("utf-8"))
        dados["observado_em"] = AGORA.isoformat()
        arq.write_text(json.dumps(dados), encoding="utf-8")
        with self.assertRaisesRegex(RR.SemRevisao, "inválido"):
            RR.ler_marco(self.marcos, self.linha, JANELA)

    def test_agendador_envia_mesmo_sha_para_as_duas_pontas(self):
        self.gravar()
        self.apontar(self.commit("HEAD novo", self.primeira))
        arq, _ = self.config()
        executar = Mock(return_value=SimpleNamespace(returncode=0))
        ligados = RL.carregar(arq, RL.AQUI / "rotinas.tsv")
        self.assertEqual(RL.rodar(ligados, AGORA, self.base, executar), [])
        argv = [ch.args[0] for ch in executar.call_args_list]
        self.assertEqual(len(argv), 2)
        self.assertEqual([a[a.index("--revisao") + 1] for a in argv], [self.primeira] * 2)
        self.assertEqual([instante(a[a.index("--janela") + 1]) for a in argv], [JANELA] * 2)

    def test_ausencia_e_atraso_da_copia_deixam_a_janela_sem_projecao(self):
        arq, _ = self.config()
        leitor = RL.carregar(arq, RL.AQUI / "rotinas.tsv")
        executar = Mock()
        falhas = RL.rodar(leitor, AGORA, self.base, executar)
        self.assertEqual(falhas[0][1], "revisao")
        self.assertIn("ausente", falhas[0][-1])
        self.gravar()
        original = self.repo / ".git" / "objects" / self.primeira[:2] / self.primeira[2:]
        fora = original.with_suffix(".atrasado")
        original.rename(fora)
        falhas = RL.rodar(leitor, AGORA, self.base, executar)
        self.assertEqual(falhas[0][1], "revisao")
        executar.assert_not_called()
        fora.rename(original)
        executar.return_value = SimpleNamespace(returncode=0)
        self.assertEqual(RL.rodar(leitor, AGORA, self.base, executar), [])

    def test_timeout_de_uma_ponta_nao_impede_a_outra(self):
        self.gravar()
        arq, _ = self.config()
        ligados = RL.carregar(arq, RL.AQUI / "rotinas.tsv")
        executar = Mock(side_effect=[subprocess.TimeoutExpired("leitor", 240), SimpleNamespace(returncode=0)])
        falhas = RL.rodar(ligados, AGORA, self.base, executar)
        self.assertEqual(falhas[0][1], "origem")
        self.assertEqual(executar.call_count, 2)

    def test_fila_de_producao_usa_checkout_limpo_e_exclusivo_ate_o_fim_das_duas_pontas(self):
        linha = self.linhas["producao-entregaveis"]
        janela = instante("2026-11-26T07:30:00Z")
        card = RR.PASTAS_CARDS[0] + "/T-2026-11-26-900.md"
        painel = "clientes/Conta [A]/PAINEL.md"
        imagem = "clientes/Conta [A]/img/arte.png"
        arquivos = dict.fromkeys(RR.FERRAMENTAS_PRODUCAO, "# seletor sintético\n")
        arquivos.update({card: "fila anterior\n", painel: "onb_d0: 2026-11-23\n",
                         imagem: "x" * (RR.MAX_BYTES_FOTOGRAFIA + 1),
                         "clientes/Sem painel/contexto.md": "não materializar"})
        anterior = self.commit("", self.primeira, arquivos)
        self.apontar(anterior)
        self.gravar(linha, janela, instante("2026-11-26T07:29:00Z"))
        nova = self.commit("HEAD novo", anterior)
        self.apontar(nova)
        arq, _ = self.config(produz=True)
        ligados = RL.carregar(arq, RL.AQUI / "rotinas.tsv")
        usados = []

        def executar(argv, **_):
            checkout = Path(argv[argv.index("--repo-anterior") + 1])
            self.assertEqual(RR.oid(checkout, "HEAD"), anterior)
            self.assertEqual(RR.git(checkout, "status", "--porcelain"), "")
            self.assertEqual((checkout / card).read_text("utf-8"), "fila anterior\n")
            self.assertTrue((checkout / painel).is_file())
            self.assertTrue((checkout / "clientes/Sem painel").is_dir())
            self.assertFalse((checkout / imagem).exists())
            self.assertLessEqual(sum(p.stat().st_size for p in checkout.rglob("*") if p.is_file()),
                                 RR.MAX_BYTES_FOTOGRAFIA)
            usados.append(checkout)
            return SimpleNamespace(returncode=0)

        self.assertEqual(RL.rodar(ligados, janela, self.base, executar), [])
        self.assertEqual(len(usados), 2)
        self.assertEqual(usados[0], usados[1])
        self.assertFalse(usados[0].exists())
        self.assertEqual(RR.oid(self.repo, "HEAD"), nova)

    def test_teto_recusa_insumo_antes_de_criar_checkout(self):
        arquivos = dict.fromkeys(RR.FERRAMENTAS_PRODUCAO, "# seletor\n")
        arquivos[RR.PASTAS_CARDS[0] + "/T-2026-11-26-900.md"] = "x" * 101
        revisao = self.commit("", self.primeira, arquivos)
        with patch.object(RR, "MAX_BYTES_FOTOGRAFIA", 100), patch.object(RR, "TemporaryDirectory") as criar:
            with self.assertRaisesRegex(RR.SemRevisao, "excedem"), RR.fotografia(self.repo, revisao):
                self.fail("materializou uma fotografia acima do teto")
        criar.assert_not_called()

    def test_config_rejeita_sha_manual_junto_do_resolvedor(self):
        arq, cfg = self.config()
        cfg["origem"].append("--revisao=" + self.primeira)
        arq.write_text(json.dumps({PERFIL: cfg}), encoding="utf-8")
        with self.assertRaisesRegex(RR.SemRevisao, "já fornece"):
            RL.carregar(arq, RL.AQUI / "rotinas.tsv")


if __name__ == "__main__":
    unittest.main()
