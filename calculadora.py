"""Converte os campos da interface e reutiliza os algoritmos do projeto."""
import ast
import math
import re
from fractions import Fraction

from expressoes.derivada import calcular_derivada
from expressoes.funcoes import analisar, ler_funcao, ler_ponto
from expressoes.latex import normalizar_formulario
from expressoes.notacao import (derivada_mathml, solucao_mathml, valor_aproximado_mathml,
                                valor_exato_mathml, valor_inicial_mathml)
from metodos.adams_bashforth_4ordem import adams_bashforth_4ordem
from metodos.bissecao import bissecao, meia_largura
from metodos.euler import euler
from metodos.euler_modificado import euler_modificado
from metodos.newton import newton
from metodos.ponto_medio import ponto_medio
from metodos.runge_kutta_4ordem import runge_kutta_4ordem
from metodos.runge_kutta_sistemas import runge_kutta_sistemas


METODOS = {
    "bissecao": ("Bisseção", bissecao),
    "newton": ("Newton", newton),
    "euler": ("Euler", euler),
    "ponto_medio": ("Ponto médio", ponto_medio),
    "euler_modificado": ("Euler modificado", euler_modificado),
    "rk4": ("Runge-Kutta · 4ª ordem", runge_kutta_4ordem),
    "sistemas": ("Runge-Kutta · sistemas", runge_kutta_sistemas),
    "adams": ("Adams-Bashforth · 4ª ordem", adams_bashforth_4ordem),
}
MAX_PASSOS = 5000
MAX_PASSOS_COMPONENTES = 25_000
MAX_CUSTO_CALCULO = 500_000
AVALIACOES_POR_PASSO = {"euler": 1, "ponto_medio": 2, "euler_modificado": 2, "rk4": 4, "sistemas": 4}
INICIOS_ADAMS = ("rk4", "exata", "informar")


def normalizar(expressao, *, decimal_com_virgula=False):
    texto = str(expressao).strip()
    if not texto or len(texto) > 2000:
        raise ValueError("Informe uma expressão com até 2000 caracteres.")
    if decimal_com_virgula:
        texto = texto.replace(",", ".")
    for antes, depois in {"−": "-", "–": "-", "×": "*", "·": "*", "π": "pi",
                          "²": "^2", "³": "^3", "⁴": "^4"}.items():
        texto = texto.replace(antes, depois)
    texto = re.sub(r"√\s*\(", "sqrt(", texto)
    texto = re.sub(r"√\s*([a-zA-Z]\w*|\d+(?:\.\d+)?)", r"sqrt(\1)", texto)
    texto = re.sub(r"(?<=\d)[ \t]*(?=\(|pi\b)", "*", texto)
    texto = re.sub(r"(?<=\))[ \t]*(?=[(a-zA-Z0-9])", "*", texto)
    return texto


def _compilar_valor(entrada):
    return ler_funcao(normalizar(entrada, decimal_com_virgula=True), ())


def valor(entrada):
    return _compilar_valor(entrada)()


def _ponto(entrada):
    return ler_ponto(normalizar(entrada, decimal_com_virgula=True))


def inteiro(entrada, nome, limite=MAX_PASSOS):
    v = valor(entrada)
    if not 1 <= v <= limite or v != int(v):
        raise ValueError(f"{nome} deve ser inteiro entre 1 e {limite}.")
    return int(v)


def _separar_valores(entrada, quantidade):
    # O ponto e vírgula separa valores; vírgulas decimais continuam válidas.
    texto = str(entrada).strip()
    separador = ";" if ";" in texto else ","
    return texto.split(separador, quantidade)


def _partes_do_vetor(entrada, quantidade):
    partes = _separar_valores(entrada, quantidade)
    if len(partes) != quantidade:
        raise ValueError(f"Informe {quantidade} valores iniciais.")
    return partes


def lista_valores(entrada, quantidade):
    return [valor(parte) for parte in _partes_do_vetor(entrada, quantidade)]


def _orcamento_restante(custo):
    if custo > MAX_CUSTO_CALCULO:
        raise ValueError("O cálculo excede o limite de trabalho. Reduza o número de passos ou "
                         "iterações, use menos equações ou simplifique as expressões.")
    return MAX_CUSTO_CALCULO - custo


