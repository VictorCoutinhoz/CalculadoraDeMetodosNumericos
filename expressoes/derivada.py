import ast

from .funcoes import LimiteExpressao, analisar, ler_funcao


MAX_CARACTERES_DERIVADA = 2000
ERRO_DERIVADA = "A derivada é complexa demais. Simplifique a função."
REGRAS = {
    "sin": "cos({})",
    "cos": "(-sin({}))",
    "tan": "(1 / cos({})^2)",
    "sqrt": "(1 / (2*sqrt({})))",
    "exp": "exp({})",
    "log": "(1 / ({}))",
    "abs": "(({}) / abs({}))",
}


def _compor(formato, *partes):
    comprimento = len(formato) + sum(map(len, partes)) - 2 * len(partes)
    if comprimento > MAX_CARACTERES_DERIVADA:
        raise LimiteExpressao(ERRO_DERIVADA)
    return formato.format(*partes)


def texto(no):
    if isinstance(no, ast.Constant) and no.value in (0, 1):
        return str(int(no.value))
    formato = "({})" if isinstance(no, (ast.BinOp, ast.UnaryOp)) else "{}"
    return _compor(formato, ast.unparse(no))


def operacao(a, sinal, b):
    # Simplificações básicas para não exibir termos como 0*x e 1*x.
    if sinal in ("+", "-") and b == "0":
        return a
    if sinal == "+" and a == "0":
        return b
    if sinal == "*" and "0" in (a, b):
        return "0"
    if sinal == "*" and a == "1":
        return b
    if sinal in ("*", "/", "^") and b == "1":
        return a
    if sinal == "^" and b == "0":
        return "1"
    return _compor("({} {} {})", a, sinal, b)


def derivar(no):
    # Constante: c' = 0. Variável: x' = 1.
    if isinstance(no, ast.Constant):
        return "0"
    if isinstance(no, ast.Name):
        return "1" if no.id == "x" else "0"
    if isinstance(no, ast.UnaryOp):
        du = derivar(no.operand)
        return operacao("-1", "*", du) if isinstance(no.op, ast.USub) else du

    if isinstance(no, ast.BinOp):
        du, dv = derivar(no.left), derivar(no.right)
        if du == "0" and dv == "0":
            return "0"
        if isinstance(no.op, ast.Add):
            return operacao(du, "+", dv)
        if isinstance(no.op, ast.Sub):
            return operacao(du, "-", dv)
        u, v = texto(no.left), texto(no.right)
        if isinstance(no.op, ast.Mult):
            # (u*v)' = u'*v + u*v'
            return operacao(operacao(du, "*", v), "+", operacao(u, "*", dv))
        if isinstance(no.op, ast.Div):
            # (u/v)' = (u'*v - u*v') / v²
            numerador = operacao(operacao(du, "*", v), "-", operacao(u, "*", dv))
            return operacao(numerador, "/", operacao(v, "^", "2"))
        if dv == "0":
            # (u^c)' = c*u^(c-1)*u'
            expoente = str(no.right.value - 1) if isinstance(no.right, ast.Constant) else operacao(v, "-", "1")
            return operacao(operacao(v, "*", operacao(u, "^", expoente)), "*", du)
        if du == "0":
            # (c^v)' = c^v*ln(c)*v'
            return operacao(operacao(operacao(u, "^", v), "*", _compor("log({})", u)), "*", dv)
        # (u^v)' = u^v * (v'*ln(u) + v*u'/u)
        soma = operacao(operacao(dv, "*", _compor("log({})", u)), "+",
                        operacao(v, "*", operacao(du, "/", u)))
        return operacao(operacao(u, "^", v), "*", soma)

    # Regra da cadeia: (g(u))' = g'(u)*u'.
    du = derivar(no.args[0])
    if du == "0":
        return "0"
    formato = REGRAS[no.func.id]
    u = texto(no.args[0])
    return operacao(_compor(formato, *((u,) * formato.count("{}"))), "*", du)


def calcular_derivada(expressao):
    derivada = derivar(analisar(expressao))
    try:
        funcao = ler_funcao(derivada, conferir_sinal=True)
    except LimiteExpressao as erro:
        raise LimiteExpressao(ERRO_DERIVADA) from erro
    return funcao, derivada.replace("**", "^").replace("sin", "sen")
