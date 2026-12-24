"""Executa as coletas explicitamente habilitadas nas janelas abertas pelo catálogo."""
import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path

from coletar_anexos import carregar
from coletar_controles import anterior, coletar, publicar
from coletar_retencao_host import ROTINA as RETENCAO, conferir
from vigia_rotinas import BRT, catalogo, janelas


def abertas(linha, agora):
    inicio = agora - timedelta(minutes=int(linha["tolerancia_min"]))
    dia = inicio.astimezone(BRT).date()
    while dia <= agora.astimezone(BRT).date():
        yield from (janela for janela in janelas(linha, dia) if inicio <= janela <= agora)
        dia += timedelta(days=1)


def configuracao(catalogo_path, perfis_paths, ids, retencao):
    perfis = {}
    for p in perfis_paths:
        itens = carregar(p)
        if not isinstance(itens, dict) or perfis.keys() & itens.keys():
            raise ValueError("perfil repetido ou inválido")
        perfis.update(itens)
    por_id = {r["id"]: r for r in catalogo(catalogo_path)}
    resultado = []
    for ident in dict.fromkeys(ids):
        linha = por_id[ident]
        if linha["modo"] != "vigiar" or linha["adaptador"] != "conciliar":
            raise ValueError("controle não habilitável pelo agendador")
        nativo = ident == RETENCAO and retencao is not None
        resultado.append((linha, None if nativo else perfis[ident]))
    return resultado


def rodar(configs, agora, origem, destino, evidencias, retencao):
    falhas = []
    for linha, perfil in configs:
        ident = linha["id"]
        for janela in abertas(linha, agora):
            chave = janela.astimezone(timezone.utc).strftime("%Y%m%dT%H%MZ")
            try:
                if perfil is None:
                    inicio = anterior(linha, janela)
                    publicar(linha, janela, agora, evidencias,
                             lambda: conferir(retencao, inicio.timestamp(), janela.timestamp(), agora.timestamp()))
                else:
                    coletar(linha, perfil, janela, agora, origem / ident / chave / "origem.json",
                            destino / ident / chave / "destino.json", evidencias)
            except (OSError, ValueError, KeyError, TypeError):
                falhas.append((ident, chave))
    return falhas


def main():
    pasta = Path(__file__).resolve().parent
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--catalogo", type=Path, default=pasta / "rotinas.tsv")
    p.add_argument("--perfis", action="append", type=Path, default=[])
    p.add_argument("--habilitar", action="append", required=True)
    p.add_argument("--origem", type=Path, required=True)
    p.add_argument("--destino", type=Path, required=True)
    p.add_argument("--evidencias", type=Path, required=True)
    p.add_argument("--livro-retencao", type=Path)
    args = p.parse_args()
    try:
        configs = configuracao(args.catalogo, args.perfis, args.habilitar, args.livro_retencao)
    except (OSError, ValueError, KeyError, TypeError):
        p.error("configuração dos coletores inválida")
    falhas = rodar(configs, datetime.now(timezone.utc), args.origem, args.destino,
                   args.evidencias, args.livro_retencao)
    if falhas:
        for ident, janela in falhas:
            print(f"{ident} {janela} sem prova completa")
        p.exit(1)


if __name__ == "__main__":
    main()
