"""teste_recorrer.py — prova, sem rodar o Claude, que `recorrer_em_revisao: true` faz a task renascer em fila/ com a data seguinte
e que a task sem a flag não renasce ao sair em revisao/. Mesma condição do despachar.main()."""
import datetime, os, sys, tempfile
if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import despachar as D

def deve_recorrer(t, dest):
    return dest == "entregue" or (dest == "revisao" and t.get("recorrer_em_revisao") == "true")

def main():
    tmp = tempfile.mkdtemp()
    for k in ("fila", "revisao"):
        os.makedirs(os.path.join(tmp, k))
    D.PASTAS.update({"fila": os.path.join(tmp, "fila"), "revisao": os.path.join(tmp, "revisao")})
    D.agora = lambda: datetime.datetime(2026, 11, 25, 10, 0)
    falhas = []
    def mk(nome, flag):
        c = os.path.join(tmp, "revisao", nome + ".md")
        extra = "recorrer_em_revisao: true\n" if flag else ""
        open(c, "w", encoding="utf-8").write(f"---\nid: {nome}\nrecorrencia: diaria\n{extra}estado: em_revisao\nagendada_para: \n---\n## Pedido\nx\n\n## Log\n- velho\n")
        return D.Task(c)
    for nome, flag in (("T-TESTE-COM-FLAG", True), ("T-TESTE-SEM-FLAG", False)):
        t = mk(nome, flag)
        if deve_recorrer(t, "revisao"):
            D.recorrer(t)
        nasceu = os.path.exists(os.path.join(tmp, "fila", nome + ".md"))
        if nasceu != flag:
            falhas.append(f"{nome}: nasceu={nasceu}, esperado={flag}")
        if flag and nasceu:
            n = D.Task(os.path.join(tmp, "fila", nome + ".md"))
            if n.get("agendada_para") != "2026-11-26T05:00" or n.get("estado") != "pronta" or "velho" in n.texto:
                falhas.append(f"{nome}: instância nova errada ({n.get('agendada_para')}, {n.get('estado')})")
    print("✅ teste_recorrer: com flag renasce em 26/11 05:00; sem flag não renasce" if not falhas else "❌ " + "; ".join(falhas))
    return 1 if falhas else 0

if __name__ == "__main__":
    sys.exit(main())
