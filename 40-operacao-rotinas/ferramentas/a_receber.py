"""Confere o quadro A receber com os contratos dos painéis de clientes.

--listar mostra o número físico de cada linha do livro para --rascunho.
--verificar devolve 1 por saldo sem linha ou vencido sem próximo ato.
Erro na fonte principal devolve 2. Painel incompleto é aviso por conta.
"""

import argparse
import re
import sys
import unicodedata
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
LIVRO = Path("45-financeiro/LANCAMENTOS-EMPRESA.md")
ROTINAS = Path("40-operacao-rotinas/rotinas")
DATA = re.compile(r"(?<!\d)(?:\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}(?:/\d{4})?)(?![\d/])")
FECHAMENTO = re.compile(
    r"\b(?:(?P<valor>valor\s+fechado|fechamento\s+do\s+valor)|fechado|fechamento)\b"
    r"\s*(?:em|no dia|de)?\s*[:(=-]?\s*(?P<data>" + DATA.pattern + ")", re.I
)
REGISTRO = re.compile(r"\b(?:registro|registrad[oa]|lan[çc]ad[oa]|desde|data da linha)"
                      r"\s*(?:em)?\s*[:=-]?\s*(" + DATA.pattern + ")", re.I)
SEM_DATA = re.compile(r"\b(?:sem (?:data|prazo|previsao)|a definir|a combinar|indefinid[ao])\b")
ATO = re.compile(r"\bpr[oó]xim[oa] (?:ato|a[çc][aã]o|passo)\s*[:=]\s*", re.I)
QUITACAO = re.compile(r"^✅\s*(?:$|(?:recebid[oa]|pag[oa]|quitad[oa]|liquidad[oa])\b)", re.I)


def limpar(texto):
    texto = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", texto)
    return texto.replace("**", "").replace("`", "").strip()


def chave(texto):
    normal = unicodedata.normalize("NFKD", limpar(texto).casefold())
    normal = "".join(c for c in normal if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9]+", normal))


def dinheiro(texto):
    valor = re.sub(r"\s|R\$", "", limpar(texto), flags=re.I)
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?", valor):
        valor = valor.replace(".", "")
    if not re.fullmatch(r"\d+(?:[.,]\d{1,2})?", valor):
        return None
    return Decimal(valor.replace(",", "."))


def reais(valor):
    return "R$ " + f"{valor:,.2f}".translate(str.maketrans(".,", ",."))


def ler_data(texto, hoje):
    m = DATA.search(texto)
    if not m:
        return None
    try:
        if "-" in m[0]:
            return date.fromisoformat(m[0])
        dia, mes, *ano = map(int, m[0].split("/"))
        if ano:
            return date(ano[0], mes, dia)
        # Sem ano, use a ocorrência mais próxima, inclusive na virada de ano.
        opcoes = []
        for ano in (hoje.year - 1, hoje.year, hoje.year + 1):
            try:
                d = date(ano, mes, dia)
            except ValueError:
                continue
            opcoes.append(d)
        return min(opcoes, key=lambda d: abs(d - hoje))
    except ValueError:
        return None


def inicio_espera(colunas, celulas, ato, hoje):
    """Priorize o fechamento do valor, depois o registro da linha e seu histórico."""
    fechamento = registro = primeira = None
    for coluna, celula in zip(colunas, celulas):
        if celula == ato:
            continue
        nota = ATO.split(celula, 1)[0]
        for marco in FECHAMENTO.finditer(nota):
            dia = ler_data(marco["data"], hoje)
            if dia and dia <= hoje:
                if marco["valor"]:
                    return dia
                fechamento = fechamento or dia
        if coluna in ("fechamento", "data de fechamento", "fechamento do valor"):
            dia = ler_data(nota, hoje)
            if dia and dia <= hoje:
                fechamento = fechamento or dia
        if coluna in ("data", "data da linha", "registro", "data de registro", "desde", "lancado em"):
            registro = ler_data(nota, hoje) or registro
        elif not registro and (marco := REGISTRO.search(nota)):
            registro = ler_data(marco[1], hoje)
        for m in DATA.finditer(nota):
            # Não confundir o número da parcela nem frações soltas com datas.
            if re.search(r"\b(?:parcela|parc\.?)\s*$", nota[:m.start()], re.I):
                continue
            if re.fullmatch(r"\d/\d", m[0]):
                continue
            dia = ler_data(m[0], hoje)
            if dia and dia <= hoje:
                primeira = primeira or dia
                break
    return fechamento or registro or primeira


@dataclass(frozen=True)
class Linha:
    numero: int
    cliente: str
    valor: Decimal
    vencimento: date | None
    desde: date | None
    ato: str

    def rotulo(self):
        return f"Linha {self.numero} · {self.cliente} · {reais(self.valor)}"


