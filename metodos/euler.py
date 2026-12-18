from math import isfinite


def euler(funcao, a, b, alfa, n, historico=None, *, quadro=None, passo=None):
    # a e b são o início e o fim do intervalo. alfa é o valor de y que o exercício dá em a.
    # Na conferência abaixo, valor passa por cada um desses três números.
    if not all(isfinite(valor) for valor in (a, b, alfa)) or a >= b:
        raise ValueError("Use valores finitos e um intervalo com a < b.")
    if type(n) is not int or n <= 0:
        raise ValueError("N deve ser um inteiro positivo.")

    # n diz quantos passos vou dar. h é quanto avanço no intervalo a cada passo. (Passo 1)
    h = (b - a) / n if passo is None else passo
    if not isfinite(h) or h <= 0:
        raise ValueError("Não foi possível calcular um passo finito e positivo.")

    # t é o ponto onde estou e w é o valor que tenho para y nesse ponto.
    # Se o exercício dá y(2) = 5, por exemplo, começo com t = 2 e w = 5.
    t, w = a, alfa
    # historico guarda o ponto inicial e o resultado de cada passo para a tabela.
    if historico is not None:
        historico.append((0, t, w))

    # i conta os passos a partir de 1. proximo_t é o ponto onde termina o passo i. (Passo 2)
    # No último passo uso b direto, para o arredondamento não deixar t um pouco antes ou depois do fim.
    for i in range(1, n + 1):
        # funcao é a fórmula de y' do exercício. Ela dá a inclinação no ponto atual. (Passo 3)
        inclinacao = funcao(t, w)
        if not isfinite(inclinacao):
            raise ValueError("A função deve retornar valores finitos.")
        proximo_t = b if i == n else a + i * h
        if proximo_t <= t:
            raise ValueError("O passo é pequeno demais para a precisão disponível.")
        # A inclinação diz quanto y muda por unidade de tempo. Multiplico por h
        # para saber quanto acrescentar a w durante este passo.
        w = w + h * inclinacao
        t = proximo_t
        if not isfinite(w):
            raise ValueError("Euler produziu uma aproximação não finita.")
        # Guardo t e w deste passo para a tabela. (Passo 4)
        if historico is not None:
            historico.append((i, t, w))
        # quadro guarda a inclinação usada de cada passo.
        if quadro is not None:
            quadro.append((inclinacao,))

    # Depois dos n passos, w é a aproximação de y no fim do intervalo. (Passo 5)
    return w
