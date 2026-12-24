#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gate-idade-meta.py — teto de idade rígido em toda campanha da própria operação na Meta, mecanizado.

Tipo: ferramenta · gate (00-core/TAXONOMIA-DE-ARTEFATOS.md)
Alçada {{OPERADOR}}. Regra: `00-core/POLITICAS-DE-DECISAO.md` §6.
O porquê: acima do teto, o público tem mais dificuldade de entender a oferta ou de querê-la, ou a lê como
promessa mágica. E a faixa de idade do Público Advantage+ é só sugestão (age_max rígido padrão 65): sem teto
rígido, a entrega escorre para 65+.

Hook PreToolUse do Claude Code (.claude/settings.json, matcher mcp__claude_ai_Facebook__.*), em QUALQUER sessão:
  numa conta de anúncio da própria operação (CONTAS), NEGA
    · ads_create_ad_set / ads_boost_ig_post sem `targeting`, sem `age_max` rígido, com `age_max` > TETO,
      com `age_range` acima de TETO, ou com Público Advantage+ ligado (sob ele a idade máxima vira sugestão);
    · ads_update_entity cujo `fields.targeting` traga qualquer desses defeitos (edição sem targeting passa).
  Conta de cliente passa sempre: o teto é da operação, não do cliente.
Passa sem escrever nada. GATE_IDADE_META=0 desliga (só com a palavra do {{OPERADOR}}).

Configurar: em CONTAS, troque o marcador pelo id (sem `act_`) de cada conta de anúncio da sua operação.

Teste sem hook:
  python3 -X utf8 gate-idade-meta.py --testar
"""
import json, os, sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

TETO = 40
CONTAS = {"{{META_CONTA_DA_CASA}}"}  # ids das contas de anúncio da própria operação, sem act_
CRIA = ("ads_create_ad_set", "ads_boost_ig_post")
EDITA = ("ads_update_entity",)


def _json(v):
    if isinstance(v, str):
        try:
            return json.loads(v)
        except ValueError:
            return None
    return v


def defeito(t):
    """Devolve o motivo de reprovação do targeting, ou None."""
    if not isinstance(t, dict):
        return "sem targeting: a Meta abre até 65+"
    amax = t.get("age_max")
    faixa = t.get("age_range")
    if isinstance(faixa, (list, tuple)) and len(faixa) == 2:
        try:
            if int(faixa[1]) > TETO:
                return f"age_range {faixa} passa de {TETO}"
        except (TypeError, ValueError):
            pass
    if amax is None:
        return "sem age_max rígido (age_range sozinho é sugestão; o padrão é 65)"
    try:
        if int(amax) > TETO:
            return f"age_max {amax} passa de {TETO}"
    except (TypeError, ValueError):
        return f"age_max ilegível: {amax!r}"
    aut = t.get("targeting_automation") or {}
    if isinstance(aut, dict) and str(aut.get("advantage_audience", "")) == "1":
        return "Público Advantage+ ligado: a idade máxima vira sugestão"
    return None


def avaliar(tool, entrada):
    nome = tool.rsplit("__", 1)[-1]
    if nome not in CRIA + EDITA:
        return None
    if str(entrada.get("ad_account_id", "")).replace("act_", "") not in CONTAS:
        return None
    if nome in CRIA:
        return defeito(_json(entrada.get("targeting")))
    campos = _json(entrada.get("fields")) or {}
    if isinstance(campos, dict) and "targeting" in campos:
        return defeito(_json(campos["targeting"]))
    return None


def negar(motivo):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                      "permissionDecisionReason":
                          f"Gate de idade (POLITICAS §6): toda campanha da operação tem teto de "
                          f"{TETO} anos, rígido. {motivo}. Mande targeting com age_max <= {TETO} e "
                          f"targeting_automation.advantage_audience = 0 (advantage_audience_off_reason: "
                          f"HARD_AGE_REQUIREMENT)."}}, ensure_ascii=False))


def testar():
    c = next(iter(CONTAS))
    ok = {"age_min": 25, "age_max": 40, "targeting_automation": {"advantage_audience": 0}}
    casos = [
        ("ads_create_ad_set", {"ad_account_id": c, "targeting": json.dumps(ok)}, False),
        ("ads_create_ad_set", {"ad_account_id": c, "targeting": json.dumps({**ok, "age_max": 45})}, True),
        ("ads_create_ad_set", {"ad_account_id": c, "targeting": json.dumps({"age_range": [25, 40]})}, True),
        ("ads_create_ad_set", {"ad_account_id": c, "targeting": json.dumps({**ok, "targeting_automation": {"advantage_audience": 1}})}, True),
        ("ads_create_ad_set", {"ad_account_id": c}, True),
        ("ads_boost_ig_post", {"ad_account_id": c}, True),
        ("ads_update_entity", {"ad_account_id": c, "fields": json.dumps({"targeting": {**ok, "age_max": 65}})}, True),
        ("ads_update_entity", {"ad_account_id": c, "fields": json.dumps({"targeting": ok})}, False),
        ("ads_update_entity", {"ad_account_id": c, "fields": json.dumps({"name": "x"})}, False),
        ("ads_create_ad_set", {"ad_account_id": "000000000000000", "targeting": "{}"}, False),  # conta de cliente
        ("ads_get_ad_entities", {"ad_account_id": c}, False),
    ]
    falhas = 0
    for tool, ent, espera in casos:
        r = avaliar("mcp__claude_ai_Facebook__" + tool, ent)
        bom = (r is not None) == espera
        falhas += not bom
        print(("✅" if bom else "❌"), tool, "→", r or "passa")
    print("falhas:", falhas)
    return 1 if falhas else 0


def main():
    if "--testar" in sys.argv:
        sys.exit(testar())
    if os.environ.get("GATE_IDADE_META") == "0":
        return
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return
    motivo = avaliar(payload.get("tool_name", ""), payload.get("tool_input", {}) or {})
    if motivo:
        negar(motivo)


if __name__ == "__main__":
    main()
