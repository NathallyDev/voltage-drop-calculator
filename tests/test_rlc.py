"""
Testes do simulador RLC.  Rodar na pasta do projeto com:   pytest -v
"""

import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import rlc  # noqa: E402
from app import app  # noqa: E402

L, C, V = 10e-3, 1e-6, 10.0          # ω0 = 10 000 rad/s, R crítico = 200 Ω


# ---------------------------------------------------------------- leitura de valores
@pytest.mark.parametrize("texto, esperado", [
    ("47", 47), ("4.7k", 4700), ("4,7k", 4700), ("10m", 0.01), ("1u", 1e-6),
    ("1µ", 1e-6), ("100n", 1e-7), ("22p", 22e-12), ("1M", 1e6), ("1e-6", 1e-6),
    ("10mH", 0.01), ("100 Ω", 100), (5, 5.0),
])
def test_ler_valor(texto, esperado):
    assert rlc.ler_valor(texto) == pytest.approx(esperado)


@pytest.mark.parametrize("texto", ["abc", "", "k", "1x", "nan"])
def test_ler_valor_invalido(texto):
    with pytest.raises(ValueError):
        rlc.ler_valor(texto)


# ---------------------------------------------------------------- parâmetros
@pytest.mark.parametrize("R, tipo", [
    (0, "subamortecido"), (47, "subamortecido"),
    (200, "criticamente amortecido"), (1000, "superamortecido"),
])
def test_tipo_de_amortecimento(R, tipo):
    assert rlc.parametros(R, L, C)["tipo"] == tipo


def test_parametros_valores_conhecidos():
    p = rlc.parametros(47, L, C)
    assert p["w0"] == pytest.approx(10000)
    assert p["f0"] == pytest.approx(1591.55, rel=1e-4)
    assert p["alfa"] == pytest.approx(2350)
    assert p["zeta"] == pytest.approx(0.235)
    assert p["R_critico"] == pytest.approx(200)
    assert p["Q"] == pytest.approx(100 / 47)


@pytest.mark.parametrize("R, L_, C_", [(-1, L, C), (10, 0, C), (10, L, 0)])
def test_parametros_invalidos(R, L_, C_):
    with pytest.raises(ValueError):
        rlc.parametros(R, L_, C_)


# ---------------------------------------------------------------- resposta no tempo
@pytest.mark.parametrize("R", [0, 47, 200, 1000])
def test_analitico_igual_ao_numerico(R):
    """A fórmula analítica tem que bater com a integração numérica (Runge-Kutta)."""
    p = rlc.parametros(R, L, C)
    for t in (0.2e-3, 0.7e-3, 1.3e-3):
        vC, i, _, _ = rlc.resposta_degrau(p, V, t)
        vC_num, i_num = rlc.simular_numerico(R, L, C, V, t, passos=20000)
        assert vC == pytest.approx(vC_num, abs=1e-6)
        assert i == pytest.approx(i_num, abs=1e-8)


@pytest.mark.parametrize("R", [0, 47, 200, 1000])
def test_condicoes_iniciais(R):
    vC, i, vR, vL = rlc.resposta_degrau(rlc.parametros(R, L, C), V, 0.0)
    assert vC == pytest.approx(0, abs=1e-12)
    assert i == pytest.approx(0, abs=1e-12)
    assert vL == pytest.approx(V)            # em t = 0 toda a tensão está no indutor


@pytest.mark.parametrize("R", [47, 200, 1000])
def test_valor_final(R):
    s = rlc.simular(R, L, C, V)
    assert s["vC"][-1] == pytest.approx(V, rel=0.03)    # capacitor carrega até V
    assert abs(s["i"][-1]) < 0.03 * s["metricas"]["i_max"]


def test_lei_das_malhas():
    s = rlc.simular(47, L, C, V)
    for k in range(0, len(s["t"]), 50):
        assert s["vR"][k] + s["vL"][k] + s["vC"][k] == pytest.approx(V)


def test_sobressinal_formula_teorica():
    p = rlc.parametros(47, L, C)
    z = p["zeta"]
    teorico = 100 * math.exp(-z * math.pi / math.sqrt(1 - z ** 2))
    assert rlc.simular(47, L, C, V)["metricas"]["sobressinal"] == pytest.approx(teorico, rel=1e-6)


