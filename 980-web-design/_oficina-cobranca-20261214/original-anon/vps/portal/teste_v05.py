"""Executa a tela congelada de Hoje com respostas HTTP do portal e banco sintético.

Uso a partir desta pasta: python -B teste_v05.py (Node com jsdom no NODE_PATH).
"""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
from unittest.mock import patch

REVISAO = "a8e6679aff92e352359a1c19a401d1331febe523"
PASTA = Path(__file__).resolve().parent


def historico(nome):
    if "QXFABE_V05_DIR" in os.environ:
        return (Path(os.environ["QXFABE_V05_DIR"]) / nome).read_text(encoding="utf-8-sig")
    objeto = f"{REVISAO}:70-sistema/paineis/app/{nome}"
    return subprocess.check_output(["git", "show", objeto], cwd=PASTA).decode("utf-8-sig")


def main():
    # ligar_lista saiu do portal em 26/11 (155dcc1); o resumo de Ligar do painel lê ligar_pagina.
    with contextlib.redirect_stdout(io.StringIO()):
        import teste_painel as h

    arquivos = {nome: historico(nome) for nome in ("index.html", "comum.js", "painel.js")}
    respostas = {}
    with patch.object(h.p, "CONECTAR_LISTA", ""), patch.object(h.p, "ligar_pagina", return_value={"linhas": []}):
        for token in h.U:
            rotas = {}
            for rota in ("/api/eu", "/api/painel"):
                req = h.Req(rota, "gs_acesso=" + token)
                req.do_GET()
                assert req.codigo == 200, (rota, req.codigo)
                rotas[rota] = json.loads(req.wfile.getvalue())
            respostas[rotas["/api/eu"]["papel"]] = rotas
    subprocess.run(["node", "teste_v05.cjs"], cwd=PASTA, check=True,
                   input=json.dumps(dict(arquivos=arquivos, respostas=respostas)).encode("utf-8"))


if __name__ == "__main__":
    subprocess.run(["node", str(PASTA / "teste_v05_contrato.cjs")], check=True)
    if "QXFABE_V05_DIR" in os.environ and not (Path(os.environ["QXFABE_V05_DIR"]) / "index.html").is_file():
        print("SKIP · exportação da interface congelada indisponível")
    else:
        main()
