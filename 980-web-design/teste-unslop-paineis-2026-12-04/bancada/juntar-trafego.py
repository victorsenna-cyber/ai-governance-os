# Põe os dados sintéticos de Tráfego (dados-exemplo.json, via montar_teste.py --trafego) no stub da saida montada com o payload fictício,
# para a tela Tráfego abrir com as fontes do Google, como as outras (o --trafego tira as fontes e não aceita --payload).
import json, sys
from pathlib import Path
s = Path(sys.argv[1]) / "stub-supabase.js"; t = Path(sys.argv[2]) / "stub-supabase.js"
pre = "window.__TESTE_DADOS = "
def ler(p):
    txt = p.read_text(encoding="utf-8"); linha, resto = txt.split(";\n", 1); assert linha.startswith(pre); return json.loads(linha[len(pre):]), resto
a, resto = ler(s); b, _ = ler(t)
a["trafego"] = b["trafego"]
s.write_text(pre + json.dumps(a, ensure_ascii=False) + ";\n" + resto, encoding="utf-8", newline="\n")
print("trafego junto:", list(b["trafego"].keys())[:8])
