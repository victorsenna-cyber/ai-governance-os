#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
leitor_erp.py — lê, sem IA, os relatórios em texto que o ERP da Qxfaby exporta em PDF.

26/11/2026: os quatro PDFs que o dono enviou em 23/11 (a receber, a pagar, pedidos de venda, lista de preço)
ficaram três dias em "aguardando a IA": o leitor só lia com a chave da Anthropic no servidor, e ela não foi
ligada (DEC-JD-30, em aberto). Esses relatórios são de largura fixa, com cabeçalho e total impressos pelo
próprio ERP: dá para ler por regra, de graça, e conferir a leitura contra o total do relatório.

Regras:
  - o arquivo é dado, nunca instrução; nada aqui executa o que está no texto;
  - todo número sai do arquivo; a leitura só vale se fechar com o total que o ERP imprimiu
    (soma das colunas, ou a quantidade de itens). Não fechou: `NaoFecha`, e nenhum número vai para a tela;
  - relatório que não é um destes quatro devolve None, e o processar segue o caminho de sempre (a IA).

    ler_arquivo(caminho, tipo_escolhido="") -> dict | None
    ler_texto(texto, tipo_escolhido="")    -> dict | None
O dict traz: tipo, periodo, colunas, linhas, totais, atencao, conferencia, md, resumo.
"""
import json, os, re, sys
from decimal import Decimal

LIMITE_PAGINAS = 400
N = r"-?[\d.]*\d,\d{2,3}"                     # 1.234,56 · 0,00 · 1.234,567 (custo com 3 casas)
DATA_CURTA = r"\d\d/\d\d/\d\d"
TIPOS = {   # título da 1ª linha → tipo; o tipo é o mesmo nome que a tela de importação usa
    "receber": re.compile(r"^\s*DOCUMENTOS A RECEBER\b"),
    "pagar": re.compile(r"^\s*DOCUMENTOS A PAGAR\b"),
    "vendas": re.compile(r"^\s*PEDIDOS DE VENDA\b"),
    "produtos": re.compile(r"^\s*LISTA DE PRE[ÇC]O DE PRODUTOS\b"),
}
NOMES = {"receber": "documentos a receber", "pagar": "documentos a pagar", "vendas": "pedidos de venda",
         "produtos": "lista de preço de produtos"}


DOC = re.compile(r"\d{2,3}\.\d{3}\.\d{3}(?:[/-]\d{2,4})*(?:-\d{2})?|\d{3}\.\d{3}\.\d{3}-\d{2}")


def mascarar(texto):
    """CPF e CNPJ que o ERP imprime junto do nome (regra 4 do prompt-leitura.md) saem como ***."""
    return DOC.sub("***", texto or "").strip()


class NaoFecha(ValueError):
    """A leitura não bate com o total que o próprio relatório imprimiu."""


def num(s):
    s = s.strip()
    return Decimal(s.replace(".", "").replace(",", ".")) if s else Decimal(0)


def data(s):
    d, m, a = s.strip().split("/")
    return f"{2000 + int(a) if len(a) == 2 else int(a):04d}-{int(m):02d}-{int(d):02d}"


def f2(v):
    return float(Decimal(v).quantize(Decimal(".01")))


def brl(v):
    s = f"{Decimal(v).quantize(Decimal('.01')):,.2f}"
    return "R$ " + s.replace(",", "_").replace(".", ",").replace("_", ".")


def cabecalho(linhas):
    """Período e data de emissão do relatório, da 1ª página."""
    per, emitido = None, None
    for l in linhas[:6]:
        m = re.search(r"PER[IÍ]ODO(?: DE)?:?\s+(\d\d/\d\d/\d{4})\s+[Aa]\s+(\d\d/\d\d/\d{4})", l, re.I)
        if m and not per:
            per = {"de": data(m.group(1)), "ate": data(m.group(2))}
        m = re.search(r"DATA\.*:\s*(\d\d/\d\d/\d{4})", l)
        if m and not emitido:
            emitido = data(m.group(1))
    return per, emitido


def e_cabecalho_de_pagina(l):
    return bool(re.match(r"^\s*(-{20,}|PAGINA:|DOCUMENTOS A (RECEBER|PAGAR)|ORDENADO POR|POR DATA DE VENCIMENTO|"
                         r"QXFABE PRE-QXMOLDS|PEDIDOS DE VENDA|GERAL\s|LISTA DE PRE)", l)) or \
        bool(re.search(r"(HORA|DATA)\.\.:", l))


# ── a receber ────────────────────────────────────────────────────────────────────────────────────
COL_RECEBER = ["valor_capital", "acrescimo", "desconto", "capital_recebido", "acrescimo_recebido",
               "desconto_concedido", "receber_atual", "total_recebido"]


def _receber(linhas, emitido):
    saida, ignoradas, total, extras = [], 0, None, {}
    ini = re.compile(rf"^(\d{{5}})-(.{{11}}) (\S+)\s+(\S+)\s+({DATA_CURTA}) ({DATA_CURTA})\s(.*)$")
    for l in linhas:
        m = ini.match(l)
        if m:
            resto = m.group(7).split()
            nums, antes = resto[-8:], resto[:-8]
            if len(nums) != 8 or not all(re.fullmatch(N, x) for x in nums) or len(antes) not in (2, 3):
                ignoradas += 1; continue
            prev = data(antes[0]) if len(antes) == 3 else None
            saida.append(dict(cliente_codigo=m.group(1), cliente=mascarar(m.group(2)), tipo_documento=m.group(3),
                              documento=m.group(4), emissao=data(m.group(5)), vencimento=data(m.group(6)),
                              previsao=prev, atraso_dias=int(antes[-2]), portador=antes[-1],
                              **{c: f2(num(v)) for c, v in zip(COL_RECEBER, nums)}))
            continue
        m = re.search(rf"Total geral:\s+((?:{N}\s*){{8}})$", l.strip())
        if m:
            total = [num(x) for x in m.group(1).split()]; continue
        m = re.match(rf"^\s*Total (a vencer|vencidos|acr[ée]scimo)\.*:\s*({N})", l)
        if m:
            extras[m.group(1).replace("é", "e")] = num(m.group(2)); continue
        if l.strip() and not e_cabecalho_de_pagina(l) and not re.match(r"^\s*(Cliente \(|Capital\s|\*\w+\s*$)", l.strip()):
            ignoradas += 1
    if total is None:
        raise NaoFecha("o relatório a receber não trouxe o Total geral")
    somas = [sum((Decimal(str(r[c])) for r in saida), Decimal(0)) for c in COL_RECEBER]
    if somas != total:
        raise NaoFecha("a soma das linhas não fecha com o Total geral do relatório a receber")
    hoje = emitido or "9999-12-31"
    # a definição do ERP (conferida em 26/11 contra o relatório real): vencido é ATR > 0, e os "Total a vencer" e
    # "Total vencidos" do rodapé são capital em aberto (capital − capital recebido); o acréscimo vem à parte
    aberto = lambda r: Decimal(str(r["valor_capital"])) - Decimal(str(r["capital_recebido"]))
    vencidos_bruto = [r for r in saida if r["atraso_dias"] > 0]
    a_vencer_bruto = [r for r in saida if r["atraso_dias"] <= 0]
    cap_vencido_bruto = sum((aberto(r) for r in vencidos_bruto), Decimal(0))
    cap_a_vencer_bruto = sum((aberto(r) for r in a_vencer_bruto), Decimal(0))
    for chave, conta in (("vencidos", cap_vencido_bruto), ("a vencer", cap_a_vencer_bruto), ("acrescimo", somas[1])):
        if chave in extras and extras[chave] != conta:
            raise NaoFecha(f"o Total {chave} do rodapé não fecha com as linhas do relatório a receber")
    for r in saida:
        bancario = r["cliente_codigo"] in ("00105", "01244") or r["tipo_documento"] == "CAR"
        r["tipo_exclusao"] = "credito_bancario" if bancario else None
    operacionais = [r for r in saida if not r["tipo_exclusao"]]
    excluidos = [r for r in saida if r["tipo_exclusao"] == "credito_bancario"]
    vencidos = [r for r in operacionais if r["atraso_dias"] > 0]
    a_vencer = [r for r in operacionais if r["atraso_dias"] <= 0]
    cap_vencido = sum((aberto(r) for r in vencidos), Decimal(0))
    cap_a_vencer = sum((aberto(r) for r in a_vencer), Decimal(0))
    acresc_venc = sum((Decimal(str(r["acrescimo"])) for r in vencidos), Decimal(0))
    em_aberto_op = sum((Decimal(str(r["receber_atual"])) for r in operacionais), Decimal(0))
    recebido_op = sum((Decimal(str(r["total_recebido"])) for r in operacionais), Decimal(0))
    val_excl = sum((Decimal(str(r["receber_atual"])) for r in excluidos), Decimal(0))
    cap_excl = sum((aberto(r) for r in excluidos), Decimal(0))
    totais = {"em_aberto": f2(em_aberto_op), "titulos": len(operacionais), "vencido": f2(cap_vencido),
              "acrescimo_dos_vencidos": f2(acresc_venc), "a_vencer": f2(cap_a_vencer),
              "titulos_vencidos": len(vencidos), "recebido": f2(recebido_op),
              "excluidos_credito_bancario": len(excluidos), "valor_excluido_credito_bancario": f2(val_excl),
              "capital_excluido_credito_bancario": f2(cap_excl), "erp_em_aberto_bruto": f2(somas[6]),
              "erp_titulos_bruto": len(saida)}
    for k, v in extras.items():
        totais["erp_total_" + k.replace(" ", "_")] = f2(v)
    atencao = []
    if vencidos:
        atencao.append(f"{len(vencidos)} título(s) vencido(s): {brl(cap_vencido)} de capital + {brl(acresc_venc)} de acréscimo (Qxdonó, Qxfinz)")
    numeros = [f"Em aberto (com acréscimo): {brl(em_aberto_op)} em {len(operacionais)} título(s)",
               f"Vencido: {brl(cap_vencido)} de capital em {len(vencidos)} título(s), mais {brl(acresc_venc)} de acréscimo",
               f"A vencer: {brl(cap_a_vencer)}"]
    if excluidos:
        numeros.append(f"Filtrados (crédito/retorno de bancos e cooperativas): {len(excluidos)} título(s) · {brl(val_excl)} (bruto no ERP: {brl(somas[6])} em {len(saida)} título(s))")
    em7 = _vence_em(operacionais, hoje, "receber_atual")
    if em7 is not None:
        numeros.append(f"Vence em 7 dias: {brl(em7)}")
    resumo = f"a receber {brl(em_aberto_op)} · {brl(totais['vencido'])} vencidos em {len(vencidos)} títulos"
    if excluidos:
        resumo += f" ({len(excluidos)} crédito(s) bancário(s) filtrado(s))"
    return saida, ignoradas, totais, atencao, numeros, resumo, ["cliente_codigo", "cliente", "tipo_documento", "documento",
           "emissao", "vencimento", "previsao", "atraso_dias", "portador"] + COL_RECEBER + ["tipo_exclusao"]


def _vence_em(linhas, hoje, campo, dias=7):
    if hoje == "9999-12-31":
        return None
    import datetime
    fim = (datetime.date.fromisoformat(hoje) + datetime.timedelta(days=dias)).isoformat()
    return sum((Decimal(str(r[campo])) for r in linhas if hoje <= r["vencimento"] <= fim), Decimal(0))


# ── a pagar ──────────────────────────────────────────────────────────────────────────────────────
COL_PAGAR = ["valor_documento", "valor_pago", "acrescimo", "desconto", "valor_pagar"]


def _pagar(linhas, emitido):
    cab = next((l for l in linhas if re.match(r"^\s*EMP\s+FORNECEDOR\s", l)), "")
    pos = cab.find("TIPO") if cab else 40
    saida, ignoradas, total = [], 0, None
    resto_re = re.compile(rf"^(\S+)\s+(\d+)\s+(\S.*?)\s+({DATA_CURTA}) ({DATA_CURTA})\s*(-?\d+)\s+(\S+)\s+"
                          rf"({N})\s+({N})\s+({N})\s+({N})\s+({N})\s*(\S?)\s*$")
    for l in linhas:
        m = re.match(r"^(\d{2})\s+(\d{5})-", l)
        if m and len(l) > pos:
            r = resto_re.match(l[pos:].lstrip())
            if not r:
                ignoradas += 1; continue
            saida.append(dict(empresa=m.group(1), fornecedor_codigo=m.group(2), fornecedor=mascarar(l[m.end():pos]),
                              tipo=r.group(1), portador=r.group(2), documento=r.group(3), emissao=data(r.group(4)),
                              vencimento=data(r.group(5)), atraso_dias=int(r.group(6)), classificacao=r.group(7),
                              **{c: f2(num(v)) for c, v in zip(COL_PAGAR, r.groups()[7:12])}, em_maos=r.group(13) or ""))
            continue
        m = re.search(rf"TOTAL GERAL\s+((?:{N}\s*){{5}})$", l.strip())
        if m:
            total = [num(x) for x in m.group(1).split()]; continue
        if l.strip() and not e_cabecalho_de_pagina(l) and not re.match(r"^\s*(EMP\s+FORNECEDOR|\(\*\))", l):
            ignoradas += 1
    if total is None:
        raise NaoFecha("o relatório a pagar não trouxe o TOTAL GERAL")
    somas = [sum((Decimal(str(r[c])) for r in saida), Decimal(0)) for c in COL_PAGAR]
    if somas != total:
        raise NaoFecha("a soma das linhas não fecha com o TOTAL GERAL do relatório a pagar")
    hoje = emitido or "9999-12-31"
    vencidos = [r for r in saida if r["atraso_dias"] > 0]          # ATR > 0, a mesma régua do a receber
    vencido = sum((Decimal(str(r["valor_pagar"])) for r in vencidos), Decimal(0))
    totais = {"a_pagar": f2(somas[4]), "titulos": len(saida), "vencido": f2(vencido), "titulos_vencidos": len(vencidos),
              "pago": f2(somas[1])}
    atencao = [f"{len(vencidos)} conta(s) vencida(s), {brl(vencido)} a pagar (Qxdonó, Qxfinz)"] if vencidos else []
    numeros = [f"A pagar: {brl(somas[4])} em {len(saida)} título(s)", f"Vencido: {brl(vencido)} em {len(vencidos)} título(s)"]
    em7 = _vence_em(saida, hoje, "valor_pagar")
    if em7 is not None:
        numeros.append(f"Vence em 7 dias: {brl(em7)}")
    resumo = f"a pagar {brl(somas[4])} · {brl(vencido)} vencidos em {len(vencidos)} títulos"
    return saida, ignoradas, totais, atencao, numeros, resumo, ["empresa", "fornecedor_codigo", "fornecedor", "tipo",
           "portador", "documento", "emissao", "vencimento", "atraso_dias", "classificacao"] + COL_PAGAR + ["em_maos"]


# ── pedidos de venda ─────────────────────────────────────────────────────────────────────────────
def _vendas(linhas, emitido):
    cab = next((l for l in linhas if re.match(r"^\s*Data\s+N", l)), "")
    nomes = ["Cliente", "Usuário", "Condição", "Vendedor", "Tipo pedido", "Situação"]
    pos = [cab.find(n) for n in nomes]
    if not cab or min(pos) < 0 or pos != sorted(pos):
        raise NaoFecha("o cabeçalho dos pedidos de venda mudou")
    ini = re.compile(r"^(\d\d/\d\d/\d{4})\s+(\d+)\s+(?:(\d+)\s+)?(\d{5})-")
    fim = re.compile(rf"\s({N})\s+({N})\s+({N})\s*$")
    saida, ignoradas, total = [], 0, None
    for l in linhas:
        m = ini.match(l)
        if m:
            f = fim.search(l)
            if not f or f.start() < pos[5]:
                ignoradas += 1; continue
            corte = pos[1:] + [f.start()]
            texto = [l[a:b].strip() for a, b in zip([m.end()] + pos[1:], corte)]
            saida.append(dict(data=data(m.group(1)), pedido=m.group(2), nota=m.group(3) or "", cliente_codigo=m.group(4),
                              cliente=mascarar(texto[0]), usuario=texto[1], condicao=texto[2], vendedor=texto[3], tipo_pedido=texto[4],
                              situacao=texto[5], frete=f2(num(f.group(1))), issqn_retido=f2(num(f.group(2))),
                              total=f2(num(f.group(3)))))
            continue
        m = re.match(rf"^\s*Total\s*:\s*((?:{N}\s*){{1,3}})$", l)
        if m:
            total = [num(x) for x in m.group(1).split()]; continue
        if l.strip() and not e_cabecalho_de_pagina(l) and not re.match(r"^\s*Data\s+N", l):
            ignoradas += 1
    if total is None:
        raise NaoFecha("os pedidos de venda não trouxeram o Total")
    somas = {c: sum((Decimal(str(r[c])) for r in saida), Decimal(0)) for c in ("frete", "issqn_retido", "total")}
    # o Total do ERP imprime só as colunas com valor (frete e total; o ISSQN zerado sai em branco): o último é
    # sempre o Total, e cada um dos outros tem de ser a soma de uma das outras colunas
    if total[-1] != somas["total"] or any(x not in (somas["frete"], somas["issqn_retido"]) for x in total[:-1]):
        raise NaoFecha("a soma dos pedidos não fecha com o Total do relatório")
    por_sit = {}
    for r in saida:
        s = por_sit.setdefault(r["situacao"] or "(sem situação)", [0, Decimal(0)])
        s[0] += 1; s[1] += Decimal(str(r["total"]))
    por_cli = {}
    for r in saida:
        por_cli[r["cliente"]] = por_cli.get(r["cliente"], Decimal(0)) + Decimal(str(r["total"]))
    maiores = sorted(por_cli.items(), key=lambda x: -x[1])[:5]
    datas = sorted(r["data"] for r in saida)
    totais = {"pedidos": len(saida), "valor": f2(somas["total"]), "frete": f2(somas["frete"]),
              "por_situacao": {k: {"pedidos": v[0], "valor": f2(v[1])} for k, v in sorted(por_sit.items())},
              "maiores_clientes": [{"cliente": c, "valor": f2(v)} for c, v in maiores],
              "primeiro_pedido": datas[0] if datas else None, "ultimo_pedido": datas[-1] if datas else None}
    numeros = [f"Pedidos: {len(saida)} · {brl(somas['total'])}"]
    numeros += [f"{k}: {v[0]} · {brl(v[1])}" for k, v in sorted(por_sit.items(), key=lambda x: -x[1][1])[:4]]
    numeros.append("Maiores clientes: " + "; ".join(f"{c} {brl(v)}" for c, v in maiores[:3]))
    resumo = f"vendas {brl(somas['total'])} em {len(saida)} pedidos"
    return saida, ignoradas, totais, [], numeros, resumo, ["data", "pedido", "nota", "cliente_codigo", "cliente", "usuario",
           "condicao", "vendedor", "tipo_pedido", "situacao", "frete", "issqn_retido", "total"]


# ── lista de preço ───────────────────────────────────────────────────────────────────────────────
COL_PRODUTOS = ["ct_fabrica", "ct_nota", "ct_rep", "ct_medio", "ct_final", "pct_aumento", "margem_lucro", "preco_venda"]


def _produtos(linhas, emitido):
    cab = next((l for l in linhas if re.match(r"^\s*C[ÓO]DIGO\s+PRODUTO", l)), "")
    pos_ref = cab.find("REFER") if cab else -1
    fim = re.compile(r"\s+" + r"\s+".join([f"({N})"] * 8) + r"\s*$")
    saida, ignoradas, esperado = [], 0, None
    for l in linhas:
        m = re.match(r"^(\d{6})(\*?)\s", l)
        if m:
            f = fim.search(l)
            if not f:
                ignoradas += 1; continue
            meio = l[m.end():f.start()]
            corte = pos_ref - m.end() if pos_ref > m.end() and len(meio) > pos_ref - m.end() else len(meio)
            saida.append(dict(codigo=m.group(1), condicional=bool(m.group(2)), produto=meio[:corte].strip(),
                              referencia=meio[corte:].strip(), **{c: float(num(v)) for c, v in zip(COL_PRODUTOS, f.groups())}))
            continue
        m = re.match(r"^\s*Quantidade de itens listados:\s*(\d+)", l)
        if m:
            esperado = int(m.group(1)); continue
        if l.strip() and not e_cabecalho_de_pagina(l) and not re.match(r"^\s*(C[ÓO]DIGO\s+PRODUTO|'\*')", l):
            ignoradas += 1
    if esperado is None:
        raise NaoFecha("a lista de preço não trouxe a quantidade de itens")
    if esperado != len(saida):
        raise NaoFecha("a quantidade de itens lidos não fecha com a do relatório")
    sem_preco = [r for r in saida if not r["preco_venda"]]
    margem_neg = [r for r in saida if r["margem_lucro"] < 0]
    totais = {"itens": len(saida), "sem_preco_de_venda": len(sem_preco), "margem_negativa": len(margem_neg),
              "condicionais": sum(1 for r in saida if r["condicional"])}
    atencao = []
    if sem_preco:
        atencao.append(f"{len(sem_preco)} produto(s) sem preço de venda (Max)")
    if margem_neg:
        atencao.append(f"{len(margem_neg)} produto(s) com margem negativa (Qxdonó)")
    numeros = [f"Itens: {len(saida)}", f"Sem preço de venda: {len(sem_preco)}", f"Margem negativa: {len(margem_neg)}"]
    return saida, ignoradas, totais, atencao, numeros, f"lista de preço com {len(saida)} produtos", ["codigo", "condicional",
           "produto", "referencia"] + COL_PRODUTOS


LEITORES = {"receber": _receber, "pagar": _pagar, "vendas": _vendas, "produtos": _produtos}


def tipo_de(texto):
    primeira = next((l for l in texto.splitlines() if l.strip()), "")
    return next((t for t, r in TIPOS.items() if r.match(primeira)), None)


def ler_texto(texto, tipo_escolhido="", anterior=None):
    tipo = tipo_de(texto)
    if not tipo:
        return None
    linhas = texto.splitlines()
    periodo, emitido = cabecalho(linhas)
    dados, ignoradas, totais, atencao, numeros, resumo, colunas = LEITORES[tipo](linhas, emitido)
    escolhido = (tipo_escolhido or "").removeprefix("erp-")
    if escolhido and escolhido != tipo:
        atencao.insert(0, f"o arquivo foi enviado como «{tipo_escolhido}», mas é {NOMES[tipo]}; lido pelo que ele é")
    if ignoradas:
        atencao.append(f"{ignoradas} linha(s) fora do formato não entraram (a leitura fechou com o total mesmo assim)")
    if not periodo and dados:
        datas = sorted(r.get("vencimento") or r.get("data") or "" for r in dados if r.get("vencimento") or r.get("data"))
        periodo = {"de": datas[0], "ate": datas[-1]} if datas else None
    mudou = "primeira leitura deste tipo"
    if anterior:
        mudou = _comparar(tipo, totais, anterior)
    md = "\n".join([f"# {NOMES[tipo].capitalize()} (ERP)",
                    f"- Período: {periodo['de']} a {periodo['ate']}  ·  Linhas lidas: {len(dados)}" if periodo else f"- Linhas lidas: {len(dados)}",
                    "## Números", *[f"- {n}" for n in numeros],
                    "## O que mudou desde a última leitura", mudou,
                    "## Atenção", *([f"- {a}" for a in atencao] or ["nada fora do normal"]),
                    "## Como o arquivo veio",
                    f"PDF de texto do ERP ({NOMES[tipo]}), emitido em {emitido or 'data não impressa'}; lido pelo leitor fixo do servidor, "
                    f"sem IA. A leitura fecha com o total impresso pelo ERP." + (f" {ignoradas} linha(s) fora do formato." if ignoradas else ""),
                    ""])
    return {"tipo": tipo, "periodo": periodo, "emitido_em": emitido, "colunas": colunas, "linhas": dados, "totais": totais,
            "atencao": atencao, "conferencia": {"fecha_com_o_total_do_erp": True, "linhas_fora_do_formato": ignoradas},
            "leitor": "leitor_erp", "md": md, "resumo": resumo[:140]}


def _comparar(tipo, totais, anterior):
    chave = {"receber": "em_aberto", "pagar": "a_pagar", "vendas": "valor", "produtos": "itens"}[tipo]
    if tipo == "receber" and "erp_em_aberto_bruto" not in (anterior.get("totais") or {}):
        return "primeira leitura com exclusão dos créditos bancários"
    antes = (anterior.get("totais") or {}).get(chave)
    agora = totais.get(chave)
    if antes is None or agora is None:
        return "leitura anterior sem o mesmo total; comparação não feita"
    if tipo == "produtos":
        return f"itens: {antes} → {agora}"
    return f"{chave.replace('_', ' ')}: {brl(Decimal(str(antes)))} → {brl(Decimal(str(agora)))}"


def ler_arquivo(caminho, tipo_escolhido="", anterior=None):
    """None quando o arquivo não é PDF de texto de um destes relatórios. Levanta NaoFecha quando é, mas não fecha."""
    with open(caminho, "rb") as f:
        if f.read(5) != b"%PDF-":
            return None
    from pypdf import PdfReader                    # importado aqui: sem ele, o resto do processar segue de pé
    leitor = PdfReader(caminho)
    if len(leitor.pages) > LIMITE_PAGINAS:
        return None
    texto = "\n".join((p.extract_text() or "") for p in leitor.pages)
    return ler_texto(texto, tipo_escolhido, anterior)


def json_da_leitura(leitura):
    return json.dumps({k: v for k, v in leitura.items() if k not in ("md", "resumo")}, ensure_ascii=False, indent=1)


def ler_e_gravar(arquivo, tipo_escolhido, pasta_leituras, ident, anterior_json=None, tipos_autorizados=None):
    """O gancho do processar.py. Devolve ("lido", resumo), ("erro", motivo) ou None (não é relatório do ERP:
    segue o caminho da IA). Grava <ident>.md e <ident>.json em pasta_leituras, cada um por troca atômica."""
    anterior = None
    if anterior_json and os.path.exists(anterior_json):
        try:
            with open(anterior_json, encoding="utf-8") as f:
                anterior = json.load(f)
        except (OSError, ValueError):
            anterior = None
    try:
        leitura = ler_arquivo(arquivo, tipo_escolhido, anterior)
    except NaoFecha as e:
        return "erro", f"A leitura não fechou com o total do relatório: {e}. A Qxconsu foi avisada."
    except ImportError:
        sys.stderr.write("leitor_erp: falta o pypdf no servidor (apt install python3-pypdf)\n")
        return None
    except Exception as e:                                   # PDF que o pypdf não abre: a IA tenta
        sys.stderr.write(f"leitor_erp: {ident}: {type(e).__name__}\n")
        return None
    if leitura is None:
        return None
    if tipos_autorizados is not None and leitura["tipo"] not in tipos_autorizados:
        return "erro", "O tipo encontrado no arquivo não corresponde ao acesso e aos setores deste envio."
    for ext, conteudo in (("md", leitura["md"]), ("json", json_da_leitura(leitura))):
        destino = os.path.join(pasta_leituras, f"{ident}.{ext}")
        with open(destino + ".tmp", "w", encoding="utf-8") as f:
            f.write(conteudo)
        os.chmod(destino + ".tmp", 0o640)
        os.replace(destino + ".tmp", destino)
    return "lido", leitura["resumo"] or "Leitura pronta."
