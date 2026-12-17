from math import isfinite


def meia_largura(a, b):
    largura = b - a
    # Quando as pontas são muito distantes, sua diferença pode exceder o limite
    # do computador. Dividir cada ponta por dois antes dá a mesma meia largura.
    return largura / 2 if isfinite(largura) else b / 2 - a / 2


def bissecao(funcao, a, b, tolerancia=1e-6, max_iteracoes=1000, historico=None,
             iteracoes_fixas=False, *, quadro=None):
    # funcao é a fórmula do exercício. Procuro onde ela vale zero entre a (esquerda) e b (direita).
    # Aqui, valor é cada número que confiro antes de começar a conta.
    if not all(isfinite(valor) for valor in (a, b, tolerancia)):
        raise ValueError("Os limites e a tolerância devem ser finitos.")
    if a >= b or tolerancia <= 0:
        raise ValueError("Use a < b e tolerância positiva.")
    if not isinstance(max_iteracoes, int) or max_iteracoes <= 0:
        raise ValueError("O número máximo de iterações deve ser inteiro positivo.")

    def avaliar(x):
        # x é o ponto que quero testar. Guardo f(x) em valor para conferir e devolver o resultado.
        valor = funcao(x)
        if not isfinite(valor):
            raise ValueError("A função deve retornar valores finitos no intervalo.")
        return valor

    # fa é f(a) e fb é f(b). Se um deles der zero, a ponta correspondente já é a raiz. (Passo 1)
    fa, fb = avaliar(a), avaliar(b)
    if fa == 0:
        return a
    if fb == 0:
        return b
    # Usei este if para conferir os sinais de f(a) e f(b). Se forem iguais, paro.
    # Se um for positivo e o outro negativo, a função contínua passa por zero entre a e b.
    if (fa > 0) == (fb > 0):
        # Mostro as contas de f(a) e f(b) para ficar claro por que esse intervalo não serve.
        raise ValueError(
            f"f({float(a):g}) = {fa:g} e f({float(b):g}) = {fb:g} têm o mesmo sinal. "
            "Na bisseção, f(a) e f(b) precisam ter sinais distintos, um positivo e outro negativo, "
            "para garantir que a função passe por zero entre a e b."
        )

    # iteracao conta as voltas a partir de 1. (Passos 1, 2 e 5)
    # max_iteracoes é o limite de voltas, o N0 do material.
    for iteracao in range(1, max_iteracoes + 1):
        # meio é o ponto entre a e b, e fm é f(meio). Na terceira volta, meio é o p₃. (Passo 3)
        meio = a / 2 + b / 2
        fm = avaliar(meio)
        # historico guarda uma linha por volta com o número da volta, as pontas, o meio e f(meio).
        if historico is not None:
            historico.append((iteracao, a, b, meio, fm))
        if quadro is not None:
            # A demonstração usa o f(a) desta volta para explicar por que escolhi uma metade.
            quadro.append((fa,))
        # Do meio até a raiz, a distância é no máximo (b - a) / 2. (Passo 4)
        # tolerancia é o limite pedido para essa distância. Se fm der zero, achei a raiz.
        # Com iteracoes_fixas ligado, não paro pela tolerância, porque quero chegar à volta pedida.
        if fm == 0 or (not iteracoes_fixas and meia_largura(a, b) < tolerancia):
            return meio
        # Se o meio ficou igual a uma das pontas, o computador não consegue mais dividir o intervalo.
        if meio == a or meio == b:
            raise ValueError("A tolerância excede a precisão disponível.")
        # Se o sinal mudou de a até o meio, continuo procurando nessa metade. (Passo 6)
        # Se não mudou, continuo do meio até b.
        if (fa > 0) != (fm > 0):
            b = meio
        else:
            # Ao trocar a pelo meio, troco fa por fm. fb não precisa mudar, pois só comparo o sinal com fa.
            a, fa = meio, fm
    # Uso iteracoes_fixas quando a questão pede uma volta específica, como a terceira para p₃.
    # Nesse caso, max_iteracoes é a volta pedida, e devolvo o meio calculado nela.
    if iteracoes_fixas:
        return meio
    # Se as voltas acabaram antes de atingir a tolerância, aviso que o método falhou. (Passo 7)
    raise ValueError(f"O método falhou após {max_iteracoes} iterações. N0 = {max_iteracoes}.")