def _passos_edo(a, b, h):
    if a >= b or h <= 0:
        raise ValueError("Use a < b e um passo h positivo.")
    # Subtraia os decimais antes de convertê-los em um passo binário.
    largura = Fraction(str(b)) - Fraction(str(a))
    quantidade = largura / Fraction(str(h))
    n = round(quantidade)
    if not 1 <= n <= MAX_PASSOS:
        raise ValueError(f"Escolha h para obter entre 1 e {MAX_PASSOS} passos.")
    if abs(quantidade - n) > Fraction(1, 10**9):
        raise ValueError("O passo h deve dividir o intervalo em partes iguais.")
    passo = float(largura / n)
    if a + passo <= a or b - passo >= b:
        raise ValueError("O passo é pequeno demais para a precisão disponível.")
    return n, passo


def derivar(dados):
    if not isinstance(dados, dict):
        raise ValueError("Envie a função para calcular a derivada.")
    dados = normalizar_formulario({"metodo": "newton", **dados})
    _, expressao = calcular_derivada(normalizar(dados.get("funcao", "")))
    return {"derivada": expressao, "mathml": derivada_mathml(expressao)}


def _inicio_adams(dados):
    inicio = dados.get("inicio")
    if inicio is None or inicio == "":
        # Exercícios anteriores ao seletor só indicavam a origem pelo campo iniciais.
        iniciais = dados.get("iniciais")
        return "informar" if iniciais is not None and str(iniciais).strip() else "rk4"
    if inicio not in INICIOS_ADAMS:
        raise ValueError("Escolha como obter w₁, w₂ e w₃.")
    return inicio


def _avaliar_exata(exata, t):
    try:
        return exata(t) if math.isfinite(t) else None
    except (ValueError, ArithmeticError, RecursionError):
        return None


def _amostras_exatas_adams(exata, a, h):
    tempos = [a + indice*h for indice in (1, 2, 3)]
    return [(t, _avaliar_exata(exata, t)) for t in tempos]


def _prever_inicio_adams(dados, inicio, exata):
    campos = ["a", "h"]
    b = dados.get("b")
    if b is not None and str(b).strip():
        campos.append("b")
    if inicio == "exata":
        funcao = ler_funcao(exata, ("t",))
        avaliacoes = 3
    else:
        expressao = normalizar_formulario({**dados, "metodo": "adams"}).get("funcao", "")
        funcao = ler_funcao(normalizar(expressao), ("t", "y"))
        campos.append("alfa")
        avaliacoes = 3 * AVALIACOES_POR_PASSO["rk4"]
    parametros = {campo: _compilar_valor(dados.get(campo, "")) for campo in campos}
    _orcamento_restante(avaliacoes * funcao.custo + sum(f.custo for f in parametros.values()))
    valores = {campo: avaliar() for campo, avaliar in parametros.items()}
    a, h = valores["a"], valores["h"]
    if h <= 0:
        return []
    if "b" in valores:
        b = valores["b"]
        n, h = _passos_edo(a, b, h)
        if n < 4:
            return []
    if inicio == "exata":
        return [valor_exato_mathml(i, f"{t:.10g}", f"{y:.10g}")
                for i, (t, y) in enumerate(_amostras_exatas_adams(funcao, a, h), start=1)
                if y is not None]
    historico = []
    runge_kutta_4ordem(funcao, a, a + 3*h, valores["alfa"], 3, historico, passo=h)
    return [valor_aproximado_mathml(i, f"{w:.10g}") for i, _, w in historico[1:]]


def notacao_adams(dados):
    if not isinstance(dados, dict):
        raise ValueError("Informe as expressões para exibir a notação.")
    exata = dados.get("exata")
    alfa = dados.get("alfa")
    iniciais = dados.get("iniciais")
    if any(texto is not None and not isinstance(texto, str) for texto in (exata, alfa, iniciais)):
        raise ValueError("As expressões devem ser textos.")

    inicio = _inicio_adams(dados)
    exata = normalizar(exata) if exata and exata.strip() else None
    linhas = []
    if alfa and alfa.strip():
        linhas.append(valor_inicial_mathml(normalizar(alfa, decimal_com_virgula=True), 0))
    if inicio == "informar" and iniciais and iniciais.strip():
        partes = _separar_valores(iniciais, 3)
        if len(partes) != 3:
            raise ValueError("Informe os três valores iniciais.")
        linhas.extend(valor_inicial_mathml(normalizar(parte, decimal_com_virgula=True), i)
                      for i, parte in enumerate(partes, start=1))
    elif (inicio == "exata" and exata) or (inicio == "rk4" and linhas):
        try:
            linhas.extend(_prever_inicio_adams(dados, inicio, exata))
        except (ValueError, ArithmeticError, RecursionError):
            # A prévia também roda durante a digitação, com campos incompletos.
            pass
    return {
        "exata": solucao_mathml(exata) if exata else None,
        "iniciais": linhas,
    }


