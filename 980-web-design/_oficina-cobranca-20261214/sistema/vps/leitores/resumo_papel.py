#!/usr/bin/env python3
"""R3 · Resumo do dia por papel (manual: 70-sistema/rotinas/R3-TAREFAS-EQUIPE.md, seção "Resumo por papel").

Para cada pessoa com acesso ao sistema (e as sem login do arquivo de configuração, como o pátio), monta
TRÊS linhas do que é dela hoje e o link da tela, lendo o banco pelas mesmas regras das telas
(portal.painel(): cada um só recebe o que o papel dele vê). Destino: o GRUPO da área no WhatsApp, nunca
o privado (regra da casa de 16/11/2026).

    python3 resumo_papel.py                 --simular (o padrão): só imprime; não grava nada
    python3 resumo_papel.py --rascunho      grava em ops.fila_envio com status 'rascunho' (o de hoje
                                            só muda enquanto o lote inteiro está aberto); rascunho NÃO sai: só o que o Qxdonó aprovou
                                            no lote das 5h45 vira 'aprovado' e só isso o agente da Qxfaby pode enviar (R3, "Enviar")

🔴 Este arquivo não envia mensagem a ninguém e não tem código de envio. Timer: qxfabe-resumo.timer (5h30 MT,
instalar-r3.sh). A aprovação é de cada mensagem; fila_r3.py mantém seus estados no lado da Qxfaby.

Configuração (fora do repositório): /etc/qxfabe/resumo.json  (destino = JID do grupo, "…@g.us", com o número de
  Qxfaby dentro; nome de grupo não serve: o envio recusa o que não é @g.us)
  {"destinos": {"vendas": "<grupo>", "financeiro": "<grupo>", "gestao": "<grupo>", "dono": "<grupo>",
                "operacao": "<grupo>"},
   "pessoas_sem_login": [{"nome": "<nome>", "papel": "operacao", "tela": false}],
   "ignorar": ["<e-mail de quem não recebe, como o acesso da Qxconsu>"],
   "nomes": {"<e-mail>": "<nome>"}}            (quem entrou sem nome no acesso; sem nome, a saudação sai sem nome)
Sem o arquivo: destino "grupo a definir · <área>" e ninguém ignorado.
Papel sem destino @g.us (grupo ainda não definido): aparece no --simular e NÃO vira rascunho.
Destino: os grupos de trabalho do Qxdonó, um por alçada, e o envio sai pelo NÚMERO DA QXFABY (o agente do Qxdonó),
  nunca pelo número da Qxconsu nem pelo grupo de suporte (Qxasse, 28/11/2026 ~22h; o desvio da tarde foi desfeito).
Chaves: SUPABASE_URL, SUPABASE_ANON_KEY e SUPABASE_SERVICE_KEY de /etc/qxfabe/login.env.
"""
import importlib.util, json, os, re, sys

PORTAL = os.environ.get("QXFABE_PORTAL", "/opt/qxfabe/portal/portal.py")
CONFIG = os.environ.get("QXFABE_RESUMO", "/etc/qxfabe/resumo.json")
AREA = {"vendas": "vendas", "financeiro": "financeiro", "gestao": "gestão", "dono": "direção", "operacao": "pátio e entregas"}
TELA = {"vendas": "/ligar"}
GRUPO = re.compile(r"[0-9]+(?:-[0-9]+)?@g\.us")


def conferir_destinos(destinos):
    usados = {}
    for papel, grupo in destinos.items():
        if papel not in AREA or not grupo:
            continue
        if not isinstance(grupo, str) or not GRUPO.fullmatch(grupo):
            raise ValueError(f"Informe um grupo de trabalho válido para {papel}.")
        if grupo in usados:
            raise ValueError(f"Separe os grupos de {usados[grupo]} e {papel} antes de gerar o lote.")
        usados[grupo] = papel


def carregar_env():
    for arq in ("/etc/qxfabe/login.env", "/opt/qxfabe/.env"):
        try:
            for linha in open(arq, encoding="utf-8"):
                if "=" in linha and not linha.lstrip().startswith("#"):
                    k, v = linha.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"'))
        except OSError:
            pass


def carregar_portal(caminho=PORTAL):
    spec = importlib.util.spec_from_file_location("portal", caminho)
    p = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(os.path.abspath(caminho)))
    try:
        spec.loader.exec_module(p)
    finally:
        sys.path.pop(0)
    return p


def reais(v):
    v = float(v or 0)
    if abs(v) >= 1e6:
        return "R$ " + f"{v / 1e6:.1f}".replace(".", ",") + " mi"
    if abs(v) >= 1e4:
        return "R$ " + f"{round(v / 1e3):,}".replace(",", ".") + " mil"
    return "R$ " + f"{round(v):,}".replace(",", ".")


def plural(n, um, varios):
    return f"{n} {um if n == 1 else varios}"


