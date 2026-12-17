"""Originais fiscais privados e metadados usados na programação da carga."""
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import xml.etree.ElementTree as ET
from decimal import Decimal
import hashlib
from io import BytesIO


TETO = 25_000_000  # 25 MB, abaixo do limite de 26 MB do proxy.
ID = re.compile(r"[0-9a-f]{32}")


class Erro(Exception):
    def __init__(self, codigo, frase):
        super().__init__(frase)
        self.codigo, self.frase = codigo, frase


def pasta():
    return Path(os.environ.get("QXFABE_BASE", "/opt/qxfabe")) / "documentos"


class Arvore(ET.TreeBuilder):
    def __init__(self):
        super().__init__()
        self.elementos = 0
        self.profundidade = 0

    def doctype(self, *args):
        raise Erro(400, "XML com DTD não é aceito")

    def start(self, tag, attrs):
        self.elementos += 1
        self.profundidade += 1
        if self.elementos > 250000 or self.profundidade > 128:
            raise Erro(400, "estrutura XML excede o limite de leitura")
        return super().start(tag.rsplit("}", 1)[-1], attrs)

    def end(self, tag):
        self.profundidade -= 1
        return super().end(tag.rsplit("}", 1)[-1])


def campo(no, caminho):
    return (no.findtext(caminho) or "").strip()


def leitura(dados, tipo, meta):
    try:
        raiz = ET.fromstring(dados, parser=ET.XMLParser(target=Arvore()))
    except (ET.ParseError, ValueError, LookupError):
        raise Erro(400, "XML inválido")
    nf = tipo == "NF"
    tag, envelope, info = ("NFe", "nfeProc", "infNFe") if nf else ("CTe", "cteProc", "infCte")
    if raiz.tag == tag:
        nos = raiz.findall(info)
    elif raiz.tag == envelope:
        nos = raiz.findall(f"{tag}/{info}")
    else:
        nos = []
    if len(nos) != 1:
        raise Erro(400, "o XML deve conter um único documento do tipo escolhido")
    no = nos[0]
    chave = no.get("Id", "").removeprefix("NFe" if nf else "CTe")
    meta.update(numero=campo(no, "ide/nNF" if nf else "ide/nCT"),
                chave=chave if re.fullmatch(r"[0-9]{44}", chave) else "",
                cliente=campo(no, "dest/xNome") if nf else "",
                valor=campo(no, "total/ICMSTot/vNF" if nf else "vPrest/vTPrest"))
    if nf:
        meta["itens"] = [{"produto": campo(prod, "xProd"), "quantidade": campo(prod, "qCom")}
                         for prod in no.findall("det/prod")]
        pesos = [campo(vol, "pesoB") for vol in no.findall("transp/vol")]
    else:
        pesos = []
        for qtd in no.findall("infCTeNorm/infCarga/infQ"):
            unidade = campo(qtd, "cUnid")
            if "BRUTO" in campo(qtd, "tpMed").upper() and unidade in ("01", "02"):
                pesos.append(campo(qtd, "qCarga"))
                if unidade == "02" and re.fullmatch(r"[0-9]{1,14}(?:\.[0-9]{1,6})?", pesos[-1]):
                    pesos[-1] = str(Decimal(pesos[-1]) * 1000)
                break
    if pesos and all(re.fullmatch(r"[0-9]{1,17}(?:\.[0-9]{1,6})?", p) for p in pesos):
        meta["peso"] = format(sum(map(Decimal, pesos)), "f")