def interpretar(numero, colunas, celulas, hoje):
    def campo(*nomes, padrao=""):
        return next((celulas[i] for i, nome in enumerate(colunas) if nome in nomes), padrao)

    # O quadro original usa quando, valor, contraparte, descrição e certeza.
    quando = campo("vencimento", "vence", "quando", "previsao", "data prevista",
                   "data de vencimento", padrao=campo("data", padrao=celulas[0]))
    cliente = campo("cliente", "conta", "contraparte", "de quem", "quem", padrao=celulas[2])
    bruto = campo("valor", "valor r", "valor rs", "r", padrao=celulas[1])
    # Marcas no histórico de outra parcela não encerram esta linha.
    estado = campo("certeza", "situacao", "estado", "status",
                   padrao=celulas[4] if len(celulas) > 4 else "")
    if any(c.startswith("~~") for c in (quando, bruto, cliente)) or QUITACAO.match(estado):
        return None
    valor = dinheiro(bruto)
    if not chave(cliente) or valor is None:
        raise ValueError(f"{LIVRO} linha {numero} sem cliente ou valor válido")
    if not valor:
        return None

    ato = campo("proximo ato", "proxima acao", "proximo passo", "ato")
    if not ato:
        ato = next((ATO.split(c, 1)[1].strip() for c in celulas if ATO.search(c)), "")
    if chave(ato) in ("", "nenhum", "sem ato", "sem proximo ato", "pendente", "a definir", "nao"):
        ato = ""

    quando = ATO.split(quando, 1)[0]
    sem_data = SEM_DATA.search(chave(quando))
    vencimento = None if sem_data else ler_data(quando, hoje)
    if not sem_data and DATA.search(quando) and not vencimento:
        raise ValueError(f"{LIVRO} linha {numero} com vencimento inválido")
    desde = inicio_espera(colunas, celulas, ato, hoje) if vencimento is None else None
    return Linha(numero, cliente, valor, vencimento, desde, ato)


def ler_quadro(raiz, hoje):
    dentro = False
    colunas = None
    linhas = []
    texto = (raiz / LIVRO).read_text(encoding="utf-8-sig")
    for numero, original in enumerate(texto.splitlines(), 1):
        linha = original.strip()
        if re.match(r"^#{1,2}\s", linha):
            if dentro:
                break
            dentro = bool(re.match(r"^##\s+A receber\b", linha, re.I))
            continue
        if not dentro or not linha.startswith("|"):
            continue
        celulas = [limpar(c) for c in re.split(r"(?<!\\)\|", linha[1:].removesuffix("|"))]
        if all(re.fullmatch(r":?-+:?", c) for c in celulas):
            continue
        if colunas is None:
            colunas = [chave(c) for c in celulas]
            if len(colunas) < 3 or not any(c.startswith("valor") or c == "r" for c in colunas):
                raise ValueError(f"{LIVRO} cabeçalho de A receber inválido na linha {numero}")
            continue
        if len(celulas) < 3:
            raise ValueError(f"{LIVRO} linha {numero} incompleta")
        celulas.extend([""] * (len(colunas) - len(celulas)))
        item = interpretar(numero, colunas, celulas, hoje)
        if item:
            linhas.append(item)
    if colunas is None:
        raise ValueError(f"{LIVRO} sem quadro A receber")
    return linhas


@dataclass(frozen=True)
class Painel:
    contrato: Decimal
    recebido: Decimal
    encerrada: bool

    @property
    def saldo(self):
        return self.contrato - self.recebido


def ler_painel(pasta):
    try:
        texto = (pasta / "PAINEL.md").read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return None, "PAINEL.md ausente ou ilegível"
    if texto.startswith("---"):
        cabecalho = re.match(r"^---\s*\n(.*?)^---[ \t]*$", texto, re.S | re.M)
        if not cabecalho:
            return None, "cabeçalho ilegível"
        texto = cabecalho[1]
    campos = {}
    for linha in texto.splitlines():
        nome, sep, valor = limpar(linha).lstrip("> -").partition(":")
        nome = chave(nome)
        if sep and nome in ("contrato", "recebido", "fase"):
            if nome in campos:
                return None, f"{nome} repetido"
            valor = valor.split("#")[0].strip().strip("'\"")
            campos[nome] = chave(valor) if nome == "fase" else dinheiro(valor)
    for campo in ("contrato", "recebido"):
        if campos.get(campo) is None:
            return None, f"{campo} ausente ou inválido"
    return Painel(campos["contrato"], campos["recebido"], campos.get("fase") == "encerrada"), ""