def contatos(p, dia, email=None):
    """Quantos contatos de recompra no dia (de todos, ou só de quem pediu) e quantos viraram orçamento."""
    try:
        linhas = p.rest_todas("com", f"contato_recompra?select=resultado,por&dia=eq.{dia}&order=id", None)
    except p.Falha:
        return 0, 0
    linhas = [l for l in linhas if not email or (l.get("por") or "").lower() == email]
    return len(linhas), sum(1 for l in linhas if l["resultado"] == "orcamento")


def linhas_de(papel, j, p, ontem, email, uso_semana, n_acessos, tela=True):
    """As três linhas do papel. j = portal.painel() já filtrado pelo papel."""
    L = []
    lig, ped, din, ent = j.get("ligar") or {}, j.get("pedido") or {}, j.get("dinheiro") or {}, j.get("entregas") or {}
    r, pg, sb = din.get("receber") or {}, din.get("pagar") or {}, din.get("sem_baixa") or {}

    def entregas():
        if not ent.get("visivel"):
            return None
        if not ((ent.get("fonte") or {}).get("quando") or ent.get("a_entregar") or ent.get("marcadas")):
            return "Entregas: a planilha ainda não chega ao sistema."
        t = f"Entregas de hoje: {ent.get('hoje_n', 0)}"
        return t + (f" · {plural(ent['atrasadas'], 'atrasada', 'atrasadas')}" if ent.get("atrasadas") else " · nenhuma atrasada")

    def dinheiro_linhas():
        if not din.get("visivel"):
            return []
        a = (f"A receber em 7 dias: {reais(r.get('em7'))}" + (f" · {plural(r['n_vencido'], 'vencido', 'vencidos')}, {reais(r['vencido'])}" if r.get("n_vencido") else "")
             if ((r.get("fonte") or {}).get("quando") or r.get("n")) else "A receber: falta o 1º relatório do ERP (exportar e enviar em Importar).")
        b = (f"A pagar em 7 dias: {reais(pg.get('em7'))}" + (f" · {plural(pg['n_vencido'], 'vencida', 'vencidas')}" if pg.get("n_vencido") else "")
             if ((pg.get("fonte") or {}).get("quando") or pg.get("n")) else "A pagar: falta o 1º relatório do ERP (exportar e enviar em Importar).")
        return [a, b]

    if papel == "vendas":
        n, orc = contatos(p, ontem, email)
        if lig.get("n"):
            L.append(f"Ligar hoje: {plural(lig['n'] - lig.get('feitos', 0), 'cliente', 'clientes')} da base para procurar"
                     + (f" (ontem você procurou {n}, {plural(orc, 'orçamento aberto', 'orçamentos abertos')})." if n else "."))
        e = ped.get("etapas") or {}
        L.append(f"Funil: {e.get('orcamento', 0)} em orçamento, {plural(e.get('fechado', 0), 'fechado', 'fechados')}, {e.get('producao', 0)} em produção."
                 if ped.get("total") else "Funil vazio: cada orçamento novo se abre no CRM e aparece aqui.")
        x = entregas()
        if x:
            L.append(x)
    elif papel == "financeiro":
        # Bloco escondido não é dado faltando: sem a 0009, o portal não mostra dinheiro a quem não é dono lido sem
        # token (portal.painel, financeiro_restrito_sem_token). Dizer "falta o OFX" seria falso; sai sem mensagem.
        if din.get("visivel"):
            L += dinheiro_linhas()
            L.append(f"Sem baixa no banco: {sb['n']}" if sb.get("n") is not None else "Extrato: falta o 1º arquivo OFX do banco (enviar em Importar).")
    elif papel == "gestao":
        x = entregas()
        if x:
            L.append(x)
        if din.get("visivel"):
            venc = (r.get("n_vencido") or 0) + (pg.get("n_vencido") or 0) + (ent.get("atrasadas") or 0)
            L.append(f"Pede atenção: {plural(venc, 'item', 'itens')} vencidos ou atrasados." if venc else "Nada vencido ou atrasado no que chegou ao banco.")
        elif ent.get("atrasadas"):   # sem o bloco de dinheiro, só o que se vê: as entregas
            L.append(f"Pede atenção: {plural(ent['atrasadas'], 'entrega atrasada', 'entregas atrasadas')}.")
        n, orc = contatos(p, ontem)
        L.append(f"Uso: {uso_semana} de {n_acessos} pessoas usaram o sistema na semana · ontem, {plural(n, 'cliente procurado', 'clientes procurados')}.")
    elif papel == "dono":
        if ((r.get("fonte") or {}).get("quando") or r.get("n")) and ((pg.get("fonte") or {}).get("quando") or pg.get("n")):
            L.append(f"Dinheiro em 7 dias: entra {reais(r.get('em7'))}, sai {reais(pg.get('em7'))}.")
        else:
            L.append("Dinheiro: ainda sem os relatórios a receber e a pagar do ERP (Max ou Qxfinz exporta e envia).")
        n, orc = contatos(p, ontem)
        L.append(f"Recompra: ontem {plural(n, 'cliente procurado', 'clientes procurados')}, {plural(orc, 'orçamento aberto', 'orçamentos abertos')}; hoje {lig.get('n', 0)} na lista.")
        x = entregas()
        if x:
            L.append(x)
    elif papel == "operacao":
        if (ent.get("fonte") or {}).get("quando") or ent.get("a_entregar"):
            L.append(f"Entregas de hoje: {ent.get('hoje_n', 0)}.")
            L.append(f"Atrasadas: {ent.get('atrasadas', 0)}.")
    return L[:3]


