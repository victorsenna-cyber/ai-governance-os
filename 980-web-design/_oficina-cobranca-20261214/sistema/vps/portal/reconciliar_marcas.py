"""Reaplica marcas de Hoje anteriores à 0009 em cargas da tela com correspondência única."""
import argparse
from collections import defaultdict
import hashlib

import portal


def preparar(entregas, marcas):
    por_chave = defaultdict(list)
    for carga in entregas:
        ref = carga.get("origem_ref") or ""
        texto = ref if ref.startswith("carga:") else "|".join(
            str(carga[k]) if carga.get(k) is not None else ""
            for k in ("cliente", "produto", "quantidade", "data_prevista"))
        chave = hashlib.sha1(texto.encode("utf-8")).hexdigest()[:16]
        por_chave[chave].append(carga)
    aplicar, ambiguas = [], 0
    for chave in {m["chave"] for m in marcas}:
        candidatas = por_chave[chave]
        telas = [c for c in candidatas if c["origem"] == "tela" and not c["marcada_em"]
                 and c["status"] in ("a_entregar", "retirada_pendente", "saiu")]
        if telas and len(candidatas) == 1:
            aplicar.append({"p_id": telas[0]["id"], "p_versao": telas[0]["versao"], "p_chave": chave})
        elif telas:
            ambiguas += 1
    return aplicar, ambiguas


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--aplicar", action="store_true")
    op = args.parse_args()
    entregas = portal.rest_todas("ops", "entrega?select=id,origem_ref,origem,cliente,produto,quantidade,data_prevista,status,marcada_em,versao&order=id", None)
    marcas = portal.rest_todas("ops", "marca?tipo=eq.entregue&select=chave&order=id", None)
    propostas, ambiguas = preparar(entregas, marcas)
    print(f"Marcas antigas de tela com correspondência única: {len(propostas)}. Ambíguas: {ambiguas}.")
    if op.aplicar:
        for dados in propostas:
            portal.rpc("migrar_marca_carga", dados)


if __name__ == "__main__":
    main()
