"""Fixa, no host do vigia, o marco de revisão da próxima janela de cada leitor ligado com «revisoes».

Os produtores dessas rotinas rodam no PC; o clone da VPS recebe a main a cada minuto
(governanca-sync-vps). O LEIA do resolvedor admite o registro antes do horário, pela próxima janela do
catálogo. Aqui ele acontece a partir de LEAD antes da janela (perto do gatilho do produtor), com a main confirmada no recibo
da sincronia e sob a trava do repositório (quem chama segura /srv/ordens/.repo.lock). O primeiro marco da janela é
imutável: as passadas seguintes só conferem que é a mesma revisão.
"""
import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from resolver_revisao import SemRevisao, proxima, registrar
from vigia_rotinas import catalogo

AQUI = Path(__file__).resolve().parent
LEAD = timedelta(minutes=90)


def marcar(config, repo, recibo, agora, catalogo_path=AQUI / "rotinas.tsv", lead=LEAD):
    cfg = json.loads(Path(config).read_text(encoding="utf-8"))
    por_id = {r["id"]: r for r in catalogo(catalogo_path)}
    feitos, falhas = [], []
    for rotina, lados in cfg.items():
        if rotina.startswith("_") or not isinstance(lados, dict) or "revisoes" not in lados:
            continue
        linha = por_id[rotina]
        janela = proxima(linha, agora)
        if agora < janela - lead:
            continue
        try:
            feitos.append((rotina, janela.isoformat(), registrar(Path(lados["revisoes"]), repo, linha, janela, agora, recibo)))
        except (SemRevisao, OSError, ValueError) as e:
            falhas.append((rotina, janela.isoformat(), str(e)))
    return feitos, falhas


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--recibo-sync", type=Path)
    a = p.parse_args()
    _, falhas = marcar(a.config, a.repo, a.recibo_sync, datetime.now(timezone.utc))
    for rotina, janela, erro in falhas:
        print(f"marco {rotina} {janela}: {erro}")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
