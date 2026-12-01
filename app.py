"""
app.py - Servidor do simulador RLC (Flask).

Rodar:   python app.py
Abrir:   http://127.0.0.1:5000

Rotas da API (todas respondem JSON):
    GET  /api/componentes   tabela de componentes (componentes.json)
    POST /api/simular       simula uma configuração
    POST /api/comparar      curvas de várias configurações na mesma escala
"""

import math

from flask import Flask, jsonify, request, send_from_directory

import componentes
import rlc

app = Flask(__name__, static_folder="static")
DB = componentes.carregar()


def limpar(obj):
    """JSON não aceita Infinity/NaN: troca por None (vira null no navegador)."""
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, dict):
        return {k: limpar(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [limpar(v) for v in obj]
    return obj


def montar_config(d):
    """Lê uma configuração enviada pela página e consulta a tabela de componentes.

    Campos aceitos: R, L, C, V (número ou texto como '4.7k'),
                    codR, codL, codC (código da tabela, opcional),
                    usarDCR (bool), tFim (opcional, em segundos).
    """
    valores, comp = {}, {}
    for t in ("R", "L", "C"):
        c = componentes.por_codigo(DB, t, d.get("cod" + t))
        if c:
            valores[t] = c["valor"]
        else:
            if d.get(t) in (None, ""):
                raise ValueError(f"informe o valor de {t}")
            valores[t] = rlc.ler_valor(d[t])
            c = componentes.por_valor(DB, t, valores[t])   # valor digitado bate com a tabela?
        comp[t] = c
    V = rlc.ler_valor(d.get("V", 10))
    usar_dcr = bool(d.get("usarDCR"))
    dcr = comp["L"]["resistenciaDC"] if usar_dcr and comp["L"] else 0.0
    t_fim = rlc.ler_valor(d["tFim"]) if d.get("tFim") not in (None, "") else None
    return {
        "R0": valores["R"], "dcr": dcr, "R": valores["R"] + dcr,
        "L": valores["L"], "C": valores["C"], "V": V,
        "usar_dcr": usar_dcr, "t_fim": t_fim, "comp": comp,
    }


@app.errorhandler(ValueError)
def erro_valor(e):
    return jsonify({"erro": str(e)}), 400


@app.get("/")
def pagina():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/api/componentes")
def api_componentes():
    return jsonify(DB)


@app.post("/api/simular")
def api_simular():
    cfg = montar_config(request.get_json(force=True) or {})
    sim = rlc.simular(cfg["R"], cfg["L"], cfg["C"], cfg["V"], cfg["t_fim"])
    p = sim["parametros"]
    freq = rlc.resposta_frequencia(cfg["R"], cfg["L"], cfg["C"], cfg["V"], p["f0"] / 20, p["f0"] * 20)
    return jsonify(limpar({
        "config": {
            "R": cfg["R"], "R0": cfg["R0"], "dcr": cfg["dcr"], "L": cfg["L"], "C": cfg["C"], "V": cfg["V"],
            "codigos": {t: (c["codigo"] if c else None) for t, c in cfg["comp"].items()},
            "componentes": cfg["comp"],
        },
        "parametros": p,
        "metricas": sim["metricas"],
        "tempo": {k: sim[k] for k in ("t", "vC", "i", "vR", "vL")},
        "t_fim": sim["t_fim"],
        "frequencia": freq,
        "avisos": componentes.verificar_limites(cfg, sim),
    }))


@app.post("/api/comparar")
def api_comparar():
    d = request.get_json(force=True) or {}
    grandeza = d.get("grandeza", "vC")
    if grandeza not in ("vC", "i", "vL", "vR", "vCn", "freq"):
        raise ValueError("grandeza inválida")
    cfgs = [montar_config(c) for c in d.get("configs", [])]
    if not cfgs:
        return jsonify({"series": []})

    series = []
    if grandeza == "freq":
        f0s = [rlc.parametros(c["R"], c["L"], c["C"])["f0"] for c in cfgs]
        f_min, f_max = min(f0s) / 20, max(f0s) * 20
        for c in cfgs:
            fr = rlc.resposta_frequencia(c["R"], c["L"], c["C"], c["V"], f_min, f_max, 800)
            series.append({"x": fr["f"], "y": fr["I"]})
    else:
        # mesma janela de tempo para todas: a maior entre as configurações
        t_fim = max(c["t_fim"] or rlc.tempo_automatico(rlc.parametros(c["R"], c["L"], c["C"])) for c in cfgs)
        for c in cfgs:
            s = rlc.simular(c["R"], c["L"], c["C"], c["V"], t_fim, 1500)
            y = [v / c["V"] for v in s["vC"]] if grandeza == "vCn" else s[grandeza]
            series.append({"x": s["t"], "y": y})
    return jsonify(limpar({"grandeza": grandeza, "series": series}))


if __name__ == "__main__":
    app.run(debug=True)
