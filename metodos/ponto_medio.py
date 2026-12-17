from math import isfinite


def ponto_medio(funcao, a, b, alfa, n, historico=None, *, quadro=None, passo=None):
    # Neste método, uso a inclinação no meio de cada passo para calcular o próximo valor de y.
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
        # Com k1, ando só metade do passo para ter uma ideia de quanto vale y lá no meio.
        # Uso esse valor para calcular a inclinação do meio, que é k2.
        k2 = funcao(t + h/2, w + h*k1/2)
        if not isfinite(k2):
            raise ValueError("A função deve retornar valores finitos.")
        # Agora parto do w inicial e dou o passo inteiro usando k2. O meio passo só serviu para achar k2.
        w = w + h*k2
        t = proximo_t
        if not isfinite(w):
            raise ValueError("Ponto médio produziu uma aproximação não finita.")
        if historico is not None:
            historico.append((i, t, w))
        # quadro guarda as inclinações k1 e k2 de cada passo.
        if quadro is not None:
            quadro.append((k1, k2))

    # Depois dos n passos, w é a aproximação de y no fim do intervalo.
    return w
