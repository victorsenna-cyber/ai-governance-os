"""Verifica a topologia do transporte e a origem das respostas migradas no 044f-3."""
import ast
import json
from pathlib import Path
from unittest import TestCase, main


PASTA = Path(__file__).resolve().parent
MENSAGEIRO = PASTA / "evolution/vps/mensageiro/app.py"
TRANSPORTES = {"evo", "_evo"}
REVISADOS = {"_post_avulso": 1, "_post_do_turno": 1, "_post_sdr_sem_ids": 1, "enviar": 2}


def chamadas(f, nome):
    return [n for n in ast.walk(f) if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name) and n.func.id == nome]


def via_evolution(n):
    if not isinstance(n, ast.Call) or len(n.args) < 2:
        return False
    nome = getattr(n.func, "id", getattr(n.func, "attr", None))
    if nome not in TRANSPORTES or not isinstance(n.args[0], ast.Constant) or n.args[0].value != "POST":
        return False
    rota = n.args[1]
    return any(isinstance(p, ast.Constant) and isinstance(p.value, str) and p.value.startswith("/message/")
               for p in ast.walk(rota))


def inspecionar(codigo, arquivo):
    arvore = ast.parse(codigo, filename=str(arquivo))
    problemas = []
    for f in (n for n in ast.walk(arvore) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))):
        posts = sorted((n for n in ast.walk(f) if via_evolution(n)), key=lambda n: n.lineno)
        if not posts:
            continue
        if len(posts) != REVISADOS.get(f.name):
            problemas.append(f"{arquivo}:{posts[0].lineno}: transporte fora dos pontos conferidos")
            continue
        if f.name == "enviar":
            privados = {id(n) for i in ast.walk(f) if isinstance(i, ast.If) and chamadas(i.test, "destino_interno")
                        for corpo in i.body for n in ast.walk(corpo) if via_evolution(n)}
            if any(id(n) not in privados for n in posts):
                problemas.append(f"{arquivo}:{posts[0].lineno}: POST direto sem classificação do destino")
        else:
            guardas = ("_conferir_procedencia_post", "_conferir_corpo_post")
            if any(not any(n.lineno < posts[0].lineno for n in chamadas(f, g)) for g in guardas):
                problemas.append(f"{arquivo}:{posts[0].lineno}: POST sem conferência de prova e corpo")
    return problemas


def _alvos(atribuicao):
    if isinstance(atribuicao, ast.Assign):
        return atribuicao.targets
    if isinstance(atribuicao, (ast.AnnAssign, ast.AugAssign, ast.NamedExpr)):
        return [atribuicao.target]
    return []


def _atribuicoes(f, alvo):
    return [n for n in ast.walk(f) if any(
        ast.unparse(p) == alvo for a in _alvos(n) for p in ast.walk(a)
        if isinstance(p, (ast.Name, ast.Subscript)) and isinstance(p.ctx, ast.Store)
    )]


