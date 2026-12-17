# lista cada chamada de formato de dinheiro nos dois painéis: arquivo:linha, a chamada e o trecho em volta
import re, sys, json, pathlib
C = pathlib.Path(sys.argv[1])
arqs = sorted((C / "painel-projetos").glob("*.js")) + [C / "painel-financeiro/artefato/index.html", C / "painel-financeiro/sistema.js"]
PAD = re.compile(r"(?:sis\.)?\bbrl\((?:[^()]|\([^()]*\))*\)|\bsinal\((?:[^()]|\([^()]*\))*\)|\bcompacto\((?:[^()]|\([^()]*\))*\)|\bvalorBR\((?:[^()]|\([^()]*\))*\)|\busd\((?:[^()]|\([^()]*\))*\)|R\$ ?\$\{[^}]*\}")
out = []
for a in arqs:
    for i, l in enumerate(a.read_text(encoding="utf-8").splitlines(), 1):
        for m in PAD.finditer(l):
            if re.match(r"(const|function)\s", l[max(0, m.start() - 14):m.start()].strip() + " "): continue
            ctx = l[max(0, m.start() - 90):m.end() + 50].strip()
            out.append({"arq": str(a.relative_to(C)).replace("\\", "/"), "l": i, "chamada": m.group(0)[:90], "ctx": ctx})
json.dump(out, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=0)
from collections import Counter
print(len(out), Counter(o["arq"] for o in out))
print(Counter(re.sub(r"\(.*", "", o["chamada"]).replace("sis.", "") if "(" in o["chamada"] else "R$ ${…}" for o in out))
