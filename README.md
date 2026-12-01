# Simulador de circuito RLC série

Backend em Python (Flask) que consulta a tabela de componentes e faz todos os cálculos.
A página HTML só mostra os resultados e desenha os gráficos.

```
simulador_rlc/
├── app.py             servidor Flask (API + página)
├── rlc.py             cálculos do circuito (também roda sozinho pelo terminal)
├── componentes.py     consulta à tabela de componentes e verificação de limites
├── componentes.json   tabela de resistores, indutores, capacitores e exemplos
├── requirements.txt   dependências (flask, pytest)
├── static/
│   └── index.html     interface (formulário + gráficos)
└── tests/
    └── test_rlc.py    testes automáticos
```

## 1. Instalar (uma vez só)

Precisa do Python 3.9 ou mais novo. Dentro da pasta `simulador_rlc`:

```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux / macOS:
source venv/bin/activate

pip install -r requirements.txt
```

(Se o comando `python` não existir, use `python3`. No Windows também funciona `py`.)

## 2. Rodar o simulador

```bash
python app.py
```

Abra no navegador: **http://127.0.0.1:5000**

Para parar o servidor: `Ctrl + C` no terminal.

> Abrir o `index.html` direto (dando dois cliques) **não funciona**: a página precisa do servidor
> Python para consultar os componentes e fazer as contas.

## 3. Testar

### 3.1 Testes automáticos

```bash
pytest -v
```

São 57 testes. Eles conferem:

- leitura de valores com prefixo (`4.7k`, `10m`, `1u`...);
- classificação do amortecimento (sub, crítico, super);
- **fórmula analítica × integração numérica (Runge-Kutta)**: as duas têm que dar o mesmo resultado;
- condições iniciais (vC = 0, i = 0) e valor final (vC → V);
- lei das malhas: vR + vL + vC = V em todo instante;
- sobressinal igual à fórmula teórica 100·e^(−ζπ/√(1−ζ²));
- ressonância: pico de corrente em f₀, com I = V/R e v_C = Q·V;
- a API: respostas certas, avisos de limite e erro 400 para valores inválidos.

### 3.2 Pelo terminal, sem servidor

```bash
python rlc.py 47 10m 1u 10        # R  L  C  V
```

Saída esperada:

```
Tipo de resposta ........ subamortecido
zeta .................... 0.2350
f0 ...................... 1592 Hz
Sobressinal ............. 46.8 %
...
```

### 3.3 Conferir na mão (valores para comparar)

Com L = 10 mH e C = 1 µF: ω₀ = 1/√(LC) = 10 000 rad/s, f₀ ≈ 1592 Hz e R crítico = 2√(L/C) = 200 Ω.

| R      | Tipo esperado           | ζ     | Sobressinal |
|--------|-------------------------|-------|-------------|
| 47 Ω   | subamortecido           | 0,235 | 46,8 %      |
| 200 Ω  | criticamente amortecido | 1,00  | 0 %         |
| 1 kΩ   | superamortecido         | 5,00  | 0 %         |

### 3.4 Testar a API direto (com o servidor rodando)

```bash
curl http://127.0.0.1:5000/api/componentes

curl -X POST http://127.0.0.1:5000/api/simular \
     -H "Content-Type: application/json" \
     -d "{\"R\": \"47\", \"L\": \"10m\", \"C\": \"1u\", \"V\": \"10\"}"
```

## API

| Rota                   | Método | O que faz                                                    |
|------------------------|--------|--------------------------------------------------------------|
| `/api/componentes`     | GET    | devolve a tabela `componentes.json`                          |
| `/api/simular`         | POST   | simula uma configuração e devolve parâmetros, curvas e avisos |
| `/api/comparar`        | POST   | devolve curvas de várias configurações no mesmo eixo          |

Corpo de `/api/simular`:

```json
{ "R": "47", "L": "10m", "C": "1u", "V": "10",
  "codR": "", "codL": "L010", "codC": "",
  "usarDCR": false, "tFim": "" }
```

- `R`, `L`, `C`, `V`: valores (aceitam prefixos).
- `codR`, `codL`, `codC`: código de um componente da tabela (opcional). Se vier, o valor sai da tabela.
- `usarDCR`: soma a resistência do fio do indutor ao R.
- `tFim`: tempo final em segundos (vazio = automático).

Corpo de `/api/comparar`: `{ "grandeza": "vC", "configs": [ {...}, {...} ] }`,
com `grandeza` igual a `vC`, `i`, `vL`, `vR`, `vCn` (vC/V) ou `freq`.

## Cadastrar componentes

Edite `componentes.json` e reinicie o servidor. Unidades sempre em SI sem prefixo:
`valor` em Ω / H / F, `potencia` em W, `resistenciaDC` em Ω, `correnteMax` em A, `tensaoMax` em V,
`tolerancia` em %.

## Modelo usado

Fonte contínua V ligada em t = 0, capacitor descarregado:
L·di/dt + R·i + v_C = V, com i = C·dv_C/dt.

α = R/(2L), ω₀ = 1/√(LC), ζ = α/ω₀. As fórmulas de cada caso estão em `rlc.py`
e na seção "Fórmulas usadas" da página.
