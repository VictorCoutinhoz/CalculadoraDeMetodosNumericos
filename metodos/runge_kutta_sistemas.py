from math import isfinite


def runge_kutta_sistemas(funcoes, a, b, alfa, n, historico=None, *, quadro=None, passo=None):
    # Em funcoes recebo uma função para cada equação. m é a quantidade de equações.
    m = len(funcoes)
    # alfa traz os valores de partida na mesma ordem das equações: primeiro y1, depois y2, e assim por diante.
    if m == 0 or len(alfa) != m:
        raise ValueError("Informe uma função e um valor inicial para cada equação.")
    # v representa cada número que estou conferindo.
    if not all(isfinite(v) for v in (a, b, *alfa)) or a >= b:
        raise ValueError("Use valores finitos e um intervalo com a < b.")
    if type(n) is not int or n <= 0:
        raise ValueError("N deve ser um inteiro positivo.")

    # Vou de a até b em n passos. h diz quanto avanço em cada passo.
    h = (b - a) / n if passo is None else passo
    if not isfinite(h) or h <= 0:
        raise ValueError("Não foi possível calcular um passo finito e positivo.")
    # t é o ponto onde estou. Em w guardo os valores de y nesse ponto, um por equação.
    t, w = a, list(alfa)
    # historico guarda uma linha por passo para a tabela: o número do passo, t e os valores de y.
    if historico is not None:
        historico.append((0, t, *w))

    def incrementos(tempo, valores):
        # incrementos calcula quanto cada y muda em um passo h e devolve essas mudanças em uma lista.
        # tempo é o ponto que estou usando nesta conta. valores traz os valores de y
        # que vou usar juntos, porque uma equação pode depender da outra.
        if not all(isfinite(v) for v in (tempo, *valores)):
            raise ValueError("Runge-Kutta produziu um estágio não finito.")
        k = []
        # j escolhe a equação, começando em 0 para y1. Guardo a mudança dessa equação
        # em valor e junto em k as mudanças de todas elas, na mesma ordem.
        # O * entrega os valores separados para a função, como em f(t, y1, y2).
        for j in range(m):
            valor = h * funcoes[j](tempo, *valores)
            if not isfinite(valor):
                raise ValueError("As funções devem produzir incrementos finitos.")
            k.append(valor)
        return k

    # i conta os passos. proximo_t é o ponto a que todas as equações vão chegar nesta volta.
    # No último passo uso b direto, para o arredondamento não deixar t um pouco antes ou depois do fim.
    for i in range(1, n + 1):
        proximo_t = b if i == n else a + i*h
        if proximo_t <= t:
            raise ValueError("O passo é pequeno demais para a precisão disponível.")

        # k1 usa o início do passo. k2 e k3 usam o meio, e k4 usa o fim.
        # Calculo o meio duas vezes porque k3 já aproveita o que encontrei em k2.
        # Aqui cada k é uma lista com uma mudança por equação. k1[j] é a mudança da equação j.
        # A lista entre colchetes leva todas as equações ao mesmo ponto antes da próxima conta.
        k1 = incrementos(t, w)
        k2 = incrementos(t + h/2, [w[j] + k1[j]/2 for j in range(m)])
        k3 = incrementos(t + h/2, [w[j] + k2[j]/2 for j in range(m)])
        k4 = incrementos(proximo_t, [w[j] + k3[j] for j in range(m)])

        # Só agora atualizo cada y. Se eu mudasse y1 antes de terminar as quatro contas,
        # a equação de y2 poderia usar o y1 do passo seguinte antes da hora.
        for j in range(m):
            w[j] = w[j] + (k1[j] + 2*k2[j] + 2*k3[j] + k4[j])/6
        t = proximo_t
        if not all(isfinite(v) for v in w):
            raise ValueError("Runge-Kutta produziu uma aproximação não finita.")
        # historico guarda os valores de cada y por passo. quadro guarda as quatro contas desse passo.
        if historico is not None:
            historico.append((i, t, *w))
        if quadro is not None:
            quadro.append((k1, k2, k3, k4))

    # Depois dos n passos, w traz a aproximação de cada y em b, na ordem das equações.
    return w
