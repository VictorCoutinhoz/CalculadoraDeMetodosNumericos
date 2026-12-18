from math import isfinite


def runge_kutta_4ordem(funcao, a, b, alfa, n, historico=None, *, quadro=None, passo=None):
    # A inclinação pode mudar durante o passo. Por isso faço quatro contas antes de atualizar y.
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

    def avaliar(t, w):
        # Uso a mesma conferência nas quatro contas. funcao é a fórmula de y' do exercício.
        if not all(isfinite(valor) for valor in (t, w)):
            raise ValueError("Runge-Kutta produziu um estágio não finito.")
        # Aqui valor guarda a inclinação calculada para esse t e esse w.
        valor = funcao(t, w)
        if not isfinite(valor):
            raise ValueError("A função deve retornar valores finitos.")
        return valor

    # t é o ponto onde estou e w é o valor que tenho para y nesse ponto.
    t, w = a, alfa
    # historico guarda o ponto inicial e o resultado de cada passo para a tabela.
    if historico is not None:
        historico.append((0, t, w))

    # i conta os passos a partir de 1. proximo_t é o ponto onde termina o passo i. (Passo 2)
    # No último passo uso b direto, para o arredondamento não deixar t um pouco antes ou depois do fim.
    for i in range(1, n + 1):
        proximo_t = b if i == n else a + i * h
        if proximo_t <= t:
            raise ValueError("O passo é pequeno demais para a precisão disponível.")
        # Começo em t. Multiplico a inclinação por h, então k1 já representa uma mudança em y. (Passo 3)
        k1 = h * avaliar(t, w)
        # Vou até o meio usando k1 e calculo k2. Depois refaço a conta nesse mesmo tempo,
        # agora usando k2, e calculo k3.
        k2 = h * avaliar(t + h/2, w + k1/2)
        k3 = h * avaliar(t + h/2, w + k2/2)
        # Uso k3 para chegar ao fim do passo e fazer a quarta conta.
        k4 = h * avaliar(proximo_t, w + k3)
        # Na fórmula do RK4, as duas contas do meio entram duas vezes cada. (Passo 4)
        # Divido a soma por seis e acrescento essa mudança ao w do começo do passo.
        w = w + (k1 + 2*k2 + 2*k3 + k4)/6
        t = proximo_t
        if not isfinite(w):
            raise ValueError("Runge-Kutta produziu uma aproximação não finita.")
        # Guardo t e w deste passo para a tabela. (Passo 5)
        if historico is not None:
            historico.append((i, t, w))
        # quadro guarda os quatro valores usados na conta de cada passo.
        if quadro is not None:
            quadro.append((k1, k2, k3, k4))

    # Depois dos n passos, w é a aproximação de y no fim do intervalo. (Passo 6)
    return w
