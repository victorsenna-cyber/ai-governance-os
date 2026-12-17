"""Fila do endereço: banco → Twenty (28/11/2026, M2 do mapa de clientes, migração 0014).

A tela grava o endereço no banco (public.cliente_endereco_gravar, estado 'pendente'); este serviço leva ao
Twenty, no trilho do ligar_twenty.py e na mesma unidade systemd (qxfabe-ligar: timer de 15 min + disparo
imediato pelo arquivo acordar que o portal toca ao gravar). A chave do CRM continua só aqui.

Por cliente, um de cada vez:
  1. public.cliente_endereco_reservar(1)  → lease de 5 min + token (dois consumidores nunca pegam o mesmo);
  2. tentativas > 0 (a resposta anterior foi incerta: erro, timeout ou lease vencido) → lê o endereço no
     Twenty e, se já é o desejado, só confirma (o Twenty aceitou da outra vez; não se grava de novo);
  3. grava endereco (pessoa) ou address (empresa), pelo tipo_crm, com addressLat/addressLng quando há ponto
     exato (sem ponto: nulos, para a leitura seguinte do CRM não devolver um ponto que a tela tirou),
     timeout de 20 s (bem abaixo do lease);
  4. public.cliente_endereco_confirmar(cliente, versão enviada, token, ok, erro). A 0014 decide o estado:
     espelhado só se a versão não mudou; edição nova durante o envio fica na fila; erro com espera progressiva.
O log sai com o id do cliente e o motivo curto; endereço e resposta do Twenty nunca.
"""
import json
import urllib.error
import urllib.request

from crm_twenty import Banco, CRM, http

TEMPO = 20                       # s por chamada ao Twenty (lease da 0014: 5 min)
MAXIMO = 200                     # clientes por rodada (a fila de um dia normal é de poucos)
CAMPO = {"empresa": ("companies", "address")}
TEXTOS = ("addressStreet1", "addressStreet2", "addressCity", "addressState", "addressPostcode")


class FalhaTwenty(RuntimeError):
    """Motivo curto, sem nada da resposta da API."""


def caminho(item):
    plural, campo = CAMPO.get(item.get("tipo_crm"), ("people", "endereco"))
    return f"{CRM}/{plural}/{item['id_crm']}", campo


def desejado(campos):
    lat, lng = campos.get("lat"), campos.get("lng")
    par = lat is not None and lng is not None
    return {"addressStreet1": campos.get("linha1") or "", "addressStreet2": campos.get("linha2") or "",
            "addressCity": campos.get("cidade") or "", "addressState": campos.get("uf") or "",
            "addressPostcode": campos.get("cep") or "",
            "addressLat": float(lat) if par else None, "addressLng": float(lng) if par else None}


def igual(atual, quero):
    atual = atual or {}
    if any((atual.get(k) or "").strip() != (quero[k] or "").strip() for k in TEXTOS):
        return False
    for k in ("addressLat", "addressLng"):
        a, q = atual.get(k), quero[k]
        if (a is None) != (q is None) or (a is not None and abs(float(a) - q) > 1e-6):
            return False
    return True


class Twenty:
    def __init__(self, chave, abrir=urllib.request.urlopen):
        self.cab = {"Authorization": "Bearer " + chave, "Content-Type": "application/json"}
        self.abrir = abrir

    def _pedir(self, metodo, url, corpo=None):
        dado = json.dumps(corpo).encode("utf-8") if corpo is not None else None
        pedido = urllib.request.Request(url, data=dado, method=metodo, headers=self.cab)
        try:
            with self.abrir(pedido, timeout=TEMPO) as r:
                texto = r.read()
                return json.loads(texto) if texto else {}
        except urllib.error.HTTPError as e:
            codigo = e.code
            e.close()                  # o corpo da recusa não se lê: pode trazer dado do cliente
            raise FalhaTwenty("cliente não encontrado no CRM" if codigo == 404 else f"CRM recusou (HTTP {codigo})")
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            raise FalhaTwenty("sem resposta do CRM")

    def ler(self, item):
        url, campo = caminho(item)
        j = self._pedir("GET", url)
        registro = next(iter((j.get("data") or {}).values()), None) if isinstance(j, dict) else None
        if not isinstance(registro, dict):
            raise FalhaTwenty("resposta do CRM sem o registro")
        return registro.get(campo) or {}

    def gravar(self, item, quero):
        url, campo = caminho(item)
        self._pedir("PATCH", url, {campo: quero})


class Fila:
    """As três RPCs da 0014, pela chave de serviço."""

    def __init__(self, banco):
        self.banco = banco

    def reservar(self):
        linhas, _ = http("POST", self.banco.url + "rpc/cliente_endereco_reservar", self.banco.cab,
                         {"p_limite": 1}, tentativas=1)
        return linhas or []

    def confirmar(self, item, ok, erro=None):
        r, _ = http("POST", self.banco.url + "rpc/cliente_endereco_confirmar", self.banco.cab,
                    {"p_cliente": item["cliente_id"], "p_versao": item["versao"], "p_token": item["envio_token"],
                     "p_ok": ok, "p_erro": None if ok else (erro or "erro sem mensagem")[:200]})
        return r


def enviar(crm, item):
    """Leva um item ao Twenty. Devolve 'reconciliado' (já estava lá) ou 'gravado'. Levanta FalhaTwenty."""
    quero = desejado(item.get("campos") or {})
    if (item.get("campos") or {}).get("tentativas", 1) != 0 and igual(crm.ler(item), quero):
        return "reconciliado"
    crm.gravar(item, quero)
    return "gravado"


def drenar(fila, crm, maximo=MAXIMO):
    """Devolve (feitos, falhas)."""
    feitos = falhas = 0
    for _ in range(maximo):
        itens = fila.reservar()
        if not itens:
            break
        item = itens[0]
        try:
            enviar(crm, item)
        except Exception as erro:
            falhas += 1
            motivo = str(erro) if isinstance(erro, FalhaTwenty) else "falha ao enviar ao CRM"
            print("Endereço pendente:", item["cliente_id"], motivo, flush=True)
            fila.confirmar(item, False, motivo)
            continue
        fila.confirmar(item, True)
        feitos += 1
    return feitos, falhas


def rodar(chave):
    """Chamado pelo ligar_twenty.py depois da fila do Ligar. Devolve o número de falhas."""
    try:
        fila = Fila(Banco())
        feitos, falhas = drenar(fila, Twenty(chave))
    except RuntimeError as erro:
        if "HTTP 404" in str(erro):        # 0014 ainda não aplicada: a fila não existe, nada a fazer
            print("Endereço: fila ausente no banco (0014 não aplicada)", flush=True)
            return 0
        print("Endereço: rodada interrompida:", type(erro).__name__, flush=True)
        return 1
    if feitos or falhas:
        print(f"Endereço: {feitos} enviados ao CRM, {falhas} com erro", flush=True)
    return falhas
