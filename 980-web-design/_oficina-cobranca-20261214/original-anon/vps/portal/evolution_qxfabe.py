"""Cliente local da instância do agente e amostra para a vigia da casa."""
import base64
import binascii
import http.client
import json
import os
from pathlib import Path
import time


class Indisponivel(Exception):
    pass


def consultar(operacao):
    if operacao not in ("connectionState", "connect"):
        raise ValueError("operação inválida")
    conexao = http.client.HTTPConnection("127.0.0.1", 8085, timeout=5)
    try:
        credencial = Path(os.environ["CREDENTIALS_DIRECTORY"]) / "evolution"
        chave = credencial.read_text(encoding="utf-8").strip()
        if not chave:
            raise Indisponivel()
        conexao.request("GET", f"/instance/{operacao}/qxfabe", headers={"apikey": chave})
        resposta = conexao.getresponse()
        if resposta.status != 200:
            raise Indisponivel()
        bruto = resposta.read(512001)
        if len(bruto) > 512000:
            raise Indisponivel()
        dados = json.loads(bruto)
        if not isinstance(dados, dict):
            raise Indisponivel()
        return dados
    except (OSError, ValueError, KeyError, http.client.HTTPException):
        raise Indisponivel() from None
    finally:
        conexao.close()


def estado():
    instancia = consultar("connectionState").get("instance")
    if isinstance(instancia, dict):
        valor = instancia.get("state")
        if valor in ("open", "close", "closed", "connecting"):
            return valor
    raise Indisponivel()


def qr():
    imagem = consultar("connect").get("base64")
    prefixo = "data:image/png;base64,"
    if not isinstance(imagem, str) or not imagem.startswith(prefixo):
        raise Indisponivel()
    try:
        png = base64.b64decode(imagem[len(prefixo):], validate=True)
    except (ValueError, binascii.Error):
        raise Indisponivel() from None
    if not png.startswith(b"\x89PNG\r\n\x1a\n"):
        raise Indisponivel()
    return prefixo + base64.b64encode(png).decode("ascii")


def amostrar(destino):
    try:
        status = estado()
    except Indisponivel:
        status = "indisponivel"
    temporario = destino.with_suffix(".tmp")
    temporario.write_text(json.dumps([int(time.time()), status]), encoding="utf-8")
    temporario.replace(destino)


if __name__ == "__main__":
    amostrar(Path("/run/qxfabe-vigia/estado.json"))