def inspecionar_redacao(codigo, arquivo):
    arvore = ast.parse(codigo, filename=str(arquivo))
    funcoes = {n.name: n for n in arvore.body if isinstance(n, ast.FunctionDef)}
    problemas = []
    redator = funcoes.get("_redigir")
    if redator:
        obj = _atribuicoes(redator, "obj")
        if len(obj) != 1 or not (isinstance(obj[0].value, ast.Call)
                                 and ast.unparse(obj[0].value.func) == "_modelo"):
            problemas.append(f"{arquivo}:{redator.lineno}: redação sem origem no adaptador")
        texto = _atribuicoes(redator, "texto")
        if (len(texto) != 1 or ast.unparse(texto[0].value) != "obj['texto'].strip()"
                or _atribuicoes(redator, "obj['texto']")):
            problemas.append(f"{arquivo}:{redator.lineno}: redação fora do resultado do adaptador")
        for n in (n for n in ast.walk(redator) if isinstance(n, ast.Return)):
            if not isinstance(n.value, ast.Tuple) or [ast.unparse(e) for e in n.value.elts] != [
                    "texto", "_selar('044f/redacao', dados)"]:
                problemas.append(f"{arquivo}:{n.lineno}: retorno do redator fora do recibo")

    for f in funcoes.values():
        for n in (n for n in ast.walk(f) if isinstance(n, ast.Call)):
            nome = getattr(n.func, "id", getattr(n.func, "attr", None))
            if via_evolution(n) or nome in {"sendText", "sendMedia", "sendReaction"}:
                problemas.append(f"{arquivo}:{n.lineno}: POST direto fora do transporte conferido")
                continue
            if nome not in {"fila_criar", "fila_atendimento", "enfileirar", "_enfileirar"}:
                continue
            args = [ast.unparse(a) for a in n.args]
            kw = {k.arg: ast.unparse(k.value) for k in n.keywords}
            interno = (f.name == "_avisar" and ast.unparse(n.func) == "a.fila_criar"
                       and args[:2] == ["destino", "texto"]
                       and any(ast.unparse(a.value) == "[d for d in a.destinos_comandante() if a.destino_interno(d)]"
                               for a in _atribuicoes(f, "destinos"))
                       and any(isinstance(l, ast.For) and ast.unparse(l.target) == "destino"
                               and ast.unparse(l.iter) == "destinos" and n in ast.walk(l)
                               for l in ast.walk(f)))
            fila_com_prova = (f.name == "_enfileirar" and ast.unparse(n.func) == "a.fila_criar"
                              and args[:2] == ["item['para']", "item['texto']"]
                              and kw.get("prova_044c") == "prova"
                              and not _atribuicoes(f, "item['texto']") and not _atribuicoes(f, "item"))
            redacao_com_prova = False
            if f.name in {"retomar", "consumir"} and nome == "_enfileirar":
                saidas = _atribuicoes(f, "item['texto']")
                provas = _atribuicoes(f, "prova")
                redacao_com_prova = (
                    redator is not None and args == ["a", "item", "estado", "prova"] and not kw
                    and len(saidas) == len(provas) == 1
                    and ast.unparse(saidas[0].value) == "_redigir(a, item, estado, fontes, turno, registros)"
                    and ast.unparse(provas[0].value) == "provar(a, item, redacao=redacao)"
                    and saidas[0].lineno < provas[0].lineno < n.lineno
                )
            if not (interno or fila_com_prova or redacao_com_prova):
                problemas.append(f"{arquivo}:{n.lineno}: origem literal ou desconhecida na saída")
    return problemas


def problemas_diretrizes(configuracao):
    politica = {"ligado", "_ligado", "espera_segundos", "validade_segundos", "contexto_segundos",
                "amizade", "família"}
    campos = {"objetivo", "dizer", "fontes", "evitar", "tom"}
    diretrizes = configuracao.get("diretrizes", {})
    if (set(configuracao) != politica | {"diretrizes"}
            or set(diretrizes) != {"recepcao", "acolhimento", "identidade"}
            or any(not isinstance(d, dict) or set(d) != campos for d in diretrizes.values())):
        return ["044c.json: campo fora do esquema de diretrizes"]
    if any(not isinstance(d[c], str) or not d[c].strip() for d in diretrizes.values() for c in ("objetivo", "tom")):
        return ["044c.json: objetivo ou tom inválido"]
    if any(not isinstance(d[c], list) or not d[c] or
           any(not isinstance(t, str) or not t.strip() for t in d[c])
           for d in diretrizes.values() for c in ("dizer", "fontes", "evitar")):
        return ["044c.json: fatos, fontes ou proibições inválidos"]
    return []