def conferir_saldos(raiz, linhas):
    pastas = []
    prospects = 0
    for pasta in sorted((raiz / "clientes").iterdir()):
        if not pasta.is_dir() or pasta.name.startswith((".", "_")):
            continue
        if pasta.name.casefold().endswith(" - prospect"):
            prospects += 1
            continue
        pastas.append(pasta)
    # O nome completo prevalece. Uma abreviação precisa identificar uma só conta.
    nomes, abreviacoes = {}, {}
    for pasta in pastas:
        nome = chave(pasta.name)
        nomes.setdefault(nome, set()).add(pasta)
        palavras = nome.split()
        for fim in range(1, len(palavras)):
            abreviacoes.setdefault(" ".join(palavras[:fim]), set()).add(pasta)
    por_conta = {}
    for linha in linhas:
        nome = chave(linha.cliente)
        candidatas = nomes.get(nome) or abreviacoes.get(nome, set())
        if len(candidatas) == 1:
            pasta, = candidatas
            por_conta.setdefault(pasta, set()).add(linha.numero)
    faltas, avisos, encerradas = [], [], []
    fora_do_quadro = set()
    for pasta in pastas:
        painel, erro = ler_painel(pasta)
        if erro:
            avisos.append(f"{pasta.name} · sem dado · {erro}")
        elif painel.encerrada:
            fora_do_quadro.update(por_conta.get(pasta, ()))
            if painel.saldo > 0:
                motivo = "sem recebimento" if painel.recebido == 0 else "com recebimento parcial"
                encerradas.append(f"{pasta.name} · encerrada {motivo}")
        elif painel.saldo > 0 and pasta not in por_conta:
            faltas.append(f"{pasta.name} · combinado sem linha · saldo {reais(painel.saldo)}")
    avisos.extend(encerradas)
    if prospects:
        avisos.append(f"{prospects} prospects sem contrato, ignorados" if prospects > 1
                      else "1 prospect sem contrato, ignorado")
    return faltas, avisos, fora_do_quadro


def apurar(raiz, hoje):
    linhas = ler_quadro(raiz, hoje)
    faltas, avisos_contas, fora_do_quadro = conferir_saldos(raiz, linhas)
    avisos = []
    vencidas, proximas, antigas, falhas = [], [], [], []
    for item in linhas:
        if item.numero in fora_do_quadro:
            continue
        if item.vencimento is None:
            if not item.desde or item.desde > hoje:
                avisos.append(f"{item.rotulo()} · sem data · sem dado de origem")
            elif (dias := (hoje - item.desde).days) > 15:
                antigas.append(f"{item.rotulo()} · sem data há {dias} dias")
            continue
        dias = (item.vencimento - hoje).days
        if dias < 0:
            ato = f"próximo ato {item.ato}" if item.ato else "sem próximo ato"
            vencidas.append(f"{item.rotulo()} · vencido em {item.vencimento:%d/%m/%Y} · {ato}")
            if not item.ato:
                falhas.append(vencidas[-1])
        elif dias <= 7:
            proximas.append(f"{item.rotulo()} · vence em 7 dias ou menos ({item.vencimento:%d/%m/%Y})")
    return vencidas + proximas + antigas + faltas, falhas + faltas, avisos + avisos_contas


def listar(raiz=RAIZ, hoje=None):
    itens, _, avisos = apurar(Path(raiz), hoje or date.today())
    return itens + avisos


def verificar(raiz=RAIZ, hoje=None):
    _, falhas, avisos = apurar(Path(raiz), hoje or date.today())
    return not falhas, falhas + avisos


def rascunho(raiz, hoje, numero):
    linhas = ler_quadro(raiz, hoje)
    item = next((i for i in linhas if i.numero == numero), None)
    if not item or numero in conferir_saldos(raiz, linhas)[2]:
        raise ValueError(f"Linha {numero} fora dos lançamentos em aberto de A receber")
    prazo = f"Vencimento em {item.vencimento:%d/%m/%Y}" if item.vencimento else "Sem data de vencimento"
    acao = item.ato or "Conferir o recebimento e definir o próximo ato."
    texto = (f"# Lembrete para o operador · {hoje:%d/%m/%Y}\n\n{item.rotulo()}\n\n"
             f"{prazo}. {acao}\n\nRascunho interno. Nada enviado.\n")
    pasta = raiz / ROTINAS
    if pasta.resolve() != raiz.resolve() / ROTINAS:
        raise ValueError("Destino de rascunho redirecionado")
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo = pasta / f"LEMBRETE-{hoje}-linha-{numero}.md"
    with arquivo.open("x", encoding="utf-8") as saida:
        saida.write(texto)
    return arquivo


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raiz", type=Path, default=RAIZ)
    parser.add_argument("--hoje", type=date.fromisoformat, default=date.today())
    modo = parser.add_mutually_exclusive_group(required=True)
    modo.add_argument("--listar", action="store_true")
    modo.add_argument("--verificar", action="store_true")
    modo.add_argument("--rascunho", type=int, metavar="LINHA", help="número da linha no livro")
    args = parser.parse_args(argv)
    try:
        if args.rascunho is not None:
            print(rascunho(args.raiz, args.hoje, args.rascunho))
        elif args.verificar:
            ok, linhas = verificar(args.raiz, args.hoje)
            print("\n".join(linhas) or "Sem falhas em A receber.")
            return 0 if ok else 1
        else:
            print("\n".join(listar(args.raiz, args.hoje)) or "Nada hoje.")
    except (OSError, ValueError) as erro:
        print(f"A receber · {erro}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