def guardar(dados, tipo, nome, email):
    if len(dados) > TETO:
        raise Erro(413, "limite de 25 MB por documento")
    if tipo not in ("NF", "CT-e"):
        raise Erro(400, "escolha NF ou CT-e")
    nome = re.split(r"[/\\]", nome)[-1].strip()
    ext = Path(nome).suffix.lower()
    if len(nome) > 240 or not nome.isprintable() or ext not in (".xml", ".pdf"):
        raise Erro(400, "envie um arquivo XML ou PDF")
    meta = dict(id=secrets.token_hex(16), tipo=tipo, nome=nome, numero="", chave="", valor="",
                peso="", cliente="", itens=[], sha256=hashlib.sha256(dados).hexdigest())
    if ext == ".xml":
        leitura(dados, tipo, meta)
    elif not dados.startswith(b"%PDF-") or b"%%EOF" not in dados[-1024:]:
        raise Erro(400, "PDF inválido")
    else:
        from pypdf import PdfReader
        from pypdf.errors import PyPdfError
        try:
            pdf = PdfReader(BytesIO(dados), strict=True)
            if pdf.is_encrypted or not len(pdf.pages):
                raise ValueError
        except (PyPdfError, ValueError, KeyError, IndexError, TypeError, RecursionError, OSError):
            raise Erro(400, "PDF inválido") from None
    diretorio = pasta() / meta["id"]
    try:
        # O serviço Linux restringe os originais ao seu usuário. No Windows os testes herdam a ACL da pasta.
        modo = 0o777 if os.name == "nt" else 0o700
        pasta().mkdir(mode=modo, parents=True, exist_ok=True)
        diretorio.mkdir(mode=modo)
        try:
            (diretorio / "original").write_bytes(dados)
            (diretorio / "registro.json").write_text(json.dumps([email, meta]), encoding="utf-8")
        except OSError:
            shutil.rmtree(diretorio, ignore_errors=True)
            raise
    except OSError:
        raise Erro(503, "não foi possível guardar o documento")
    return meta


def validar(documentos, email, anteriores, cliente=None):
    if not isinstance(documentos, list):
        raise Erro(400, "lista de documentos inválida")
    permitidos = {d["id"] for d in anteriores or []}
    identidades = set()
    resultado = []
    vistos = set()
    for enviado in documentos:
        ident = enviado.get("id") if isinstance(enviado, dict) else None
        if not isinstance(ident, str) or not ID.fullmatch(ident) or ident in vistos:
            raise Erro(400, "identificador de documento inválido ou repetido")
        vistos.add(ident)
        try:
            dono, meta = json.loads((pasta() / ident / "registro.json").read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise Erro(400, "documento indisponível")
        except (OSError, ValueError):
            raise Erro(503, "não foi possível ler o registro do documento")
        if dono != email and ident not in permitidos:
            raise Erro(403, "documento indisponível para esta carga")
        if cliente is not None and meta.get("cliente") and " ".join(meta["cliente"].casefold().split()) != " ".join(cliente.casefold().split()):
            raise Erro(400, "Confira o destinatário da nota e o cliente da carga.")
        identidade = meta.get("chave") or meta.get("sha256")
        if not identidade:
            try:
                identidade = hashlib.sha256((pasta()/ident/"original").read_bytes()).hexdigest()
            except OSError:
                raise Erro(503, "original indisponível") from None
        if identidade in identidades:
            raise Erro(400, "identificador de documento inválido ou repetido")
        identidades.add(identidade)
        if not meta["numero"]:
            numero = enviado.get("numero", "")
            if not isinstance(numero, str) or not re.fullmatch(r"[0-9]{1,20}", numero):
                raise Erro(400, "informe um número de documento válido")
            meta["numero"] = numero
        resultado.append(meta)
    return resultado


def baixar(entrega, ident):
    if not ID.fullmatch(ident):
        raise Erro(404, "documento não encontrado")
    meta = next((d for d in entrega.get("documentos") or [] if d.get("id") == ident), None)
    if not meta:
        raise Erro(404, "documento não encontrado nesta carga")
    try:
        dados = (pasta() / ident / "original").read_bytes()
    except FileNotFoundError:
        raise Erro(404, "original indisponível")
    except OSError:
        raise Erro(503, "não foi possível ler o documento")
    veiculo = entrega.get("veiculo") or ("Retirada" if entrega.get("modo") == "retirada" else "Sem veículo")
    partes = [entrega.get("cliente") or "Cliente", veiculo, (meta["tipo"] + " " + meta["numero"]).strip()]
    nome = " - ".join(re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f]', "_", p).strip(". ")[:64] for p in partes)
    ext = Path(meta["nome"]).suffix.lower()
    return dados, nome + ext, "application/pdf" if ext == ".pdf" else "application/xml"
