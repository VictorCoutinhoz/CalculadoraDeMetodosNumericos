from math import isfinite


def euler_modificado(funcao, a, b, alfa, n, historico=None, *, quadro=None, passo=None):
    # Neste método uso a inclinação no começo do passo e calculo outra no fim.
    # Com as duas, posso corrigir a primeira conta de Euler.
    # a e b são o início e o fim do intervalo. alfa é o valor de y que o exercício dá em a.
    # Na conferência abaixo, valor passa por cada um desses três números.
    if not all(isfinite(valor) for valor in (a, b, alfa)) or a >= b:
        raise ValueError("Use valores finitos e um intervalo com a < b.")
    if type(n) is not int or n <= 0:
        raise ValueError("N deve ser um inteiro positivo.")

    # n diz quantos passos vou dar. h é quanto avanço no intervalo a cada passo.
    h = (b - a) / n if passo is None else passo
    if not isfinite(h) or h <= 0:
        raise ValueError("Não foi possível calcular um passo finito e positivo.")
    # t é o ponto onde estou e w é o valor que tenho para y nesse ponto.
    t, w = a, alfa
    # historico guarda o ponto inicial e o resultado de cada passo para a tabela.
    if historico is not None:
        historico.append((0, t, w))

    # i conta os passos a partir de 1. proximo_t é o ponto onde termina o passo i.
    # No último passo uso b direto, para o arredondamento não deixar t um pouco antes ou depois do fim.
    for i in range(1, n + 1):
        proximo_t = b if i == n else a + i * h
        if proximo_t <= t:
            raise ValueError("O passo é pequeno demais para a precisão disponível.")
        # funcao é a fórmula de y' do exercício. k1 guarda a inclinação no começo do passo.
        k1 = funcao(t, w)
        if not isfinite(k1):
            raise ValueError("A função deve retornar valores finitos.")
        # Faço primeiro a conta de Euler, w + h*k1. Com ela, consigo calcular
        # uma segunda inclinação, k2, no fim do passo.
        k2 = funcao(proximo_t, w + h*k1)
        if not isfinite(k2):
            raise ValueError("A função deve retornar valores finitos.")
        # Tiro a média de k1 e k2 para levar em conta o começo e o fim.
        # Multiplico essa média por h e somo ao w com que comecei a volta.
        w = w + h*(k1 + k2)/2
        t = proximo_t
        if not isfinite(w):
            raise ValueError("Euler modificado produziu uma aproximação não finita.")
        if historico is not None:
            historico.append((i, t, w))
        # quadro guarda as inclinações k1 e k2 de cada passo.
        if quadro is not None:
            quadro.append((k1, k2))

    # Depois dos n passos, w é a aproximação de y no fim do intervalo.
    return w
