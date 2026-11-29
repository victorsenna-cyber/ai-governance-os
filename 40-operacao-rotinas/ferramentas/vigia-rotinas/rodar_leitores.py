"""Agenda os leitores ligados: para cada janela aberta do catálogo, roda a origem e o destino do perfil.

Os leitores (leitores_*.py) exportam uma janela por chamada; o LEIA manda o dono
agendá-los dentro da tolerância de cada rotina. Este agendador faz isso a cada passada do vigia, antes do rodar_coletores.py,
e grava em <raiz>/origem/<rotina>/<janela>/origem.json e <raiz>/destino/<rotina>/<janela>/destino.json.

Configuração (fora do repositório, no host): JSON {rotina: {"origem": [argv...], "destino": [argv...]}}. O primeiro item do
argv é o script, relativo a esta pasta; o agendador acrescenta --janela e --saida. Rotina fora do catálogo ou não habilitável
é recusada. Falha de um leitor deixa aquela janela incompleta (o conciliador marca SEM PROVA) e não interrompe as outras.
Para os leitores com marco de revisão, "revisoes" aponta para a pasta de marcos do produtor e habilita --revisao por janela.
"""
import argparse
from contextlib import nullcontext
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from resolver_revisao import SemRevisao, argumentos, validar_config
from rodar_coletores import abertas
from vigia_rotinas import catalogo

AQUI = Path(__file__).resolve().parent


def carregar(config, catalogo_path):
    cfg = json.loads(Path(config).read_text(encoding="utf-8"))
    por_id = {r["id"]: r for r in catalogo(catalogo_path)}
    ligados = []
    for rotina, lados in cfg.items():
        if rotina.startswith("_"):
            continue
        linha = por_id[rotina]
        if linha["modo"] != "vigiar" or linha["adaptador"] != "conciliar":
            raise ValueError(f"{rotina}: controle não habilitável pelo agendador")
        # «coletor»: produtor especializado que grava a observação direto (um coletar_*.py), sem par de projeções
        lados_cfg = ("coletor",) if "coletor" in lados else ("origem", "destino")
        for lado in lados_cfg:
            argv = lados[lado]
            if not isinstance(argv, list) or not argv or not all(isinstance(x, str) for x in argv):
                raise ValueError(f"{rotina}: argv de {lado} inválido")
            script = (AQUI / argv[0]).resolve()
            prefixo = "coletar_" if lado == "coletor" else "leitores_"
            if script.parent != AQUI or not script.name.startswith(prefixo) or not script.is_file():
                raise ValueError(f"{rotina}: leitor fora da pasta do vigia")
        validar_config(rotina, lados)
        ligados.append((linha, lados))
    return ligados


def rodar(ligados, agora, raiz, executar=subprocess.run, evidencias=None):
    falhas = []
    for linha, lados in ligados:
        for janela in abertas(linha, agora):
            revisao = argumentos(linha, lados, janela) if "revisoes" in lados else nullcontext([])
            try:
                with revisao as extra:
                    falhas.extend(rodar_janela(linha, lados, janela, raiz, executar, evidencias, extra))
            except (SemRevisao, OSError) as e:
                falhas.append((linha["id"], "revisao", janela.isoformat(), str(e)))
    return falhas


def rodar_janela(linha, lados, janela, raiz, executar, evidencias, extra):
    for lado in (("coletor",) if "coletor" in lados else ("origem", "destino")):
        if lado == "coletor":
            if evidencias is None:
                yield linha["id"], lado, janela.isoformat(), "coletor sem --evidencias"
                continue
            fim = ["--janela", janela.isoformat(), "--evidencias", str(evidencias)]
        else:
            fim = ["--janela", janela.isoformat(), "--saida", str(raiz / lado)]
        argv = [sys.executable, "-B", "-X", "utf8", str(AQUI / lados[lado][0]), *lados[lado][1:], *extra, *fim]
        try:
            r = executar(argv, capture_output=True, text=True, timeout=240, cwd=AQUI)
        except subprocess.TimeoutExpired:
            yield linha["id"], lado, janela.isoformat(), "tempo limite do leitor"
            continue
        if r.returncode:
            yield linha["id"], lado, janela.isoformat(), (r.stderr or r.stdout or "").strip()[-200:]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--raiz", type=Path, required=True)
    p.add_argument("--catalogo", type=Path, default=AQUI / "rotinas.tsv")
    p.add_argument("--evidencias", type=Path, help="raiz de evidências, para as rotinas com «coletor»")
    a = p.parse_args()
    ligados = carregar(a.config, a.catalogo)
    falhas = rodar(ligados, datetime.now(timezone.utc), a.raiz, evidencias=a.evidencias)
    for rotina, lado, janela, erro in falhas:
        print(f"leitor {rotina} {lado} {janela}: {erro}")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