class Transporte044f(TestCase):
    def test_pontos_de_saida_do_mensageiro(self):
        codigo = MENSAGEIRO.read_text(encoding="utf-8-sig")
        self.assertEqual(inspecionar(codigo, MENSAGEIRO.name), [])
        for nome in ("app.py", "resposta_044c.py"):
            self.assertNotIn("TESTE_044C_LIGADO", MENSAGEIRO.with_name(nome).read_text(encoding="utf-8-sig"))

    def test_varredura_acusa_mutacoes_fora_da_trava(self):
        for preparar, campo, rota in (
            ('literal = "texto fixo"', "text", "sendText"),
            ('literal = TEXTO_FIXO', "text", "sendText"),
            ('literal = f"Olá, {nome}"', "text", "sendText"),
            ('literal = json.load(arq)["texto"]', "text", "sendText"),
            ('literal = guia.read_text()', "caption", "sendMedia"),
            ('literal = "👍"', "reaction", "sendReaction"),
        ):
            with self.subTest(preparar=preparar):
                codigo = f'def desvio():\n    {preparar}\n    evo("POST", "/message/{rota}/teste", {{"{campo}": literal}})\n'
                self.assertEqual(inspecionar(codigo, "mutacao.py"),
                                 ["mutacao.py:3: transporte fora dos pontos conferidos"])

    def test_produtores_044c_e_esquema_das_diretrizes(self):
        for arquivo in MENSAGEIRO.parent.rglob("*.py"):
            if arquivo == MENSAGEIRO or arquivo.name.startswith(("teste_", "fixture_")):
                continue
            self.assertEqual(inspecionar_redacao(arquivo.read_text(encoding="utf-8-sig"), arquivo.name), [])
        arquivo = MENSAGEIRO.with_name("044c.json")
        configuracao = json.loads(arquivo.read_text(encoding="utf-8-sig"))
        self.assertEqual(problemas_diretrizes(configuracao), [])
        configuracao["diretrizes"]["recepcao"]["texto"] = "corpo de teste"
        self.assertEqual(problemas_diretrizes(configuracao), ["044c.json: campo fora do esquema de diretrizes"])

    def test_injecoes_em_produtor_ficam_vermelhas_com_arquivo_e_linha(self):
        arquivo = MENSAGEIRO.with_name("resposta_044c.py")
        original = arquivo.read_text(encoding="utf-8-sig")
        self.assertEqual(inspecionar_redacao(original, arquivo.name), [])
        alvo = '            prova = provar(a, item, redacao=redacao)'
        chamada = "        _enfileirar(a, item, estado, prova)"
        linha = original[:original.index(chamada)].count("\n") + 2
        for texto in (
            '"texto pronto"',
            'CONSTANTE_INTERMEDIARIA',
            'f"Olá, {nome}"',
            'json.load(arq)["texto"]',
            'guia.read_text()',
            'politica()["diretrizes"]["recepcao"]["tom"]',
        ):
            with self.subTest(texto=texto):
                mutacao = original.replace(alvo, f'            item["texto"] = {texto}\n{alvo}')
                self.assertIn(f"{arquivo.name}:{linha}: origem literal ou desconhecida na saída",
                              inspecionar_redacao(mutacao, arquivo.name))
        for corpo in (
            'enfileirar(destino, "texto pronto")',
            'evo("POST", "/message/sendMedia/teste", {"caption": "legenda"})',
            'evo("POST", "/message/sendReaction/teste", {"reaction": "👍"})',
        ):
            codigo = f"def produtor_novo():\n    {corpo}\n"
            [problema] = inspecionar_redacao(codigo, "mutacao.py")
            self.assertTrue(problema.startswith("mutacao.py:2: "), problema)

    def test_configuracao_real_conserva_abr_e_044c_desligado(self):
        experimentos = PASTA.parent / "sdr/EXPERIMENTOS-COMERCIAIS.json"
        registros = json.loads(experimentos.read_text(encoding="utf-8-sig"))["experimentos"]
        [historica, abr] = [e for e in registros if e["experimento_id"] == "ABR-01"]
        self.assertIs(historica["ligado"], False)
        self.assertEqual((historica["revisao"], abr["revisao"]), (1, 2))
        for b in abr["bracos"].values():
            for spec in b["canais"].values():
                self.assertEqual(set(spec), {"voz", "instrucao"})
        self.assertIs(abr["ligado"], True)
        politica = MENSAGEIRO.with_name("044c.json")
        self.assertIs(json.loads(politica.read_text(encoding="utf-8-sig"))["ligado"], False)


if __name__ == "__main__":
    main()

