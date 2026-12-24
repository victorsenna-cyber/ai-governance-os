# escreve a lista do D1 (b): cada chamada de dinheiro, o papel pela tabela A1, o formato atual, o que a regra pede e o veredito
import json, re, sys
L = json.load(open("tmp/d1-chamadas.json", encoding="utf-8"))
P = {"S": "saldo e a conta que chega nele", "L": "lançamento ou conta em linha de lista/tabela", "U": "valor unitário pequeno",
     "K": "cartão de indicador", "Σ": "soma ou total", "P": "previsão", "F": "funil", "C": "contrato", "H": "chip de resumo", "G": "eixo, rótulo ou dica de gráfico", "X": "fora do A1"}
QUER = {"S": "centavos", "L": "centavos", "U": "centavos", "K": "inteiro", "Σ": "inteiro", "P": "inteiro", "F": "inteiro", "C": "inteiro", "H": "inteiro", "G": "inteiro", "X": "—"}
def faixa(a, b, papel): return {i: papel for i in range(a, b + 1)}
R = {0: "L", 1: "C", 2: "Σ", 3: "Σ", 4: "Σ", 5: "Σ", 6: "G", 7: "Σ", 8: "H", 9: "H", 10: "G", 11: "C", 12: "C", 13: "K", 14: "K", 15: "K", 16: "L", 17: "L", 18: "C", 19: "C", 20: "C",
     21: "F", 22: "F", 23: "F", 24: "K", 25: "P", 26: "G", 27: "G", 28: "P", 29: "C", 30: "X", 31: "X", **faixa(32, 37, "U"), **faixa(38, 41, "X"), 42: "U", 43: "X", 44: "G",
     45: "X", 46: "X", 47: "X", 48: "X", 49: "Σ", 50: "S", 51: "S", 52: "S", 53: "K", 54: "K", 55: "K", 56: "U", **faixa(57, 62, "K"), **faixa(63, 65, "P"), 66: "X", 67: "P", 68: "P", 69: "G", 70: "G",
     **faixa(71, 78, "G"), 79: "Σ", 80: "G", 81: "G", 82: "Σ", 83: "Σ", **faixa(84, 91, "G"), 92: "Σ", 93: "G", 94: "G", 95: "L", 96: "Σ", 97: "Σ", 98: "Σ", 99: "Σ", 100: "Σ", 101: "G", 102: "G",
     103: "Σ", 104: "Σ", 105: "Σ", 106: "Σ", 107: "Σ", 108: "Σ", 109: "Σ", 110: "Σ", 111: "Σ", 112: "Σ", **faixa(113, 116, "G"), 117: "Σ", **faixa(118, 122, "Σ"),
     123: "K", 124: "K", 125: "K", 126: "U", 127: "K", 128: "K", 129: "K", 130: "Σ", **faixa(131, 140, "L"), 141: "U", 142: "L", 143: "L", 144: "L", 145: "U", 146: "U", 147: "L", 148: "L", 149: "L"}
NOTA = {16: "e o '+' escrito à mão vira '+−R$' no estorno; sai o '+' (lista só de a receber, o sinal não informa)", 17: "a mesma conta a receber da lista da l.302, na mesma tela",
        49: "b() serve aos alertas; o do caixa negativo é saldo (centavos) e o das vencidas é soma, que a Visão mostra inteira no cartão: separar em dois", 94: "o aria da l.787, mesma tela, diz a mesma soma do dia inteira",
        95: "lista do que vence, na Visão", 96: "herói da DRE é resultado do mês, soma; o A1 dá centavos só ao herói do saldo", 103: "tabela da DRE: no celular a mesma linha sai inteira (l.859)", 109: "no celular a mesma linha sai inteira (l.866)",
        117: "z() pinta as quatro colunas da tabela semanal; no celular a mesma linha sai inteira (l.911)", 124: "sub do cartão", 127: "sub do cartão", 130: "total acima da lista",
        135: "sinal à mão: tabela só de a receber", 136: "sinal à mão: lista só de a pagar; estorno daria '−−R$'", 137: "sinal à mão: lista só de a receber", 42: "mudado no (a)", 56: "'+ R$' com espaço; o A1 escreve '+R$'"}
