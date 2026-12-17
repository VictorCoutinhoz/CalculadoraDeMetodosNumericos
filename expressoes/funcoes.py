import ast
import math
import operator
import re
from decimal import Decimal, DecimalException, Inexact, localcontext


TIPOS = (ast.BinOp, ast.UnaryOp, ast.Call, ast.Name, ast.Constant, ast.Load,
         ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.UAdd, ast.USub)
FUNCOES = {
    "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "sqrt": math.sqrt, "exp": math.exp, "log": math.log, "abs": abs,
}
CONSTANTES = {"pi": math.pi, "e": math.e}
MAX_CARACTERES = 4000
MAX_NOS = 256
MAX_PROFUNDIDADE = 64
MAX_BITS_INTEIRO = 4096
MAX_INTEIRO = (1 << MAX_BITS_INTEIRO) - 1
ERRO_ESTRUTURA = "A expressão é complexa demais. Simplifique a fórmula."
ERRO_INTEIRO = f"Um resultado inteiro excede o limite de {MAX_BITS_INTEIRO} bits."


class LimiteExpressao(ValueError):
    pass


def _limitar_inteiro(valor):
    if type(valor) is int and valor.bit_length() > MAX_BITS_INTEIRO:
        raise LimiteExpressao(ERRO_INTEIRO)
    return valor


def _multiplicar(esquerda, direita):
    if (type(esquerda) is int and type(direita) is int and esquerda and direita
            and esquerda.bit_length() + direita.bit_length() > MAX_BITS_INTEIRO
            and abs(esquerda) > MAX_INTEIRO // abs(direita)):
        raise LimiteExpressao(ERRO_INTEIRO)
    return esquerda * direita


def _potencia(base, expoente):
    if type(base) is not int or type(expoente) is not int or expoente < 0:
        return math.pow(base, expoente)
    if -1 <= base <= 1:
        if base == -1:
            return -1 if expoente % 2 else 1
        return base if expoente else 1
    if expoente >= MAX_BITS_INTEIRO:
        raise LimiteExpressao(ERRO_INTEIRO)
    if base.bit_length() * expoente <= MAX_BITS_INTEIRO:
        return base ** expoente

    # Perto do limite, verifica cada produto para aceitar potências que ainda cabem.
    resultado = 1
    while expoente:
        if expoente % 2:
            resultado = _multiplicar(resultado, base)
        expoente //= 2
        if expoente:
            base = _multiplicar(base, base)
    return resultado


OPERACOES = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: _multiplicar,
             ast.Div: operator.truediv, ast.Pow: _potencia}


def analisar(expressao, variaveis=("x",)):
    # Aceita as abreviações usadas nas questões: sen3x, cos2t e 2x.
    nomes = "|".join(variaveis)
    expressao = expressao.strip()
    if len(expressao) > MAX_CARACTERES:
        raise LimiteExpressao(f"Informe uma expressão com até {MAX_CARACTERES} caracteres.")
    expressao = expressao.replace("^", "**")
    expressao = re.sub(r"\bsen\b", "sin", expressao)
    expressao = re.sub(r"\bln\b", "log", expressao)
    if variaveis:
        expressao = re.sub(
            r"\b(sen|sin|cos|tan)\s*(\d+(?:\.\d+)?)\s*\*?\s*(" + nomes + r")\b",
            r"\1(\2*\3)", expressao,
        )
        expressao = re.sub(r"\bsen(?=\()", "sin", expressao)
        expressao = re.sub(r"(\d)\s*(" + nomes + r")\b", r"\1*\2", expressao)
        expressao = re.sub(r"\b(sin|cos|tan)\s*(" + nomes + r")\b", r"\1(\2)", expressao)
    try:
        raiz = ast.parse(expressao, mode="eval").body
    except SyntaxError as erro:
        raise ValueError("Função inválida. Exemplo: x^3 + 4*x^2 - 10.") from erro
    except RecursionError as erro:
        raise LimiteExpressao(ERRO_ESTRUTURA) from erro

    # Valida a estrutura antes de percorrê-la recursivamente para avaliar ou exibir.
    pendentes = [(raiz, 1, None)]
    quantidade = 0
    nomes_validos = {*variaveis, *CONSTANTES, *FUNCOES}
    while pendentes:
        no, profundidade, pai = pendentes.pop()
        quantidade += 1
        if quantidade > MAX_NOS or profundidade > MAX_PROFUNDIDADE:
            raise LimiteExpressao(ERRO_ESTRUTURA)
        if type(no) not in TIPOS:
            raise ValueError("Use apenas operações matemáticas.")
        if isinstance(no, ast.Constant):
            if type(no.value) is int:
                _limitar_inteiro(no.value)
            elif type(no.value) is not float or not math.isfinite(no.value):
                raise ValueError("Use apenas números finitos.")
        if isinstance(no, ast.Name):
            if no.id not in nomes_validos:
                raise ValueError(f"Nome não permitido: {no.id}.")
            if no.id in FUNCOES and not (isinstance(pai, ast.Call) and pai.func is no):
                raise ValueError(f"Informe um argumento para {no.id}.")
        if isinstance(no, ast.Call):
            if (not isinstance(no.func, ast.Name) or no.func.id not in FUNCOES
                    or len(no.args) != 1 or no.keywords):
                raise ValueError("Use funções matemáticas com um argumento.")
        pendentes.extend((filho, profundidade + 1, no) for filho in ast.iter_child_nodes(no))
    return raiz


