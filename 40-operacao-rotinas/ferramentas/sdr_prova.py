"""Prova da régua integral, emitida pelo escritor e verificada pelo mensageiro."""
import hashlib
import hmac
import json
import os
import re


def versao_regua(cfg, fonte):
    regra = {k: v for k, v in cfg.items() if k not in ("recuperacao", "conversa", "indicacao")}
    with open(fonte, encoding="utf-8-sig", newline="") as arquivo:
        codigo = arquivo.read()
    versao = codigo + "\n" + json.dumps(regra, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(versao.encode("utf-8")).hexdigest()


def normalizar_destino(destino):
    destino = (destino or "").strip()
    if "@" in destino:
        return destino
    numero = re.sub(r"\D", "", destino)
    return numero + "@s.whatsapp.net" if numero else ""


def _mac(item, regua):
    chave = os.environ.get("SDR_LINT_CHAVE", "").encode("utf-8")
    if len(chave) < 32:
        return None
    dados = ["sdr/lint-integral/aprovado/v1", regua, item["origem"], normalizar_destino(item["para"]),
             item["instancia"], item["turno_sdr"], bool(item.get("resposta_lead")),
             hashlib.sha256(item["texto"].encode("utf-8")).hexdigest()]
    mensagem = json.dumps(dados, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hmac.new(chave, mensagem, hashlib.sha256).hexdigest()


def abertura_indicacao(origem, destino, instancia, texto, vinculo):
    # O vínculo ocupa o lugar da rajada apenas no envelope assinado.
    return dict(origem=origem, para=destino, instancia=instancia, texto=texto, turno_sdr={"indicacao": vinculo})


def emitir(item, regua, lint):
    if lint != []:
        return None
    assinatura = _mac(item, regua)
    return {"regua": regua, "assinatura": assinatura} if assinatura else None


def confere(item):
    prova = item.get("prova_lint")
    if not isinstance(prova, dict):
        return False
    regua, assinatura = prova.get("regua"), prova.get("assinatura")
    if not all(isinstance(v, str) and re.fullmatch(r"[a-f0-9]{64}", v) for v in (regua, assinatura)):
        return False
    esperada = _mac(item, regua)
    return bool(esperada and hmac.compare_digest(esperada, assinatura))


def _mac_redacao(item, dados):
    chave = os.environ.get("SDR_LINT_CHAVE", "").encode("utf-8")
    if len(chave) < 32:
        return None
    corpo = ["sdr/redacao/044f6", dados, item["origem"], normalizar_destino(item["para"]),
             item["instancia"], item.get("turno_sdr"), bool(item.get("resposta_lead")),
             hashlib.sha256(item["texto"].encode("utf-8")).hexdigest(), item.get("agenda_044c"),
             item.get("chave_toque_sdr"), item.get("chave_resposta_sdr"), item.get("experimento"),
             item.get("visto_ate") if not item.get("turno_sdr") else None, item.get("recibo_indicador"),
             item.get("por") or "sdr", bool(item.get("aprovado")),
             item.get("nao_antes") if not item.get("turno_sdr") else None]
    mensagem = json.dumps(corpo, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hmac.new(chave, mensagem, hashlib.sha256).hexdigest()


def emitir_redacao(item, modelo, regua, contexto):
    dados = dict(modelo=modelo, diretriz=regua, contexto=contexto)
    assinatura = _mac_redacao(item, dados)
    return dict(dados=dados, assinatura=assinatura) if assinatura else None


def conferir_redacao(item):
    prova = item.get("redacao_sdr")
    if not isinstance(prova, dict):
        return False
    dados, assinatura = prova.get("dados"), prova.get("assinatura")
    if (not isinstance(dados, dict) or set(dados) != {"modelo", "diretriz", "contexto"}
            or not all(isinstance(v, str) and v for v in dados.values())
            or not isinstance(assinatura, str) or not re.fullmatch(r"[a-f0-9]{64}", assinatura)):
        return False
    esperada = _mac_redacao(item, dados)
    return bool(esperada and hmac.compare_digest(esperada, assinatura))


def hash_rajada(mensagens):
    dados = sorted((m["ts"], m["id"], (m.get("texto") or "")[:200]) for m in mensagens)
    return hashlib.sha256(json.dumps(dados, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()