def montar(p, cfg, hoje=None, ontem=None):
    from datetime import date, timedelta
    hoje = hoje or p.dia_ligar()
    ontem = ontem or (date.fromisoformat(hoje) - timedelta(days=1)).isoformat()
    ignorar = {e.lower() for e in cfg.get("ignorar", [])}
    destinos = cfg.get("destinos", {})
    conferir_destinos(destinos)
    pessoas = []
    for u in p.usuarios():
        a = p.acesso_de(u)
        if a["nivel"] == "nenhum" or a["email"] in ignorar:
            continue
        nome = (a["nome"] or cfg.get("nomes", {}).get(a["email"]) or "").split(" ")[0]   # sem nome: "Bom dia." sem o e-mail
        pessoas.append({"nome": nome, "email": a["email"], "acesso": a,
                        "papel": p.papel_banco(a), "tela": True})
    for x in cfg.get("pessoas_sem_login", []):
        papel = x.get("papel", "operacao")
        nivel = {"dono": "dono", "gestao": "gestao"}.get(papel, "leitura")
        setores = {"vendas": ["vendas"], "financeiro": ["financeiro"]}.get(papel, ["logistica"])
        pessoas.append({"nome": x["nome"], "email": "", "papel": papel, "tela": bool(x.get("tela", False)),
                        "acesso": {"id": "", "email": "", "nome": x["nome"], "nivel": nivel, "setores": setores}})
    usos = p.uso()
    uso_semana = sum(1 for q in pessoas if q["email"] and usos.get(q["email"], {}).get("dias"))
    n_acessos = sum(1 for q in pessoas if q["email"])
    cache, saida = {}, []
    for q in pessoas:
        if q["papel"] not in AREA:
            continue
        chave = (q["acesso"]["nivel"], tuple(sorted(q["acesso"]["setores"])))
        if chave not in cache:
            cache[chave] = p.painel(q["acesso"], None, hoje)        # sem token: chave de serviço, filtrado pelo papel
        L = linhas_de(q["papel"], cache[chave], p, ontem, q["email"], uso_semana, n_acessos)
        if not L:
            saida.append({**q, "texto": None, "motivo": "nada do papel dele chegou ao sistema hoje"})
            continue
        # A data no texto: o mensageiro recusa a mesma mensagem ao mesmo grupo em 24 h, e o pátio repete o texto.
        corpo = [(f"Bom dia, {q['nome']}." if q["nome"] else "Bom dia.") + f" Hoje ({hoje[8:10]}/{hoje[5:7]}) no sistema:"] + [f"{i}. {t}" for i, t in enumerate(L, 1)]
        if q["tela"]:
            corpo.append(f"Abrir: {p.SITE}{TELA.get(q['papel'], '/')}")
        saida.append({**q, "texto": "\n".join(corpo),
                      "destino": destinos.get(q["papel"]) or f"grupo a definir · {AREA[q['papel']]}"})
    return saida


def gravar_rascunhos(p, itens, hoje):
    """O banco recompõe o lote inteiro, somente enquanto todos ainda são rascunhos."""
    lote = [{"destino": x["destino"], "texto": x["texto"]} for x in itens
            if x.get("texto") and GRUPO.fullmatch(str(x.get("destino") or ""))]
    return p.rpc("r3_gravar_lote", {"p_dia": hoje, "p_itens": lote})


def main():
    carregar_env()
    cfg = {}
    try:
        cfg = json.load(open(CONFIG, encoding="utf-8"))
    except (OSError, ValueError):
        pass
    p = carregar_portal()
    hoje = p.dia_ligar()
    itens = montar(p, cfg, hoje)
    for x in itens:
        print(f"── {x['nome'] or x['email'].split('@')[0]} · {x['papel']} · {x.get('destino') or 'não recebe'}")
        print(x["texto"] or f"(sem resumo: {x['motivo']})")
    if "--rascunho" in sys.argv:
        print(f"\n{gravar_rascunhos(p, itens, hoje)} rascunhos gravados em ops.fila_envio (status rascunho: nada sai)")
    else:
        print("\n--simular: nada gravado, nada enviado")


if __name__ == "__main__":
    main()
