"""26/11/2026 (T-2026-11-25-508): limite de passos no worker ganha um fecho na mesma sessão. python3 -X utf8 teste_despachar_fecho.py"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import despachar as d

class T(dict):
    def get(self, k, padrao=None):
        return dict.get(self, k, padrao)

chamadas = []
def falso(respostas):
    def rodar(cmd, timeout, entrada=None, shell=True, env=None, env_exato=None):
        chamadas.append((cmd, entrada))
        return respostas.pop(0)
    return rodar

d.montar_prompt = lambda t, n: "prompt"
limite = json.dumps({"type": "result", "subtype": "error_max_turns", "is_error": True, "session_id": "s-1",
                     "usage": {"input_tokens": 10, "output_tokens": 5}, "total_cost_usd": 1.0,
                     "permission_denials": [{"tool_name": "Bash"}]})
fecho = json.dumps({"type": "result", "subtype": "success", "result": "- RESULTADO: feito\nOK", "session_id": "s-1",
                    "usage": {"input_tokens": 3, "output_tokens": 2}, "total_cost_usd": 0.5})

# 1. limite estourado → fecho retoma a sessão com 12 passos e o prompt de fecho; a ordem não vira falha
d.rodar = falso([(1, limite, ""), (0, fecho, "")])
ok, saida, uso = d.worker_claude(T(max_turns=120), "N4")
assert ok and saida.endswith("OK"), (ok, saida)
cmd2, entrada2 = chamadas[1]
assert cmd2[1:3] == ["--resume", "s-1"] and cmd2[cmd2.index("--max-turns") + 1] == "12", cmd2
assert entrada2 == d.PROMPT_FECHO
assert uso["tokens"] == 20 and uso["custo_usd"] == 1.5, uso
# 2. sucesso normal → uma chamada só, resultado do envelope
chamadas.clear()
d.rodar = falso([(0, fecho, "")])
ok, saida, uso = d.worker_claude(T(), "N4")
assert ok and len(chamadas) == 1 and chamadas[0][0][chamadas[0][0].index("--max-turns") + 1] == "120"
# 3. FALHOU do fecho continua falha
chamadas.clear()
d.rodar = falso([(1, limite, ""), (0, json.dumps({"result": "FALHOU: sem acesso", "usage": {}}), "")])
ok, saida, _ = d.worker_claude(T(), "N4")
assert not ok and saida.startswith("FALHOU")
# 4. fecho em timeout → falha com motivo legível, sem o envelope cru
chamadas.clear()
d.rodar = falso([(1, limite, ""), (None, "", "")])
ok, saida, _ = d.worker_claude(T(), "N4")
assert not ok and "fecho" in saida and "permission_denials" not in saida
# 5. o envelope cru nunca é resposta
assert d.ler_envelope(limite)[0] == "" and d.ler_envelope("texto solto")[0] == "texto solto"
print("5 casos OK")
