"""
componentes.py - Consulta à base de dados de componentes (componentes.json).

Unidades usadas no JSON (SI, sem prefixo):
    valor          ohm (resistor), henry (indutor), farad (capacitor)
    potencia       watt
    resistenciaDC  ohm (resistência do fio da bobina)
    correnteMax    ampère
    tensaoMax      volt
    tolerancia     %
"""

import json
import os

ARQUIVO_PADRAO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "componentes.json")
LISTA = {"R": "resistores", "L": "indutores", "C": "capacitores"}


def carregar(caminho=ARQUIVO_PADRAO):
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def por_codigo(db, tipo, codigo):
    """Busca um componente pelo código (ex.: 'R005'). tipo = 'R', 'L' ou 'C'."""
    if not codigo:
        return None
    for c in db[LISTA[tipo]]:
        if c["codigo"] == codigo:
            return c
    raise ValueError(f"componente '{codigo}' não existe na tabela")


def por_valor(db, tipo, valor):
    """Primeiro componente da tabela com o mesmo valor (ou None)."""
    for c in db[LISTA[tipo]]:
        if abs(c["valor"] - valor) <= 1e-9 * abs(valor):
            return c
    return None


def verificar_limites(cfg, sim):
    """Compara os resultados da simulação com os limites de catálogo dos componentes."""
    p, m = sim["parametros"], sim["metricas"]
    V, R = abs(cfg["V"]), cfg["R"]
    cR, cL, cC = cfg["comp"]["R"], cfg["comp"]["L"], cfg["comp"]["C"]
    avisos = []

    if cC:
        if m["vC_max"] > cC["tensaoMax"]:
            avisos.append(f"Degrau: v_C chega a {m['vC_max']:.3g} V, acima da tensão máxima "
                          f"do capacitor {cC['codigo']} ({cC['tensaoMax']} V).")
        if p["Q"] * V > cC["tensaoMax"]:
            vcr = "infinita (R = 0)" if p["Q"] == float("inf") else f"{p['Q'] * V:.3g} V"
            avisos.append(f"Ressonância (AC): v_C = Q·V = {vcr}, acima da tensão "
                          f"máxima do capacitor ({cC['tensaoMax']} V).")
        if cC["tipo"] == "Eletrolítico" and cfg["V"] < 0:
            avisos.append("Capacitor eletrolítico é polarizado: tensão negativa pode danificá-lo.")
    if cL:
        if m["i_max"] > cL["correnteMax"]:
            avisos.append(f"Degrau: corrente de pico {m['i_max']:.3g} A acima da corrente máxima "
                          f"do indutor {cL['codigo']} ({cL['correnteMax']} A).")
        if R > 0 and V / R > cL["correnteMax"]:
            avisos.append(f"Ressonância (AC): corrente V/R = {V / R:.3g} A acima da corrente "
                          f"máxima do indutor ({cL['correnteMax']} A).")
        if not cfg["usar_dcr"] and cL["resistenciaDC"] > 0.1 * max(cfg["R0"], 1e-12):
            avisos.append(f"O fio do indutor tem {cL['resistenciaDC']} Ω, mais de 10% de R. "
                          "Marque “somar a resistência do fio” para um resultado mais realista.")
    if cR and cfg["R0"] > 0 and R > 0:
        p_ac = V ** 2 / (2 * R) * (cfg["R0"] / R)       # potência média no resistor na ressonância
        if p_ac > cR["potencia"]:
            avisos.append(f"Ressonância (AC): potência média no resistor ≈ {p_ac:.3g} W, "
                          f"acima dos {cR['potencia']} W do {cR['codigo']}.")
    return avisos