def _preparar_inicio_adams(dados, inicio, a, h, exatas, custo):
    if inicio == "rk4":
        return None, _orcamento_restante(custo)
    if inicio == "informar":
        texto = dados.get("iniciais")
        if texto is None or not str(texto).strip():
            raise ValueError("Informe os valores w₁; w₂; w₃ ou escolha outra forma de obtê-los.")
        valores = [_compilar_valor(parte) for parte in _partes_do_vetor(texto, 3)]
        orcamento = _orcamento_restante(custo + sum(avaliar.custo for avaliar in valores))
        return [avaliar() for avaliar in valores], orcamento

    if not exatas:
        raise ValueError("Informe a solução exata y(t) para obter w₁, w₂ e w₃ a partir dela.")
    exata = exatas[0]
    orcamento = _orcamento_restante(custo + 4 * exata.custo)
    valores = [y for _, y in _amostras_exatas_adams(exata, a, h)]
    if None in valores:
        raise ValueError("A solução exata não pode ser calculada em a + h, a + 2h ou a + 3h.")
    return valores, orcamento


def _funcoes_referencia(entrada, a, condicoes):
    if entrada is None or isinstance(entrada, str) and not entrada.strip():
        return None
    expressoes = [entrada] if isinstance(entrada, str) else entrada
    if not isinstance(expressoes, list) or len(expressoes) != len(condicoes):
        raise ValueError("Informe uma solução exata por equação.")
    funcoes = []
    for i, (texto, alfa) in enumerate(zip(expressoes, condicoes), start=1):
        nome = "y" if len(condicoes) == 1 else f"y{i}"
        if not isinstance(texto, str):
            raise ValueError(f"Informe a solução exata {nome}(t) como expressão em t.")
        try:
            exata = ler_funcao(normalizar(texto), ("t",))
        except ValueError as erro:
            raise ValueError(f"Confira a solução exata {nome}(t). {erro}") from None
        ya = _avaliar_exata(exata, a)
        if ya is None or not math.isclose(ya, alfa, rel_tol=1e-6, abs_tol=1e-9):
            obtido = "não pode ser calculada" if ya is None else f"vale {ya:.10g}"
            raise ValueError(f"A solução exata não confere com a condição inicial. "
                             f"{nome}({a:g}) {obtido}, mas o valor informado é {alfa:g}.")
        funcoes.append(exata)
    return funcoes


def _avaliar_referencia(funcoes, tempos, quantidade, orcamento):
    if quantidade * sum(funcao.custo for funcao in funcoes) > orcamento:
        raise ValueError("A comparação com a solução exata excede o limite de cálculo. "
                         "Reduza a quantidade de passos ou simplifique as expressões.")
    valores = []
    for t in tempos:
        try:
            valores.append([funcao(t) for funcao in funcoes])
        except (ValueError, ArithmeticError, RecursionError):
            raise ValueError(f"Não foi possível calcular a solução exata em t = {t:.10g}. "
                             "Confira a expressão e o intervalo.") from None
    return valores


def _curva_exata(funcoes, a, b, orcamento):
    # A referência usa uma malha própria para mostrar a curva mesmo com poucos passos.
    malha = [a + (b-a) * (i/160) for i in range(160)] + [b]
    valores = _avaliar_referencia(funcoes, malha, len(malha), orcamento)
    return [[t, *componentes] for t, componentes in zip(malha, valores)]


def _expressoes_canonicas(expressoes, variaveis):
    try:
        return [ast.unparse(analisar(texto, variaveis)).replace("**", "^") for texto in expressoes]
    except RecursionError:
        return expressoes


def _expressoes_do_sistema(expressao):
    expressoes = [linha.strip() for linha in expressao.splitlines() if linha.strip()]
    if not 1 <= len(expressoes) <= 20:
        raise ValueError("Informe entre 1 e 20 equações, uma por linha.")
    return expressoes, tuple(f"y{i+1}" for i in range(len(expressoes)))


