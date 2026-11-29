"""Contrato do orçamento antes de tocar no transporte do SDR."""
from datetime import datetime
from unittest.mock import Mock, patch

import sdr


def main():
    agora = datetime(2026, 11, 26, 10)
    cotacao = dict(entrada_microusd_token=1, saida_microusd_token=2, sobrecarga_tokens=1,
                   vigente_ate=agora.date().isoformat())
    cfg = {"recuperacao": {"api": {sdr.MODELO: cotacao}}}
    transporte = Mock(side_effect=AssertionError("o limite deve bloquear o transporte"))
    with patch.object(sdr, "sistema", return_value="x"), patch.object(sdr, "chave") as credencial:
        argumentos = dict(modelo=sdr.MODELO, timeout=10, cfg=cfg)
        assert sdr._pedido_anthropic("x", limite=771, t=agora, **argumentos)[0]["max_tokens"] == 384
        resultado = sdr.chamar_modelo_limitado("x", limite=770, transporte=transporte, relogio=lambda: agora, **argumentos)
        assert resultado == (None, {"custo_usd": 0}, "limite_api"), resultado
        assert sdr.chamar_modelo_limitado(
            "x", limite=770, relogio=lambda: agora, **argumentos,
        ) == resultado
        transporte.assert_not_called()
        credencial.assert_not_called()
    print("ok: limite_api abaixo do mínimo, custo zero, transporte e credencial intocados")


if __name__ == "__main__":
    main()
