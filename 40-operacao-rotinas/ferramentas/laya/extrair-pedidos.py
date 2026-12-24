"""Extrai pedidos humanos dos JSONL locais do Claude Code. A saída é interna."""
import argparse
from collections import Counter
import json
from pathlib import Path
import random
import re
import tempfile

RAIZ = Path(__file__).resolve().parents[3]
# pasta de sessões que o Claude Code dá a este repo: o caminho da raiz com todo caractere fora de [A-Za-z0-9] trocado por "-"
FONTE_PADRAO = Path.home() / ".claude/projects" / re.sub(r"[^A-Za-z0-9]", "-", str(RAIZ))
SAIDA_PADRAO = Path(__file__).with_name("dados") / "pedidos-reais.jsonl"
CONTEUDO_AUTOMATICO = re.compile(
    r"<(system-reminder|pasted_content|local-command-stdout|local-command-stderr|tool_result)\b[^>]*>"
    r".*?(?:</\1\s*>|\Z)", re.IGNORECASE | re.DOTALL,
)
ARVORE = re.compile(r"00-core/roteador/ARVORE-(NEGOCIO|CONTA|LEITURA|ESCRITA|OPERACAO|CASA|JURIDICO)\.md")
MODELO = re.compile(r"\b(haiku|sonnet|opus)\b", re.IGNORECASE)


def blocos(mensagem):
    conteudo = mensagem.get("content")
    if isinstance(conteudo, str):
        return [{"type": "text", "text": conteudo}]
    return [b for b in conteudo if isinstance(b, dict)] if isinstance(conteudo, list) else []


def caminho_relativo(valor, raiz, cwd):
    if not isinstance(valor, str) or not valor.strip():
        return None
    try:
        caminho = (cwd / Path(valor)).resolve()
        return caminho.relative_to(raiz).as_posix()
    except (OSError, RuntimeError, ValueError):
        return None


def pedidos_da_sessao(arquivo, raiz):
    atual = None
    agente_visto = False
    turno = 0
    with arquivo.open(encoding="utf-8-sig") as entrada:
        for linha in entrada:
            try:
                evento = json.loads(linha)
            except (TypeError, ValueError):
                continue
            if not isinstance(evento, dict) or evento.get("isMeta") or evento.get("isSidechain") or evento.get("isCompactSummary"):
                continue
            mensagem = evento.get("message")
            if not isinstance(mensagem, dict):
                continue
            partes = blocos(mensagem)
            tipo = evento.get("type")
            if tipo == "user" and mensagem.get("role", tipo) == "user":
                textos = [CONTEUDO_AUTOMATICO.sub("", b["text"]).strip()
                          for b in partes if b.get("type") == "text" and isinstance(b.get("text"), str)]
                texto = "\n\n".join(filter(None, textos))
                if not texto:
                    continue
                if atual:
                    yield atual
                atual = None
                agente_visto = False
                turno += 1
                if len(re.findall(r"\b[^\W_]+\b", texto)) < 4:
                    continue
                timestamp = evento.get("timestamp")
                atual = {
                    "sessao": evento.get("sessionId") or arquivo.stem,
                    "data": timestamp[:10] if isinstance(timestamp, str) else "",
                    "turno": turno,
                    "pedido": texto,
                    "arquivos_lidos": [],
                    "arvore_lida": None,
                    "modelo_subagente": None,
                }
            if tipo != "assistant" or mensagem.get("role", tipo) != "assistant" or not atual:
                continue
            cwd = evento.get("cwd")
            cwd = Path(cwd) if isinstance(cwd, str) and Path(cwd).is_absolute() else raiz
            for bloco in partes:
                argumentos = bloco.get("input")
                if bloco.get("type") != "tool_use" or not isinstance(argumentos, dict):
                    continue
                nome = bloco.get("name")
                if nome in ("Read", "Grep", "Glob"):
                    parametro = "file_path" if nome == "Read" else "path"
                    caminho = caminho_relativo(argumentos.get(parametro), raiz, cwd)
                    if caminho is None:
                        continue
                    lidos = atual["arquivos_lidos"]
                    if caminho not in lidos and len(lidos) < 5:
                        lidos.append(caminho)
                    correspondencia = ARVORE.fullmatch(caminho)
                    if correspondencia and not atual["arvore_lida"]:
                        atual["arvore_lida"] = correspondencia[1]
                if nome == "Agent" and not agente_visto:
                    agente_visto = True
                    modelo = MODELO.search(str(argumentos.get("model") or ""))
                    if modelo:
                        atual["modelo_subagente"] = modelo[1].lower()
    if atual:
        yield atual


def resumo(pedidos):
    arvores = Counter(p["arvore_lida"] for p in pedidos if p["arvore_lida"])
    modelos = Counter(p["modelo_subagente"] for p in pedidos if p["modelo_subagente"])
    linhas = ["# Pedidos reais do operador", "", "## Resumo", "",
              f"- Total de pedidos: {len(pedidos)}",
              f"- Com árvore lida: {sum(arvores.values())}",
              f"- Com modelo de subagente: {sum(modelos.values())}"]
    for titulo, contagem in (("Árvores lidas", arvores), ("Modelos de subagente", modelos)):
        linhas += ["", f"### {titulo}", ""]
        linhas.extend(f"- {chave}: {valor}" for chave, valor in sorted(contagem.items()))
        if not contagem:
            linhas.append("- Nenhum registro.")
    linhas += ["", "### Amostra com semente 42"]
    for p in random.Random(42).sample(pedidos, min(10, len(pedidos))):
        linhas += ["", f"#### {p['data']} · sessão {p['sessao']} · turno {p['turno']}", ""]
        linhas.extend(f"> {linha}" for linha in p["pedido"].splitlines())
    return "\n".join(linhas) + "\n"


def gravar(caminho, texto):
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                         dir=caminho.parent, delete=False) as arquivo:
            temp = Path(arquivo.name)
            arquivo.write(texto)
        temp.replace(caminho)
    finally:
        if temp is not None and temp.exists():
            temp.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fonte", type=Path, default=FONTE_PADRAO)
    parser.add_argument("--raiz", type=Path, default=RAIZ)
    parser.add_argument("--saida", type=Path, default=SAIDA_PADRAO)
    args = parser.parse_args()
    if not args.fonte.is_dir():
        parser.error("diretório de origem não encontrado")
    raiz = args.raiz.resolve()
    sessoes = sorted(args.fonte.glob("*.jsonl"))
    if not sessoes:
        parser.error("nenhuma sessão JSONL encontrada na origem")
    if args.saida.resolve() in {f.resolve() for f in sessoes}:
        parser.error("a saída não pode sobrescrever uma sessão de origem")
    pedidos = [pedido for arquivo in sessoes for pedido in pedidos_da_sessao(arquivo, raiz)]
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    arq_resumo = args.saida.with_name(args.saida.stem + "-RESUMO.md")
    gravar(args.saida, "".join(json.dumps(p, ensure_ascii=False) + "\n" for p in pedidos))
    gravar(arq_resumo, resumo(pedidos))
    print(f"{len(pedidos)} pedido(s) em {len(sessoes)} sessão(ões).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