def notacao_funcao(dados):
    if not isinstance(dados, dict) or not isinstance(dados.get("funcao"), str):
        raise ValueError("Informe a função como texto.")
    chave = dados.get("metodo")
    if chave not in METODOS:
        raise ValueError("Selecione um método válido.")

    try:
        expressao = normalizar(normalizar_formulario(dados)["funcao"])
        if chave == "sistemas":
            expressoes, componentes = _expressoes_do_sistema(expressao)
            variaveis = ("t", *componentes)
            prefixos = [f"{nome}′" for nome in componentes]
        else:
            expressoes = [expressao]
            variaveis = ("x",) if chave in ("bissecao", "newton") else ("t", "y")
            prefixos = [f"f({', '.join(variaveis)})"]
        canonicas = _expressoes_canonicas(expressoes, variaveis)
    except ValueError:
        # O formulário pode pedir a prévia no meio da digitação.
        if dados.get("formato_funcao") == "latex":
            raise
        return {"linhas": []}

    return {"linhas": [f"{prefixo} = {texto}" for prefixo, texto in zip(prefixos, canonicas)]}


def _registrar_quadro(resposta, etapas, expressoes, variaveis):
    if etapas is not None:
        resposta["quadro"] = {
            "expressoes": _expressoes_canonicas(expressoes, variaveis),
            "etapas": etapas,
        }


def calcular(dados):
    return _processar(dados, validar_apenas=False)


def validar_entrada(dados):
    """Valida os dados sem iterar, para permitir contraexemplos em aula."""
    return _processar(dados, validar_apenas=True)


