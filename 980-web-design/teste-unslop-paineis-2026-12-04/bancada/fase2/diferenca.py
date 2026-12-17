# compara medidas-antes.json e medidas-depois.json, por tela: altura da página, alvos (L×A), controles, letra, pesos, dinheiro, primários, emoji, contraste, estouro
import json, re, sys
from collections import Counter
A = json.load(open(sys.argv[1], encoding="utf-8")); D = json.load(open(sys.argv[2], encoding="utf-8"))
def alvos(l):
    c = Counter()
    for s in l or []:
        m = re.match(r"(.*) · (\d+)×(\d+) \((.*)\)$", s)
        if m: c[(m.group(1)[:40], m.group(4), m.group(2), m.group(3))] += 1
    return c
out = {}
for k in sorted(A):
    a, d = A[k], D.get(k)
    if d is None: out[k] = {"falta": True}; continue
    r = {}
    if a.get("altura") != d.get("altura"): r["altura"] = f'{a.get("altura")} → {d.get("altura")}'
    ca, cd = alvos(a.get("alvos")), alvos(d.get("alvos"))
    sai = ca - cd; entra = cd - ca
    if sai or entra:
        r["alvos"] = {"sai": [f"{t} ({e}) {w}×{h}" for (t, e, w, h) in sai.elements()][:12], "entra": [f"{t} ({e}) {w}×{h}" for (t, e, w, h) in entra.elements()][:12]}
    for campo in ("controles", "tamanhos", "pesos", "familias", "formatos"):
        if a.get(campo) != d.get(campo):
            ks = set(a.get(campo) or {}) | set(d.get(campo) or {})
            r[campo] = {x: f"{(a.get(campo) or {}).get(x, 0)}→{(d.get(campo) or {}).get(x, 0)}" for x in sorted(ks) if (a.get(campo) or {}).get(x) != (d.get(campo) or {}).get(x)}
    for campo in ("primarios", "emoji"):
        if a.get(campo) != d.get(campo): r[campo] = f"{a.get(campo)} → {d.get(campo)}"
    if len(a.get("reprovaContraste") or []) != len(d.get("reprovaContraste") or []): r["reprovaContraste"] = f'{len(a.get("reprovaContraste") or [])} → {len(d.get("reprovaContraste") or [])}'
    ea, ed = a.get("estouro") or {}, d.get("estouro") or {}
    if ea.get("pagina") != ed.get("pagina") or ea.get("cortados") != ed.get("cortados"): r["estouro"] = {"pagina": f'{ea.get("pagina")}→{ed.get("pagina")}', "cortados_sai": sorted(set(ea.get("cortados") or []) - set(ed.get("cortados") or []))[:6], "cortados_entra": sorted(set(ed.get("cortados") or []) - set(ea.get("cortados") or []))[:6]}
    if a.get("foco") != d.get("foco"): r["foco"] = f'{json.dumps(a.get("foco"), ensure_ascii=False)[:120]} → {json.dumps(d.get("foco"), ensure_ascii=False)[:120]}'
    if r: out[k] = r
json.dump(out, open(sys.argv[3], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(A), "capturas ·", len(out), "com alguma diferença")