def test_sem_sobressinal_quando_nao_oscila():
    assert rlc.simular(200, L, C, V)["metricas"]["sobressinal"] == 0
    assert rlc.simular(1000, L, C, V)["metricas"]["sobressinal"] == 0


# ---------------------------------------------------------------- ressonância
def test_pico_de_corrente_na_ressonancia():
    p = rlc.parametros(47, L, C)
    fr = rlc.resposta_frequencia(47, L, C, V, p["f0"] / 20, p["f0"] * 20, 2000)
    k = max(range(len(fr["I"])), key=lambda j: fr["I"][j])
    assert fr["f"][k] == pytest.approx(p["f0"], rel=0.01)
    assert fr["I"][k] == pytest.approx(V / 47, rel=1e-3)        # na ressonância Z = R
    assert fr["fase"][k] == pytest.approx(0, abs=1)


def test_tensao_no_capacitor_na_ressonancia_vale_QV():
    p = rlc.parametros(10, L, C)
    fr = rlc.resposta_frequencia(10, L, C, V, p["f0"], p["f0"], 1)
    assert fr["VC"][0] == pytest.approx(p["Q"] * V)


# ---------------------------------------------------------------- API (servidor Flask)
@pytest.fixture
def cliente():
    app.config["TESTING"] = True
    return app.test_client()


def test_api_componentes(cliente):
    r = cliente.get("/api/componentes")
    assert r.status_code == 200
    d = r.get_json()
    assert {"resistores", "indutores", "capacitores", "exemplos"} <= d.keys()
    assert len(d["resistores"]) > 0


def test_pagina_principal(cliente):
    r = cliente.get("/")
    assert r.status_code == 200
    assert b"Simulador de circuito RLC" in r.data


def test_api_simular_por_valor(cliente):
    r = cliente.post("/api/simular", json={"R": "47", "L": "10m", "C": "1u", "V": "10"})
    assert r.status_code == 200
    d = r.get_json()
    assert d["parametros"]["tipo"] == "subamortecido"
    assert d["metricas"]["sobressinal"] == pytest.approx(46.8, abs=0.1)
    assert d["config"]["codigos"] == {"R": "R005", "L": "L010", "C": "C009"}   # achou na tabela
    assert len(d["tempo"]["t"]) == len(d["tempo"]["vC"]) == 1001


def test_api_simular_por_codigo_com_resistencia_do_fio(cliente):
    r = cliente.post("/api/simular", json={"codR": "R005", "codL": "L010", "codC": "C009", "V": 10, "usarDCR": True})
    d = r.get_json()
    assert d["config"]["R"] == pytest.approx(47 + 20)          # 20 Ω do fio do L010


def test_api_avisos_de_limite(cliente):
    d = cliente.post("/api/simular", json={"codR": "R005", "codL": "L010", "codC": "C009", "V": 10}).get_json()
    assert any("corrente máxima do indutor" in a for a in d["avisos"])


def test_api_R_zero_nao_quebra_o_json(cliente):
    d = cliente.post("/api/simular", json={"R": "0", "L": "10m", "C": "1u", "V": "10"}).get_json()
    assert d["parametros"]["Q"] is None                        # Q infinito vira null


@pytest.mark.parametrize("corpo", [
    {"R": "47", "L": "0", "C": "1u", "V": "10"},
    {"R": "abc", "L": "10m", "C": "1u", "V": "10"},
    {"R": "47", "L": "10m", "C": "1u", "V": "0"},
    {"codR": "X999", "L": "10m", "C": "1u", "V": "10"},
])
def test_api_erros_retornam_400(cliente, corpo):
    r = cliente.post("/api/simular", json=corpo)
    assert r.status_code == 400
    assert "erro" in r.get_json()


@pytest.mark.parametrize("grandeza", ["vC", "i", "vL", "vCn", "freq"])
def test_api_comparar(cliente, grandeza):
    configs = [{"R": R, "L": "10m", "C": "1u", "V": "10"} for R in ("47", "200", "1k")]
    d = cliente.post("/api/comparar", json={"grandeza": grandeza, "configs": configs}).get_json()
    assert len(d["series"]) == 3
    assert d["series"][0]["x"] == d["series"][2]["x"]          # mesmo eixo para todas
