"""Confere, a cada passada do vigia, que todo contato marcado «não contatar» está igual nas três camadas.

27/11/2026 (Opus 3; marca única do Codex Sol 2, `evolution/vps/mensageiro/nao_contatar.py`). As três camadas são o
opt-out do mensageiro (`/dados/opt-out-indicacao.json`, barra toda saída automática), o `mapa.json` (`relacao: ignorar`
+ `nao_contatar`, cala o atendente) e a ficha (`nao_contatar: sim`, tira do SDR e da cadência). Uma camada sozinha deixa
um caminho aberto: o caso que fez nascer isto foi um contato que se declarou menor de idade (26/11, final 4409).

Candidato = qualquer JID com marca em alguma camada: opt-out com `registro_nao_contatar`, entrada do mapa com
`nao_contatar` ou registro, conversa do mapa cuja ficha diz `nao_contatar: sim`, e ficha marcada sem conversa no mapa.
O opt-out legado da indicação (sem registro, sem marca no mapa nem na ficha) não é candidato: é outra coisa.

Saída: `<saida>/nao-contatar.json` com cada divergência; um aviso ao comandante só quando o conjunto de divergências
muda (nunca o mesmo duas vezes), fora do silêncio das 22h às 07h. Só o final do número e o nome da camada; nenhum
conteúdo de conversa. A passada nunca falha por isto.
"""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

AQUI = Path(__file__).resolve().parent
FERRAMENTAS = AQUI.parent
sys.path.insert(0, str(FERRAMENTAS / "evolution" / "vps" / "mensageiro"))
sys.path.insert(0, str(FERRAMENTAS))
import nao_contatar as nc  # noqa: E402

SILENCIO = (22, 7)


def _final(jid):
    return "…" + jid.split("@")[0][-4:]


def candidatos(raiz, dados):
    """JIDs com alguma marca, e as fichas marcadas que nenhuma conversa do mapa alcança."""
    import comercial_regras as comercial
    from contas_da_casa import SUFIXO_PROSPECT
    _, opt = nc.ler_json(dados / "opt-out-indicacao.json", opcional=True)
    _, mapa = nc.ler_json(raiz / "40-operacao-rotinas" / "ferramentas" / "evolution" / "mapa.json")
    jids, fichas_alcancadas = set(), set()
    for j, v in opt.items():
        if isinstance(v, dict) and nc.AUDITORIA in v and nc._jid(j):
            jids.add(nc._jid(j))
    for c in mapa.get("conversas") or []:
        if not isinstance(c, dict) or (c.get("tipo") or "privada") != "privada" or not nc._jid(c.get("jid")):
            continue
        marcada = str(c.get("nao_contatar")).lower() in nc.SIM or nc.AUDITORIA in c
        painel = None
        if c.get("pasta"):
            try:
                painel = nc._ficha(raiz, [c], None, SUFIXO_PROSPECT)
            except ValueError:
                painel = None
        if painel:
            fm = comercial.ficha(painel.read_text("utf-8")) or {}
            if str(fm.get("nao_contatar")).lower() in nc.SIM:
                marcada = True
                fichas_alcancadas.add(painel.resolve())
        if marcada:
            jids.add(nc._jid(c["jid"]))
    soltas = []
    for base in (raiz / "clientes", raiz / "30-comercial" / "assessoria-prospects"):
        for painel in sorted(base.glob("*/PAINEL.md")) if base.is_dir() else ():
            fm = comercial.ficha(painel.read_text("utf-8")) or {}
            if str(fm.get("nao_contatar")).lower() in nc.SIM and painel.resolve() not in fichas_alcancadas:
                soltas.append(painel.parent.relative_to(raiz).as_posix())
    return sorted(jids), soltas