MUDA = {0, 16, 17, 49, 94, 95, 96, 97, 98, 103, 104, 105, 109, 117, 123, 124, 125, 127, 128, 129, 130}
DECIDE = {135, 136, 137}
def atual(c):
    if re.match(r"(sis\.)?brl\(", c): return "centavos" if re.search(r",\s*2\)\s*$", c) else "inteiro"
    if c.startswith("sinal("): return "centavos" if ", 2)" in c else "inteiro"
    if c.startswith("compacto(") or "compactar" in c: return "compacto"
    if c.startswith(("usd", "valorBR")): return "centavos"
    return "à mão"
TR = [(157, "U", "centavos", "ok", "custo máximo por conversa"), (158, "P", "centavos", "MUDA", "orçamento da onda"), (179, "Σ", "centavos", "MUDA", "gasto da onda, numa linha de lista"),
      (180, "U", "centavos", "ok", "custo por qualificada"), (199, "K", "centavos", "MUDA", "cartão 'Gasto'"), (201, "U", "centavos", "ok", "custo por resultado, no cartão: unitário"),
      (202, "U", "centavos", "ok", "CPM"), (207, "U", "centavos", "ok", "custo por qualificada"), (244, "Σ", "centavos", "MUDA", "gasto por campanha na tabela; o mesmo papel do cartão 'Gasto'"),
      (247, "U", "centavos", "ok", "CPM"), (249, "U", "centavos", "ok", "custo"), (252, "U", "centavos", "ok", "custo por qualificada"), (295, "G", "centavos", "MUDA", "dica do gráfico por dia")]
out = ["| # | onde | chamada | papel (A1) | hoje | a regra | veredito | nota |", "|---|---|---|---|---|---|---|---|"]
n = {"MUDA": 0, "ok": 0, "decidir": 0, "fora": 0}
for i, o in enumerate(L):
    p = R[i]; at = atual(o["chamada"]); v = "MUDA" if i in MUDA else "decidir" if i in DECIDE else "fora" if p == "X" else "ok"
    n[v] += 1
    out.append(f"| {i} | `{o['arq'].split('/')[-1]}:{o['l']}` | `{o['chamada'][:60].replace('|', '¦')}` | {P[p]} | {at} | {QUER[p]} | **{v}** | {NOTA.get(i, '')} |")
for k, (l, p, at, v, nota) in enumerate(TR):
    n[v] += 1; out.append(f"| T{k} | `projetos-trafego.js:{l}` | `dinheiro(…)` | {P[p]} | {at} | {QUER[p]} | **{v}** | {nota} |")
cab = f"""# D1 (b) · a lista das chamadas de dinheiro, pelo papel do adendo A1 · Opus 2 · 04/12/2026

> Parou na condição do brief: **{n['MUDA']} chamadas a mudar (mais de 12)**. O (b) espera o Fable 2. O (a) já entrou (`40aee02`).
> Base: a cópia no `40aee02`. Varredura: `bancada/tmp/d1-varrer.py` (sis.brl, brl, sinal, compacto, valorBR, usd e R$ escrito à mão) e as 13 do `dinheiro()` do Tráfego (`brl(n, 2)`), à parte.
> Totais: {sum(n.values())} chamadas · **{n['MUDA']} MUDA** · {n['decidir']} para decidir (sinal escrito à mão) · {n['ok']} ok · {n['fora']} fora do A1 (definição de ajudante, dólar).

## O que pede decisão, além de dar o ok

1. **DRE** (#96-98, #103-105, #109): li o herói e a tabela da DRE como **soma** (resultado e totais do mês), logo inteiro. Se o Fable 2 ler a DRE como "a conta que chega no saldo", as seis ficam em centavos e o que muda é o lado do celular (l.859, l.866), que hoje sai inteiro.
2. **Tabela semanal do Fluxo** (#117): o mesmo, a mesma linha em centavos na tabela e inteira no celular; li como soma da semana.
3. **Alertas** (#49): um ajudante só serve ao alerta do saldo negativo (saldo, centavos) e ao das vencidas (soma, inteiro na Visão): a correção separa em dois.
4. **Sinal à mão** (#135-137, e o '+' de #16): '+' ou '−' escritos antes do brl numa lista que só tem a receber ou só a pagar. O A1 diz '+' só onde o sinal informa; e o estorno sai '+−R$' ou '−−R$'. Recomendo tirar o sinal à mão e deixar o brl pôr o − quando houver.
5. **Gasto do Tráfego** (T2, T4, T8): li gasto e orçamento como soma (inteiro); custo por conversa, CPM e custo por qualificada seguem em centavos (unitário).

"""
open(sys.argv[1], "w", encoding="utf-8").write(cab + "\n".join(out) + "\n")
print(n)
