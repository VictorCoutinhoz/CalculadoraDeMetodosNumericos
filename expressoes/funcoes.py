import ast
import math
import operator
import re
from decimal import Decimal, InvalidOperation
from fractions import Fraction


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
            else:
                # O AST já converteu o literal em float. Confira o texto original
                # antes que a forma canônica apague um algarismo significativo.
                try:
                    original = Decimal(ast.get_source_segment(expressao, no))
                except InvalidOperation:
                    raise LimiteExpressao("O número excede a precisão disponível.") from None
                if original != Decimal(str(no.value)):
                    raise LimiteExpressao("Um decimal perde precisão ao ser lido. "
                                          "Use menos algarismos ou escreva uma fração.")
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


def _expoente_inteiro(no):
    sinal = 1
    if isinstance(no, ast.UnaryOp):
        sinal = -1 if isinstance(no.op, ast.USub) else 1
        no = no.operand
    if isinstance(no, ast.Constant) and abs(no.value) <= 32 and int(no.value) == no.value:
        return sinal * int(no.value)
    return None


# Apenas identidades conhecidas, sem converter uma aproximação de seno em fração.
_IDENTIDADES = {("sin", 0): 0, ("tan", 0): 0, ("cos", 0): 1, ("exp", 0): 1,
                ("sqrt", 0): 0, ("sqrt", 1): 1, ("log", 1): 0}


def _racional(no, x):
    """Avalia a árvore validada sem arredondar produtos, divisões ou diferenças."""
    if isinstance(no, ast.Name):
        return x
    if isinstance(no, ast.Constant):
        return Fraction(str(no.value))
    if isinstance(no, ast.Call):
        return Fraction(_IDENTIDADES[no.func.id, no.args[0].value])
    if isinstance(no, ast.UnaryOp):
        valor = _racional(no.operand, x)
        return -valor if isinstance(no.op, ast.USub) else valor
    a = _racional(no.left, x)
    if isinstance(no.op, ast.Pow):
        n = _expoente_inteiro(no.right)
        if n < 0:
            a, n = 1 / a, -n
        return Fraction(_potencia(a.numerator, n), _potencia(a.denominator, n))
    b = _racional(no.right, x)
    valor = OPERACOES[type(no.op)](a, b)
    _limitar_inteiro(valor.numerator)
    _limitar_inteiro(valor.denominator)
    return valor


def _permite_conferencia(raiz):
    # A conferência aceita operações racionais em x e potências inteiras pequenas.
    for no in ast.walk(raiz):
        if isinstance(no, ast.Call):
            arg = no.args[0]
            if not isinstance(arg, ast.Constant) or (no.func.id, arg.value) not in _IDENTIDADES:
                return False
        if isinstance(no, ast.Name) and no.id in CONSTANTES:
            return False
        if isinstance(no, ast.BinOp) and isinstance(no.op, ast.Pow):
            if _expoente_inteiro(no.right) is None:
                return False
    return True


def _converter_racional(exato):
    try:
        revisado = float(exato)
    except OverflowError:
        raise LimiteExpressao("O valor excede a precisão disponível.") from None
    if not math.isfinite(revisado) or (exato and revisado == 0):
        raise LimiteExpressao("O valor excede a precisão disponível.")
    return revisado


def ler_ponto(expressao):
    """Usa a mesma aritmética da função nos extremos e no chute inicial."""
    raiz = analisar(expressao, ())
    if not _permite_conferencia(raiz):
        return ler_valor(expressao)
    try:
        exato = _racional(raiz, None)
    except ZeroDivisionError:
        raise ValueError("Não é possível dividir por zero.") from None
    decimal = _converter_racional(exato)
    # Conserve frações como 1/3 até testar a raiz. Decimais como 0,3 já
    # podem seguir pelo caminho usual sem perder informação na reconversão.
    return decimal if Fraction(str(decimal)) == exato else exato


def ler_funcao(expressao, variaveis=("x",), *, conferir_sinal=False):
    raiz = analisar(expressao, variaveis)
    avaliar = _compilar(raiz, {nome: indice for indice, nome in enumerate(variaveis)})
    conferir = conferir_sinal and variaveis == ("x",) and _permite_conferencia(raiz)

    def funcao(*valores):
        if len(valores) != len(variaveis):
            raise ValueError(f"Informe valores para {', '.join(variaveis)}.")
        try:
            ponto = valores[0] if conferir else None
            if len(valores) == 1 and isinstance(valores[0], Fraction):
                valores = (_converter_racional(valores[0]),)
            for valor in valores:
                if type(valor) not in (int, float):
                    raise TypeError("Use argumentos numéricos.")
                _limitar_inteiro(valor)
            resultado = avaliar(valores)
            if not isinstance(resultado, (int, float)) or not math.isfinite(resultado):
                raise ValueError("A função deve produzir um número real finito.")
            if conferir:
                x = ponto if isinstance(ponto, Fraction) else Fraction(str(ponto))
                revisado = _converter_racional(_racional(raiz, x))
                # Não troque os últimos dígitos se as duas avaliações concordam.
                if not math.isclose(resultado, revisado, rel_tol=1e-11):
                    return revisado
            return resultado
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
