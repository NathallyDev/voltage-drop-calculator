"""
rlc.py - Cálculos do circuito RLC série.

Circuito: fonte V -- chave (fecha em t = 0) -- R -- L -- C -- volta à fonte.
Condições iniciais: capacitor descarregado (vC = 0) e corrente nula (i = 0).

Equação do circuito:
    L di/dt + R i + vC = V,   com   i = C dvC/dt
    =>  vC'' + 2α vC' + ω0² vC = ω0² V

    α  = R / (2L)        fator de amortecimento (1/s)
    ω0 = 1 / sqrt(L C)   frequência natural (rad/s)
    ζ  = α / ω0          razão de amortecimento

Também pode ser usado direto pelo terminal:
    python rlc.py 47 10m 1u 10        (R  L  C  V)
"""

import math

# ---------------------------------------------------------------------------
# Leitura de valores com prefixo SI ("4.7k", "100n", "2,2m", "1e-6")
# ---------------------------------------------------------------------------
PREFIXOS = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3, "": 1.0,
            "k": 1e3, "K": 1e3, "M": 1e6, "G": 1e9}


def ler_valor(texto):
    """Converte texto como '4.7k' ou '100n' em número. Aceita também int/float."""
    if isinstance(texto, (int, float)):
        return float(texto)
    s = str(texto).strip().replace(",", ".")
    # remove a unidade no final, se houver (Ω, ohm, H, F, V, s)
    for unidade in ("ohms", "ohm", "Ω", "H", "F", "V", "s"):
        if s.endswith(unidade) and len(s) > len(unidade):
            s = s[: -len(unidade)].strip()
            break
    prefixo = ""
    if s and s[-1] in PREFIXOS and not s[-1].isdigit():
        prefixo, s = s[-1], s[:-1].strip()
    try:
        valor = float(s) * PREFIXOS[prefixo]
    except ValueError:
        raise ValueError(f"valor inválido: '{texto}'") from None
    if not math.isfinite(valor):
        raise ValueError(f"valor inválido: '{texto}'")
    return valor


# ---------------------------------------------------------------------------
# Parâmetros do circuito
# ---------------------------------------------------------------------------
def parametros(R, L, C):
    if R < 0:
        raise ValueError("R deve ser maior ou igual a 0")
    if L <= 0:
        raise ValueError("L deve ser maior que 0")
    if C <= 0:
        raise ValueError("C deve ser maior que 0")

    alfa = R / (2 * L)
    w0 = 1 / math.sqrt(L * C)
    zeta = alfa / w0
    if abs(zeta - 1) < 1e-6:
        tipo = "criticamente amortecido"
    elif zeta < 1:
        tipo = "subamortecido"
    else:
        tipo = "superamortecido"

    p = {
        "R": R, "L": L, "C": C,
        "alfa": alfa, "w0": w0, "zeta": zeta, "tipo": tipo,
        "f0": w0 / (2 * math.pi),
        "Q": math.sqrt(L / C) / R if R > 0 else math.inf,   # fator de qualidade
        "largura_banda": R / (2 * math.pi * L),             # Hz (f2 - f1)
        "R_critico": 2 * math.sqrt(L / C),                  # R que dá ζ = 1
        "wd": None, "fd": None, "s1": None, "s2": None,
    }
    if tipo == "subamortecido":
        p["wd"] = math.sqrt(w0 ** 2 - alfa ** 2)            # frequência amortecida
        p["fd"] = p["wd"] / (2 * math.pi)
    elif tipo == "superamortecido":
        r = math.sqrt(alfa ** 2 - w0 ** 2)
        p["s1"] = -alfa + r                                 # polo lento
        p["s2"] = -alfa - r                                 # polo rápido
    return p


def resposta_degrau(p, V, t):
    """Solução analítica no instante t. Retorna (vC, i, vR, vL)."""
    R, L, alfa = p["R"], p["L"], p["alfa"]
    if p["tipo"] == "subamortecido":
        wd = p["wd"]
        e = math.exp(-alfa * t)
        vC = V * (1 - e * (math.cos(wd * t) + (alfa / wd) * math.sin(wd * t)))
        i = V / (L * wd) * e * math.sin(wd * t)
    elif p["tipo"] == "criticamente amortecido":
        e = math.exp(-alfa * t)
        vC = V * (1 - e * (1 + alfa * t))
        i = V / L * t * e
    else:
        s1, s2 = p["s1"], p["s2"]
        e1, e2 = math.exp(s1 * t), math.exp(s2 * t)
        vC = V * (1 + (s2 * e1 - s1 * e2) / (s1 - s2))
        i = V / (L * (s1 - s2)) * (e1 - e2)
    vR = R * i
    vL = V - vR - vC                                        # lei das malhas
    return vC, i, vR, vL