def _processar(dados, *, validar_apenas):
    if not isinstance(dados, dict):
        raise ValueError("Envie os campos do formulário.")
    chave = dados.get("metodo")
    if not isinstance(chave, str) or chave not in METODOS:
        raise ValueError("Selecione um método válido.")
    if dados.get("formato_funcao", "padrao") not in ("padrao", "latex"):
        raise ValueError("Selecione um formato válido para a função.")
    nome, metodo = METODOS[chave]
    dados = normalizar_formulario(dados)
    expressao = normalizar(dados.get("funcao", ""))
    historico, detalhes = [], {}
    etapas = [] if dados.get("quadro") is True else None
    resposta = {"metodo": nome, "detalhes": detalhes, "linhas": historico}

    if chave in ("bissecao", "newton"):
        funcao = ler_funcao(expressao, conferir_sinal=True)
        criterio = dados.get("criterio", "tolerancia")
        if criterio not in ("tolerancia", "iteracoes"):
            raise ValueError("Selecione um critério de parada válido.")
        fixas = criterio == "iteracoes"
        tolerancia = 1e-6 if fixas else valor(dados.get("tolerancia", "10^-6"))
        if tolerancia <= 0:
            raise ValueError("A tolerância deve ser positiva.")
        limite = inteiro(dados.get("iteracoes", "3") if fixas else dados.get("limite", "1000"),
                         "O número de iterações")
        if chave == "bissecao":
            a, b = _ponto(dados.get("a", "")), _ponto(dados.get("b", ""))
            if isinstance(a, Fraction) or isinstance(b, Fraction):
                # Evite misturar float e fração no cálculo dos pontos médios.
                a, b = Fraction(str(a)), Fraction(str(b))
            if a >= b:
                raise ValueError("O início do intervalo deve ser menor que o fim (a < b).")
            if validar_apenas:
                return expressao
            _orcamento_restante((limite + 3) * funcao.custo)
            resultado = metodo(funcao, a, b, tolerancia, limite, historico,
                               iteracoes_fixas=fixas, quadro=etapas)
            resposta["colunas"] = ["i", "a", "b", "pᵢ", "f(pᵢ)", "(b − a)/2"]
            resposta["linhas"] = [[i, float(x), float(y), float(p), fp, float(meia_largura(x, y))]
                                  for i, x, y, p, fp in historico]
            detalhes["intervalo"] = [float(a), float(b)]
            _registrar_quadro(resposta, etapas, [expressao], ("x",))
        else:
            p0 = _ponto(dados.get("p0", ""))
            if validar_apenas:
                return expressao
            derivada, texto = calcular_derivada(expressao)
            _orcamento_restante((2 * limite + 1) * funcao.custo + limite * derivada.custo)
            resultado = metodo(funcao, derivada, p0, tolerancia, limite, historico,
                               iteracoes_fixas=fixas, quadro=etapas)
            _registrar_quadro(resposta, etapas, [expressao, texto], ("x",))
            resposta["colunas"] = ["i", "p anterior", "pᵢ", "f(pᵢ)", "|pᵢ − pᵢ₋₁|"]
            resposta["linhas"] = [[i, float(anterior), p, fp, abs(p-anterior)]
                                  for i, anterior, p, fp in historico]
            detalhes["derivada"] = texto
        residuo = funcao(resultado)
        if isinstance(resultado, Fraction) and not fixas:
            # A resposta JSON precisa respeitar o mesmo limite que o ponto interno.
            publicado = float(resultado)
            perda = max(abs(resultado - Fraction.from_float(publicado)),
                        abs(resultado - Fraction(str(publicado))))
            if chave == "bissecao" and residuo != 0:
                perda += meia_largura(*historico[-1][1:3])
            if perda > Fraction(str(tolerancia)):
                raise ValueError("A tolerância excede a precisão disponível para exibir a raiz.")
        estado = "exata" if residuo == 0 else ("iteracoes" if fixas else "convergiu")
        detalhes.update(criterio=criterio, tolerancia=None if fixas else tolerancia,
                        iteracoes=len(historico), solicitadas=limite, residuo=residuo)
        resposta.update(resultado=[float(resultado)], rotulos=[f"p{len(historico)}" if historico else "Raiz"],
                         estado=estado, expressao=expressao)
        return resposta

    a, b = valor(dados.get("a", "")), valor(dados.get("b", ""))
    n, h = _passos_edo(a, b, valor(dados.get("h", "")))
    if chave == "sistemas":
        expressoes, variaveis = _expressoes_do_sistema(expressao)
    else:
        expressoes, variaveis = [expressao], ("y",)
    m = len(expressoes)
    if n * m > MAX_PASSOS_COMPONENTES:
        limite = f"{MAX_PASSOS_COMPONENTES:,}".replace(",", ".")
        raise ValueError(f"O produto do número de passos pelo número de equações deve ser de até {limite}.")
    funcoes = [ler_funcao(texto, ("t", *variaveis)) for texto in expressoes]
    alfa = [valor(dados.get("alfa", ""))] if m == 1 else lista_valores(dados.get("alfa", ""), m)
    exatas = _funcoes_referencia(dados.get("exata"), a, alfa)
    if chave == "adams":
        if n < 4:
            raise ValueError("Adams-Bashforth precisa de pelo menos quatro passos.")
        inicio = _inicio_adams(dados)
        avaliacoes = n + (3 * AVALIACOES_POR_PASSO["rk4"] if inicio == "rk4" else 0)
        iniciais, orcamento = _preparar_inicio_adams(dados, inicio, a, h, exatas,
                                                      avaliacoes * funcoes[0].custo)
    else:
        orcamento = _orcamento_restante(AVALIACOES_POR_PASSO[chave] * n * sum(f.custo for f in funcoes))

    if validar_apenas:
        if exatas:
            tempos = (a + i*h if i < n else b for i in range(n + 1))
            _avaliar_referencia(exatas, tempos, n + 1, orcamento)
        return expressao

    if chave == "sistemas":
        resultado = metodo(funcoes, a, b, alfa, n, historico, quadro=etapas, passo=h)
        resposta["colunas"] = ["i", "t", *variaveis]
    else:
        if chave == "adams":
            y = metodo(funcoes[0], a, b, alfa[0], n, historico, iniciais, quadro=etapas, passo=h)
            resposta["inicio"] = detalhes["inicio"] = inicio
        else:
            y = metodo(funcoes[0], a, b, alfa[0], n, historico, quadro=etapas, passo=h)
        resultado = [y]
        resposta["colunas"] = ["i", "t", "y ≈ w"]
    _registrar_quadro(resposta, etapas, expressoes, ("t", *variaveis))
    instante = str(b).removesuffix(".0")
    rotulos = [f"{v}({instante})" for v in variaveis]
    detalhes.update(passos=n, h=h, intervalo=[a, b])
    resposta.update(resultado=resultado, rotulos=rotulos, estado="concluido", expressao=expressao)
    if exatas:
        if dados.get("comparar") is True:
            tempos = (linha[1] for linha in historico)
            resposta["valores_exatos"] = _avaliar_referencia(exatas, tempos, len(historico), orcamento)
        else:
            resposta["curva_exata"] = _curva_exata(exatas, a, b, orcamento)
    return resposta
