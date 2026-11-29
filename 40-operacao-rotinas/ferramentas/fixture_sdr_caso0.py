"""Arquivos sintéticos compartilhados pelas suítes da rodada e da conversa viva."""
from pathlib import Path


def criar_ficha_de_teste(pasta, nome, citacoes):
    pasta = Path(pasta)
    pasta.mkdir(parents=True)
    arquivos = {
        "PAINEL.md": f"---\nprospect: {nome}\netapa: proposta\n---\n",
        "DESTILACAO-CALL-2026-10-27.md": "".join(
            f"10:{i:02d} · Dor: {literal}\n" for i, (_, literal) in enumerate(citacoes)
        ),
        "PROPOSTA-2026-10-29.md": "# Proposta\n\nO teu primeiro pedido real roda na primeira semana\n",
        "REGISTRO.md": "# Registro sintético\n",
    }
    for arquivo, conteudo in arquivos.items():
        (pasta / arquivo).write_text(conteudo, encoding="utf-8")
