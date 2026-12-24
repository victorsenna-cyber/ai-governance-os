"""Produz avisos de call em JSON a partir de um arquivo iCalendar local."""

import argparse
from contextlib import contextmanager
from datetime import UTC, datetime, time, timedelta
import json
import os
from pathlib import Path
import sys
import tempfile

from calendario import BRASILIA, chamadas


ANTECEDENCIA_MIN = timedelta(minutes=30)
ANTECEDENCIA_MAX = timedelta(minutes=35)
FALHA_LEITURA = timedelta(minutes=30)


def instante(texto):
    dt = datetime.fromisoformat(texto)
    if dt.utcoffset() is None:
        raise ValueError("horário precisa de offset ou Z")
    return dt.astimezone(UTC)


def arg_instante(texto):
    try:
        return instante(texto)
    except ValueError as erro:
        raise argparse.ArgumentTypeError("use um horário ISO 8601 com offset ou Z") from erro


def caminho_local(texto):
    if str(texto).replace("\\", "/").startswith("//"):
        raise ValueError("use caminhos em armazenamento local")
    caminho = Path(texto).resolve()
    if str(caminho).replace("\\", "/").startswith("//"):
        raise ValueError("use caminhos em armazenamento local")
    return caminho


@contextmanager
def exclusao(caminho):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("a+b", buffering=0) as trava:
        if os.name == "nt":
            import msvcrt

            if not os.fstat(trava.fileno()).st_size:
                trava.write(b"\x00")
            trava.seek(0)
            msvcrt.locking(trava.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(trava.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
        # O fechamento do descritor libera a trava, inclusive após erros.


def gravar_json(caminho, dados):
    bytes_json = (json.dumps(dados, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    try:
        if caminho.read_bytes() == bytes_json:
            return
    except FileNotFoundError:
        pass
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=caminho.parent, prefix=".aviso-", delete=False) as arquivo:
        temporario = Path(arquivo.name)
        try:
            arquivo.write(bytes_json)
            arquivo.flush()
            os.fsync(arquivo.fileno())
            arquivo.close()
            temporario.replace(caminho)
        finally:
            temporario.unlink(missing_ok=True)


def ler_estado(caminho):
    try:
        estado = json.loads(caminho.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"formato": 1, "falha_desde": None, "avisos": {}}
    if (not isinstance(estado, dict) or estado.get("formato") != 1
            or "falha_desde" not in estado or not isinstance(estado.get("avisos"), dict)):
        raise ValueError("estado local inválido")
    if estado["falha_desde"] is not None:
        instante(str(estado["falha_desde"]))
    if any(not isinstance(v, dict) or v.get("id") != k for k, v in estado["avisos"].items()):
        raise ValueError("registro local de avisos inválido")
    return estado


def ler_folhas(arquivo):
    if arquivo is None:
        return {}
    try:
        dados = json.loads(arquivo.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return dados if isinstance(dados, dict) else {}


def folha_de(uid, arquivo, folhas):
    caminho = folhas.get(uid)
    if not isinstance(caminho, str) or not caminho.strip() or caminho.replace("\\", "/").startswith("//"):
        return None
    try:
        pdf = caminho_local(arquivo.parent / caminho)
        if pdf.suffix.lower() == ".pdf" and pdf.is_file():
            with pdf.open("rb") as entrada:
                if entrada.read(5) == b"%PDF-":
                    return str(pdf)
    except (OSError, ValueError, RuntimeError):
        pass
    return None


def formato_call(call):
    return {
        "identificador": call.uid,
        "inicio": call.inicio.astimezone(BRASILIA).isoformat(),
        "nome": call.nome,
        "convidados": list(call.convidados),
        "objetivo": call.objetivo,
        "link": call.link,
    }


def chave(tipo, *campos):
    return json.dumps([tipo, *campos], ensure_ascii=False, separators=(",", ":"))


def registrar(avisos, agora, tipo, campos, **dados):
    ident = chave(tipo, *campos)
    avisos.setdefault(ident, {
        "id": ident, "tipo": tipo, "gerado_em": agora.astimezone(BRASILIA).isoformat(), **dados,
    })


def atualizar(estado, ical, arquivo_folhas, agora):
    avisos = estado["avisos"]
    local = agora.astimezone(BRASILIA)
    dia = local.date()
    inicio_dia = datetime.combine(dia, time.min, BRASILIA).astimezone(UTC)
    dia_seguinte = datetime.combine(dia + timedelta(days=1), time.min, BRASILIA).astimezone(UTC)
    try:
        calls = chamadas(ical.read_bytes(), inicio_dia, max(dia_seguinte, agora + ANTECEDENCIA_MAX))
    except (OSError, ValueError, KeyError, OverflowError):
        if estado["falha_desde"] is None:
            estado["falha_desde"] = agora.isoformat()
        desde = instante(estado["falha_desde"])
        if agora - desde >= FALHA_LEITURA:
            registrar(avisos, agora, "falha_leitura", (estado["falha_desde"],),
                      mensagem="aviso de call fora do ar",
                      desde=desde.astimezone(BRASILIA).isoformat())
        return "falhou"
    estado["falha_desde"] = None

    if time(7) <= local.time() < time(7, 5):
        hoje = [formato_call(c) for c in calls if inicio_dia <= c.inicio < dia_seguinte]
        if hoje:
            registrar(avisos, agora, "resumo", (dia.isoformat(),),
                      mensagem="Calls de hoje", data=dia.isoformat(), calls=hoje)

    folhas = ler_folhas(arquivo_folhas)
    for c in calls:
        if not ANTECEDENCIA_MIN <= c.inicio - agora <= ANTECEDENCIA_MAX:
            continue
        pdf = folha_de(c.uid, arquivo_folhas, folhas)
        registrar(avisos, agora, "call", (c.uid, c.inicio.isoformat()), **formato_call(c),
                  senha_sala=c.senha_sala, folha_pdf=pdf,
                  marcador_folha=None if pdf else "sem folha")
    return "ok"


def rodada(ical, estado, saida, folhas, agora):
    trava = estado.with_name(estado.name + ".lock")
    caminhos = [ical, estado, saida, caminho_local(trava)]
    if folhas is not None:
        caminhos.append(folhas)
    if len(set(caminhos)) != len(caminhos):
        raise ValueError("iCal, estado, saída e índice de folhas precisam de caminhos distintos")
    with exclusao(trava):
        dados = ler_estado(estado)
        antes = len(dados["avisos"])
        leitura = atualizar(dados, ical, folhas, agora)
        gravar_json(estado, dados)
        gravar_json(saida, {"formato": 1, "avisos": list(dados["avisos"].values())})
    return {"leitura": leitura, "novos": len(dados["avisos"]) - antes}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ical", required=True, help="arquivo iCalendar local")
    ap.add_argument("--estado", required=True, help="arquivo JSON de estado")
    ap.add_argument("--saida", required=True, help="arquivo JSON com os avisos acumulados")
    ap.add_argument("--folhas", help="índice JSON opcional de UID iCalendar para caminho de PDF")
    ap.add_argument("--agora", type=arg_instante, help="instante ISO 8601 explícito para replay")
    args = ap.parse_args()
    try:
        resultado = rodada(
            caminho_local(args.ical), caminho_local(args.estado), caminho_local(args.saida),
            caminho_local(args.folhas) if args.folhas else None, args.agora or datetime.now(UTC),
        )
    except (OSError, ValueError, RuntimeError) as erro:
        print(json.dumps({"erro_local": type(erro).__name__}), file=sys.stderr)
        return 1
    print(json.dumps(resultado))
    return 0


if __name__ == "__main__":
    sys.exit(main())