def conferir(raiz, dados):
    """[(alvo, [faltas])] só dos divergentes; o mesmo contato visto por dois JIDs entra uma vez."""
    jids, soltas = candidatos(raiz, dados)
    divergentes, vistos = [], set()
    for j in jids:
        if j in vistos:
            continue
        try:
            _, mapa = nc.ler_json(raiz / "40-operacao-rotinas" / "ferramentas" / "evolution" / "mapa.json")
            _, etiquetas = nc.ler_json(dados / "etiquetas.json", opcional=True)
            import acoes_do_painel as painel
            identidade, _ = nc._identidade(j, mapa, etiquetas, painel._variantes)
            vistos |= identidade
            faltas = nc.executar(SimpleNamespace(raiz=raiz, dados=dados, jid=j, ficha=None, conferir=True))
        except (OSError, ValueError) as exc:
            faltas = [f"leitura: {exc}"]
        if faltas:
            divergentes.append((_final(j), faltas))
    divergentes += [(f"ficha {p.split('/')[-1][:3]}…", ["ficha marcada sem conversa no mapa"]) for p in soltas]
    return divergentes


def mensagem(divergentes):
    linhas = [f"• {alvo}: {'; '.join(f)}" for alvo, f in divergentes]
    return "\n".join(["Não contatar: marca divergente entre as camadas (opt-out, mapa, ficha).", *linhas,
                      "Corrige com nao_contatar.py --motivo/--quem (grava as três); a conferência é --conferir."])[:3900]


def passada(raiz, dados, saida, agora, enviar):
    divergentes = conferir(raiz, dados)
    assinatura = hashlib.sha256(json.dumps(divergentes, ensure_ascii=False).encode()).hexdigest()[:16]
    estado_p = saida / "nao-contatar.json"
    try:
        anterior = json.loads(estado_p.read_text("utf-8"))
    except (OSError, ValueError):
        anterior = {}
    avisada = anterior.get("avisada")
    hora = agora.hour
    if divergentes and avisada != assinatura and not (hora >= SILENCIO[0] or hora < SILENCIO[1]):
        if enviar(mensagem(divergentes)):
            avisada = assinatura
    if not divergentes:
        avisada = None   # voltou a bater: a próxima divergência avisa de novo
    estado = dict(em=agora.isoformat(timespec="seconds"), divergentes=divergentes, assinatura=assinatura,
                  avisada=avisada)
    tmp = estado_p.with_suffix(".tmp")
    tmp.write_text(json.dumps(estado, ensure_ascii=False, indent=1), "utf-8")
    tmp.replace(estado_p)
    return divergentes


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raiz", type=Path, default=FERRAMENTAS.parent.parent)
    ap.add_argument("--dados", type=Path, required=True)
    ap.add_argument("--saida", type=Path, required=True)
    ap.add_argument("--sem-envio", action="store_true", help="só confere e imprime")
    a = ap.parse_args()
    from vigia_rotinas import BRT
    agora = datetime.now(BRT)
    try:
        if a.sem_envio:
            d = conferir(a.raiz.resolve(), a.dados.resolve())
        else:
            d = passada(a.raiz.resolve(), a.dados.resolve(), a.saida, agora,
                        _enviar_nao_contatar())
    except Exception as exc:  # noqa: BLE001  (a passada do vigia segue)
        print(f"não contatar: conferência indisponível ({type(exc).__name__}: {exc})")
        return 0
    print("não contatar: camadas iguais" if not d else f"não contatar: {len(d)} divergente(s)")
    for alvo, f in d:
        print(f"  {alvo}: {'; '.join(f)}")
    return 0


def _enviar_nao_contatar():
    """A mesma rota interna do aviso do vigia, com origem própria."""
    import re
    sys.path.insert(0, str(FERRAMENTAS / "evolution"))
    import _comum
    env = _comum.ler_env()
    numeros = sorted({re.sub(r"\D", "", x) for x in (env.get("COMANDANTE") or "").split(",") if re.sub(r"\D", "", x)})

    def enviar(texto):
        if not numeros:
            return False
        try:
            st, _ = _comum.mensageiro(env, "POST", "/fila/interno", {"para": numeros[0], "texto": texto,
                                                                     "origem": "vigia-nao-contatar",
                                                                     "por": "conferir_nao_contatar.py"})
        except Exception:  # noqa: BLE001
            return False
        return st == 201
    return enviar


if __name__ == "__main__":
    raise SystemExit(main())