def _compilar(no, indices):
    if isinstance(no, ast.Constant):
        return lambda valores: no.value
    if isinstance(no, ast.Name):
        if no.id in indices:
            indice = indices[no.id]
            return lambda valores: valores[indice]
        return lambda valores: CONSTANTES[no.id]
    if isinstance(no, ast.UnaryOp):
        avaliar = _compilar(no.operand, indices)
        operacao = operator.neg if isinstance(no.op, ast.USub) else operator.pos
        return lambda valores: operacao(avaliar(valores))
    if isinstance(no, ast.Call):
        avaliar = _compilar(no.args[0], indices)
        funcao = FUNCOES[no.func.id]
        return lambda valores: funcao(avaliar(valores))

    esquerda = _compilar(no.left, indices)
    direita = _compilar(no.right, indices)
    operacao = OPERACOES[type(no.op)]
    return lambda valores: _limitar_inteiro(operacao(esquerda(valores), direita(valores)))


def _polinomio_decimal(no, x):
    """Avalia a árvore já validada, sem arredondar os termos antes da subtração."""
    if isinstance(no, ast.Name):
        return x
    if isinstance(no, ast.Constant):
        return Decimal(str(no.value))
    if isinstance(no, ast.UnaryOp):
        valor = _polinomio_decimal(no.operand, x)
        return -valor if isinstance(no.op, ast.USub) else valor
    a = _polinomio_decimal(no.left, x)
    b = _polinomio_decimal(no.right, x)
    return a ** b if isinstance(no.op, ast.Pow) else OPERACOES[type(no.op)](a, b)


def _permite_conferencia(raiz):
    # A conferência só admite polinômios em x com potências inteiras pequenas.
    for no in ast.walk(raiz):
        if isinstance(no, (ast.Call, ast.Div)) or (isinstance(no, ast.Name) and no.id != "x"):
            return False
        if isinstance(no, ast.BinOp) and isinstance(no.op, ast.Pow):
            if not (isinstance(no.right, ast.Constant) and type(no.right.value) is int
                    and 0 <= no.right.value <= 32):
                return False
    return True


def _conferir_polinomio(raiz, x, resultado):
    # Na bisseção um sinal incorreto descarta a metade que contém a raiz.
    # Só substitua a avaliação usual se a conferência não arredondou.
    with localcontext() as contexto:
        contexto.prec = 80
        contexto.traps[Inexact] = True
        try:
            exato = _polinomio_decimal(raiz, Decimal(str(x)))
        except DecimalException:
            return resultado
    revisado = float(exato)
    if not math.isfinite(revisado) or (exato and revisado == 0):
        raise LimiteExpressao("O valor do polinômio excede a precisão disponível.")
    # Preserve os resultados anteriores quando coincidem na precisão exibida.
    return resultado if math.isclose(resultado, revisado, rel_tol=1e-11) else revisado


def ler_funcao(expressao, variaveis=("x",), *, conferir_sinal=False):
    raiz = analisar(expressao, variaveis)
    avaliar = _compilar(raiz, {nome: indice for indice, nome in enumerate(variaveis)})
    conferir = conferir_sinal and variaveis == ("x",) and _permite_conferencia(raiz)

    def funcao(*valores):
        if len(valores) != len(variaveis):
            raise ValueError(f"Informe valores para {', '.join(variaveis)}.")
        try:
            for valor in valores:
                if type(valor) not in (int, float):
                    raise TypeError("Use argumentos numéricos.")
                _limitar_inteiro(valor)
            resultado = avaliar(valores)
            if not isinstance(resultado, (int, float)) or not math.isfinite(resultado):
                raise ValueError("A função deve produzir um número real finito.")
            return _conferir_polinomio(raiz, valores[0], resultado) if conferir else resultado
        except LimiteExpressao:
            raise
        except (ArithmeticError, TypeError, ValueError) as erro:
            raise ValueError("Não foi possível calcular a função nesse ponto. Confira o domínio.") from erro

    # Cada chamada percorre a árvore e confere seus argumentos. Funções e potências custam mais.
    funcao.custo = len(variaveis) + sum(8 if isinstance(no, (ast.Call, ast.Pow)) else 1
                                        for no in ast.walk(raiz))
    if conferir:
        funcao.custo *= 2  # Duas avaliações da árvore por ponto.
    return funcao


def ler_valor(expressao):
    # Sem variáveis: aceita números e expressões como pi/2 e 10^-4.
    return ler_funcao(expressao, variaveis=())()
