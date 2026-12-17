from math import isfinite

from .runge_kutta_4ordem import runge_kutta_4ordem


def adams_bashforth_4ordem(funcao, a, b, alfa, n, historico=None, iniciais=None, *, quadro=None, passo=None):
    # Uso as quatro últimas inclinações para calcular o próximo valor de y.
    # alfa é o valor de y no começo do intervalo, o w0. Em iniciais posso receber w1, w2 e w3.
    # Nas conferências abaixo, valor passa por cada número que recebi.
    if not all(isfinite(valor) for valor in (a, b, alfa)) or a >= b:
        raise ValueError("Use valores finitos e um intervalo com a < b.")
    # A primeira conta de Adams dá w4. Por isso preciso de pelo menos quatro passos.
    if type(n) is not int or n < 4:
        raise ValueError("Adams-Bashforth precisa de pelo menos quatro passos.")
    if iniciais is not None:
        if len(iniciais) != 3 or not all(isfinite(valor) for valor in iniciais):
            raise ValueError("Informe três valores finitos para w1, w2 e w3.")

    # a é o início do intervalo e b é o fim. Divido essa distância por n, o número de passos,
    # para encontrar h, a distância entre um ponto e o seguinte.
    h = (b - a) / n if passo is None else passo
    if not isfinite(h) or h <= 0:
        raise ValueError("Não foi possível calcular um passo finito e positivo.")

    def avaliar(t, w):
        # t é o ponto onde estou e w é o valor que tenho para y nesse ponto.
        # funcao é a conta de y' dada no exercício. Guardo a inclinação que ela devolve em valor.
        valor = funcao(t, w)
        if not isfinite(valor):
            raise ValueError("A função deve retornar valores finitos.")
        return valor

    # Em inicio guardo os quatro primeiros pontos com o número do passo (i), o ponto (t) e o valor de y (w).
    inicio = []
    try:
        # Se o exercício não deu w1, w2 e w3, uso três passos de RK4 para encontrá-los.
        # O RK4 coloca os pontos em inicio e as contas k1 a k4 de cada passo em quadro.
        if iniciais is None:
            runge_kutta_4ordem(funcao, a, a + 3*h, alfa, 3, inicio, quadro=quadro, passo=passo)
        else:
            # Se já tenho os valores, só junto cada um ao tempo a que ele pertence.
            # enumerate numera a lista: w0 fica com i = 0, w1 com i = 1, e assim por diante.
            for i, w in enumerate([alfa, *iniciais]):
                t = a + i*h
                # inicio[-1][1] é o t do ponto anterior. O novo t precisa ficar depois dele.
                if i > 0 and t <= inicio[-1][1]:
                    raise ValueError("O passo é pequeno demais para a precisão disponível.")
                inicio.append((i, t, w))
            # Não fiz contas para w1, w2 e w3. Coloco três None em quadro para que
            # cada linha continue no passo certo. A tela mostra "valor inicial informado".
            if quadro is not None:
                quadro.extend([None] * 3)
    finally:
        # historico guarda o número do passo, t e w de cada ponto para a tabela.
        # finally roda mesmo se der erro, então historico recebe os pontos que já calculei.
        if historico is not None:
            historico.extend(inicio)

    # f0, f1, f2 e f3 guardam as quatro inclinações, da mais antiga até a mais recente.
    # Uso _ para pular o número do passo, pois aqui só preciso de t e w.
    f0, f1, f2, f3 = [avaliar(t, w) for _, t, w in inicio]
    # Parto do último ponto de inicio, que tem t3 e w3.
    _, t, w = inicio[-1]
    # Começo em i = 3 porque w3 já é conhecido. proximo_t é o ponto onde quero achar w4 na primeira volta.
    # No último passo uso b direto, para o arredondamento não deixar t um pouco antes ou depois do fim.
    for i in range(3, n):
        proximo_t = b if i == n - 1 else a + (i + 1)*h
        if proximo_t <= t:
            raise ValueError("O passo é pequeno demais para a precisão disponível.")
        # Na fórmula, 55 multiplica a inclinação mais recente, -59 a anterior, e assim por diante.
        # Por isso importa a ordem em que guardei as quatro.
        w = w + h*(55*f3 - 59*f2 + 37*f1 - 9*f0)/24
        t = proximo_t
        if not isfinite(w):
            raise ValueError("Adams-Bashforth produziu uma aproximação não finita.")
        # historico guarda o y de cada ponto. quadro guarda as inclinações que usei na conta.
        if historico is not None:
            historico.append((i + 1, t, w))
        if quadro is not None:
            quadro.append((f3, f2, f1, f0))
        if i < n - 1:
            # Para a próxima volta, deixo de lado a inclinação mais antiga. Reaproveito três
            # e só preciso calcular a inclinação no ponto a que acabei de chegar.
            f0, f1, f2, f3 = f1, f2, f3, avaliar(t, w)

    # Depois do último passo, w é a aproximação de y em b.
    return w
