#!/usr/bin/env python3
"""R6 · Planilha de entregas → ops.entrega (manual: 70-sistema/rotinas/R6-SYNC-SUPABASE.md).

A planilha é a fonte. A cada rodada, o banco recebe a cópia inteira da aba
(ops.substituir_entregas), então linha apagada ou editada na planilha some ou
muda no banco também.

    python planilha_entregas.py                 lê o Google Sheets e grava no banco
    python planilha_entregas.py --csv a.csv     lê um CSV e só mostra (não grava)
"""
import csv
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ENV = Path("/opt/qxfabe/.env")


def carregar_env():
    if ENV.exists():
        for linha in ENV.read_text(encoding="utf-8").splitlines():
            if "=" in linha and not linha.lstrip().startswith("#"):
                k, v = linha.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def ler_sheets(aba):
    from google.oauth2 import service_account
    from google.auth.transport.requests import AuthorizedSession

    cred = service_account.Credentials.from_service_account_info(
        json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"]),
        scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"],
    )
    url = (f"https://sheets.googleapis.com/v4/spreadsheets/"
           f"{os.environ['GOOGLE_SHEETS_ID_ENTREGAS']}/values/{aba}")
    r = AuthorizedSession(cred).get(url, params={"valueRenderOption": "FORMATTED_VALUE"}, timeout=60)
    r.raise_for_status()
    return r.json().get("values", [])


def ler_csv(caminho):
    with open(caminho, encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))


def data_br(texto):
    texto = (texto or "").strip()
    for fmt in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto, fmt).date().isoformat()
        except ValueError:
            pass
    return None


def numero_br(texto):
    texto = re.sub(r"[^\d,.-]", "", texto or "")
    if not texto:
        return None
    if "," in texto or re.fullmatch(r"-?\d{1,3}(\.\d{3})+", texto):
        texto = texto.replace(".", "").replace(",", ".")  # 1.200 e 1.200,50 no padrão brasileiro
    try:
        return float(texto)
    except ValueError:
        return None


def montar(linhas, mapa):
    cab = mapa["linha_cabecalho"]
    if len(linhas) < cab:
        raise ValueError("aba vazia")
    cabecalho = [c.strip().lower() for c in linhas[cab - 1]]
    idx = {}
    for campo, coluna in mapa["colunas"].items():
        if coluna.strip().lower() in cabecalho:
            idx[campo] = cabecalho.index(coluna.strip().lower())
    if len(idx) != len(mapa["colunas"]):
        raise ValueError("planilha incompleta: confira as colunas configuradas")
    identidades = set()
    status_map = {k.lower(): v for k, v in mapa["status"].items()}
    saida, ignoradas = [], []
    for n, linha in enumerate(linhas[cab:], start=cab + 1):
        val = lambda campo: (linha[idx[campo]].strip() if campo in idx and idx[campo] < len(linha) else "")
        cliente = val("cliente")
        if not cliente:
            if any(c.strip() for c in linha):
                raise ValueError(f"linha {n} sem cliente")
            continue
        st_txt = val("status").lower()
        status = status_map.get(st_txt)
        if status is None:
            raise ValueError(f"status desconhecido na linha {n}")
        for campo in ("data_prevista", "data_saida"):
            if val(campo) and not data_br(val(campo)):
                raise ValueError(f"data inválida na linha {n}")
        identidade = tuple(val(k).strip().casefold() for k in mapa["colunas"])
        if identidade in identidades:
            raise ValueError(f"linha repetida na planilha: {n}")
        identidades.add(identidade)
        if val("quantidade") and not re.fullmatch(r"(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?|\d+\.\d+", val("quantidade")):
            raise ValueError(f"quantidade inválida na linha {n}")
        saida.append({
            "cliente": cliente,
            "produto": val("produto") or None,
            "quantidade": numero_br(val("quantidade")),
            "data_prevista": data_br(val("data_prevista")),
            "data_saida": data_br(val("data_saida")),
            "status": status,
            "contato": val("contato") or None,
            "localizacao": val("localizacao") or None,
            "origem_ref": f"{mapa['aba']}!{n}",
        })
    if not saida:
        raise ValueError("planilha sem entregas: cópia anterior preservada")
    return saida, ignoradas


def gravar(entregas, avisos):
    import requests

    url = os.environ["SUPABASE_URL"].rstrip("/")
    chave = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    h = {"apikey": chave, "Authorization": f"Bearer {chave}", "Content-Type": "application/json"}
    r = requests.post(f"{url}/rest/v1/rpc/substituir_entregas",
                      headers={**h, "Content-Profile": "ops"},
                      json={"linhas": entregas}, timeout=60)
    r.raise_for_status()
    return r.json()


def main():
    mapa = json.loads((AQUI / "planilha_entregas.json").read_text(encoding="utf-8"))
    if len(sys.argv) == 3 and sys.argv[1] == "--csv":
        entregas, avisos = montar(ler_csv(sys.argv[2]), mapa)
        print(json.dumps(entregas, ensure_ascii=False, indent=1))
        print(*avisos, sep="\n", file=sys.stderr)
        return
    import fcntl
    with open("/opt/qxfabe/logs/planilha.lock", "a") as trava:
        fcntl.flock(trava, fcntl.LOCK_EX)
        atualizar(mapa)


def atualizar(mapa):
    carregar_env()
    import requests
    status, n, entregas = "erro", None, []
    try:
        entregas, avisos = montar(ler_sheets(mapa["aba"]), mapa)
        n = gravar(entregas, avisos)
        status = "ok"
    finally:
        url = os.environ["SUPABASE_URL"].rstrip("/")
        chave = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
        requests.post(url + "/rest/v1/ingestao", headers={"apikey": chave, "Authorization": "Bearer " + chave,
                      "Content-Profile":"ops"}, json={"rotina":"R6","fonte":"planilha_entregas",
                      "status":status,"lidas":len(entregas),"novas":n}, timeout=60).raise_for_status()
    print(f"{datetime.now():%d/%m/%Y %H:%M} · {n} entregas gravadas", *avisos, sep="\n")


if __name__ == "__main__":
    main()