def tempo_automatico(p):
    """Janela de tempo suficiente para ver o transitório acabar."""
    if p["tipo"] == "subamortecido":
        T = 2 * math.pi / p["wd"]
        t = min(6 / p["alfa"], 25 * T) if p["alfa"] > 0 else 10 * T
        return max(t, 2 * T)
    if p["tipo"] == "criticamente amortecido":
        return 10 / p["alfa"]
    return 6 / abs(p["s1"])


# ---------------------------------------------------------------------------
# Simulação no tempo
# ---------------------------------------------------------------------------
def simular(R, L, C, V, t_fim=None, n=1000):
    if V == 0:
        raise ValueError("V deve ser diferente de 0")
    p = parametros(R, L, C)
    if not t_fim or t_fim <= 0:
        t_fim = tempo_automatico(p)

    t, vC, i, vR, vL = [], [], [], [], []
    for k in range(n + 1):
        tk = t_fim * k / n
        a, b, c, d = resposta_degrau(p, V, tk)
        t.append(tk); vC.append(a); i.append(b); vR.append(c); vL.append(d)

    i_max = max(abs(x) for x in i)
    vC_max = max(vC)
    if p["tipo"] == "subamortecido":                       # 1º pico exato em t = π/ωd
        vC_max = max(vC_max, resposta_degrau(p, V, math.pi / p["wd"])[0])
    sobressinal = max(0.0, (vC_max - V) / V * 100)

    # tempo de acomodação: último instante fora da faixa de ±2% de V
    t_acomod = 0.0
    for k in range(n, -1, -1):
        if abs(vC[k] - V) > 0.02 * abs(V):
            t_acomod = t[k + 1] if k < n else None          # None = não acomodou na janela
            break

    return {
        "parametros": p,
        "V": V,
        "t_fim": t_fim,
        "t": t, "vC": vC, "i": i, "vR": vR, "vL": vL,
        "metricas": {
            "i_max": i_max,
            "vC_max": vC_max,
            "vL_max": max(abs(x) for x in vL),
            "sobressinal": sobressinal,
            "t_acomodacao": t_acomod,
            "potencia_R_max": R * i_max ** 2,
        },
    }


def simular_numerico(R, L, C, V, t_fim, passos=100000):
    """Integração numérica (Runge-Kutta 4ª ordem). Usada para conferir a solução analítica."""
    h = t_fim / passos
    vC, i = 0.0, 0.0

    def f(vC, i):
        return i / C, (V - R * i - vC) / L

    for _ in range(passos):
        k1 = f(vC, i)
        k2 = f(vC + h / 2 * k1[0], i + h / 2 * k1[1])
        k3 = f(vC + h / 2 * k2[0], i + h / 2 * k2[1])
        k4 = f(vC + h * k3[0], i + h * k3[1])
        vC += h / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
        i += h / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
    return vC, i


# ---------------------------------------------------------------------------
# Resposta em frequência (fonte senoidal de amplitude V, regime permanente)
# ---------------------------------------------------------------------------
def resposta_frequencia(R, L, C, V, f_min, f_max, n=600):
    f, I, fase, VC = [], [], [], []
    for k in range(n + 1):
        fk = f_min * (f_max / f_min) ** (k / n)              # escala logarítmica
        w = 2 * math.pi * fk
        X = w * L - 1 / (w * C)                              # reatância total
        Z = math.hypot(R, X)                                 # impedância
        f.append(fk)
        if Z == 0:                                           # R = 0 exatamente em f0
            I.append(math.inf); VC.append(math.inf); fase.append(0.0)
            continue
        I.append(abs(V) / Z)
        fase.append(-math.degrees(math.atan2(X, R)))         # fase da corrente
        VC.append(abs(V) / (Z * w * C))
    return {"f": f, "I": I, "fase": fase, "VC": VC}


# ---------------------------------------------------------------------------
# Uso pelo terminal
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys
    if len(sys.argv) != 5:
        print("uso: python rlc.py R L C V      ex.: python rlc.py 47 10m 1u 10")
        sys.exit(1)
    R, L, C, V = (ler_valor(x) for x in sys.argv[1:])
    s = simular(R, L, C, V)
    p, m = s["parametros"], s["metricas"]
    print(f"Tipo de resposta ........ {p['tipo']}")
    print(f"zeta .................... {p['zeta']:.4f}")
    print(f"alfa .................... {p['alfa']:.4g} 1/s")
    print(f"f0 ...................... {p['f0']:.4g} Hz")
    if p["fd"]:
        print(f"fd ...................... {p['fd']:.4g} Hz")
    print(f"Q ....................... {p['Q']:.4g}")
    print(f"R crítico ............... {p['R_critico']:.4g} ohm")
    print(f"Corrente de pico ........ {m['i_max']:.4g} A")
    print(f"vC máximo ............... {m['vC_max']:.4g} V")
    print(f"Sobressinal ............. {m['sobressinal']:.1f} %")
    ta = m["t_acomodacao"]
    print(f"Tempo de acomodação 2% .. {ta:.4g} s" if ta is not None else "Tempo de acomodação 2% .. fora da janela")
