#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Teste do hooks_por_papel.py (26/11/2026).  py -B -X utf8 teste_hooks_por_papel.py"""
import copy, json, os, shutil, sys, tempfile, unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(AQUI))
sys.path.insert(0, AQUI)
import hooks_por_papel as H


def c(gate, env=""):
    return f'... {env}PYTHONUTF8=1 exec $P "$R/40-operacao-rotinas/ferramentas/{gate}"'


def bloco(gate, matcher=None, env=""):
    b = {"hooks": [{"type": "command", "command": c(gate, env)}]}
    if matcher:
        b["matcher"] = matcher
    return b


EXEC = {"PreToolUse": [bloco("gate-idade-meta.py", "mcp__claude_ai_Facebook__.*"),
                       bloco("gate-delegacao.py", "Read|Grep|Glob|Bash|Agent|Task", "GATE_DELEGACAO=0 ")],
        "SubagentStop": [bloco("gate-fecho.py")]}
FABLE = {"UserPromptSubmit": [bloco("gate-delegacao.py")],
         "PreToolUse": [bloco("gate-idade-meta.py", "mcp__claude_ai_Facebook__.*"),
                        bloco("gate-delegacao.py", "Read|Grep|Glob|Bash|Agent|Task")],
         "SubagentStop": [bloco("gate-fecho.py")]}
ORQ = dict(copy.deepcopy(EXEC), Stop=[bloco("gate-fecho.py")])


class Papeis(unittest.TestCase):
    def setUp(self):
        self.raiz = tempfile.mkdtemp(prefix="papeis-")

    def tearDown(self):
        shutil.rmtree(self.raiz, ignore_errors=True)

    def papel(self, ident, nome, hooks=None):
        p = os.path.join(self.raiz, ".maestri", "roles", ident)
        os.makedirs(os.path.join(p, ".claude"))
        json.dump({"name": nome}, open(os.path.join(p, "role.json"), "w", encoding="utf-8"))
        if hooks is not None:
            json.dump({"hooks": hooks}, open(os.path.join(p, ".claude", "settings.json"), "w", encoding="utf-8"))
        return p

    def test_tres_perfis_certos(self):
        self.papel("a1", "Opus · Engenheiro", EXEC)
        self.papel("a2", "Fable · Decisor", FABLE)
        self.papel("a3", "Orquestrador", ORQ)
        ok, linhas = H.conferir(self.raiz)
        self.assertTrue(ok, linhas)

    def test_papel_novo_sem_settings_reprova(self):
        self.papel("a1", "Opus · Engenheiro", EXEC)
        self.papel("b9", "Revisor novo")
        ok, linhas = H.conferir(self.raiz)
        self.assertFalse(ok)
        self.assertIn("sem .claude/settings.json", "\n".join(linhas))

    def test_desvios_de_perfil_reprovam(self):
        casos = {
            "sincronizar": ("Sonnet · Construtor", dict(copy.deepcopy(EXEC), Stop=[bloco("sincronizar.py")]), "sincronizar.py em hook"),
            "fable_capado": ("Fable · Decisor", dict(copy.deepcopy(FABLE), PreToolUse=EXEC["PreToolUse"]), "delegação completa"),
            "exec_completo": ("Haiku · Mecânico", dict(copy.deepcopy(EXEC), PreToolUse=FABLE["PreToolUse"]), "GATE_DELEGACAO=0"),
            "orq_sem_stop": ("Orquestrador", EXEC, "Orquestrador sem gate-fecho no Stop"),
            "exec_com_stop": ("Opus · Engenheiro", ORQ, "só vale para o Orquestrador"),
            "sem_idade": ("Opus · Engenheiro", {k: v for k, v in EXEC.items() if k != "PreToolUse"} | {"PreToolUse": [EXEC["PreToolUse"][1]]}, "gate-idade-meta"),
        }
        for ident, (nome, hooks, esperado) in casos.items():
            with self.subTest(ident):
                _, faltas = H.conferir_papel(self.papel(ident, nome, hooks))
                self.assertTrue(any(esperado in f for f in faltas), faltas)

    def test_papel_que_nao_e_claude_fica_isento(self):
        g = self.papel("g1", "Gemini · Executor")                            # isento pelo nome, sem pasta nenhuma
        shutil.rmtree(os.path.join(g, ".claude"))
        x = self.papel("x1", "Executor Codex")                                # isento pela pasta .codex, sem .claude
        shutil.rmtree(os.path.join(x, ".claude"))
        os.makedirs(os.path.join(x, ".codex"))
        self.papel("a1", "Opus · Engenheiro", EXEC)
        ok, linhas = H.conferir(self.raiz)
        self.assertTrue(ok, linhas)
        self.assertEqual(sum("isento" in l for l in linhas), 2)
        sem = self.papel("s1", "Claude novo")                                 # sem pasta de agente: segue reprovando
        shutil.rmtree(os.path.join(sem, ".claude"))
        self.assertFalse(H.conferir(self.raiz)[0])
        misto = self.papel("m1", "Claude com gemini", None)                   # .claude presente vence a .gemini
        os.makedirs(os.path.join(misto, ".gemini"))
        self.assertFalse(H.isento(misto, "Claude com gemini"))

    def test_checkout_real(self):
        ok, linhas = H.conferir(RAIZ)
        self.assertTrue(ok, "\n".join(linhas))


if __name__ == "__main__":
    unittest.main(verbosity=1)
