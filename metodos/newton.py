from math import isfinite


def newton(funcao, derivada, p0, tolerancia=1e-6, max_iteracoes=1000, historico=None,
           iteracoes_fixas=False, *, quadro=None):
    # funcao é a fórmula que quero igualar a zero. p0 começa com o chute inicial para a raiz.
    # Aqui, valor é cada número que confiro antes de começar a conta.
    if not all(isfinite(valor) for valor in (p0, tolerancia)) or tolerancia <= 0:
        raise ValueError("Use uma aproximação finita e tolerância positiva e finita.")
    if not isinstance(max_iteracoes, int) or max_iteracoes <= 0:
        raise ValueError("O número máximo de iterações deve ser inteiro positivo.")

    # iteracao conta as voltas a partir de 1. (Passos 1, 2 e 5)
    # max_iteracoes, o N0 do material, limita as tentativas porque os chutes podem se afastar da raiz.
    for iteracao in range(1, max_iteracoes + 1):
        # fp0 é o valor da função no chute atual, f(p0).
        fp0 = funcao(p0)
        if not isfinite(fp0):
            raise ValueError("A função deve retornar valores finitos.")
        # Se a função já vale zero aqui, posso devolver o chute antes de calcular a derivada.
        if fp0 == 0:
            return p0
        # derivada dá a inclinação da curva em cada ponto. dp0 guarda essa inclinação em p0.
        dp0 = derivada(p0)
        if not isfinite(dp0):
            raise ValueError("A derivada deve retornar valores finitos.")
        # Confiro a derivada antes da divisão. Se ela valer zero, a conta de Newton não pode continuar.
        if dp0 == 0:
            raise ValueError(f"Derivada nula na iteração {iteracao}. Escolha outra aproximação inicial.")
        # p é o próximo chute. (Passo 3)
        # Ele fica onde a reta que toca a curva em p0, com inclinação dp0, corta o eixo x.
        correcao = fp0 / dp0
        p = p0 - correcao
        if not isfinite(p):
            raise ValueError("Newton produziu uma aproximação não finita.")
        # fp é f(p). Uso esse valor para ver se o novo chute já é uma raiz.
        fp = funcao(p)
        if not isfinite(fp):
            raise ValueError("A função deve retornar valores finitos.")
        # historico guarda o número da volta, os dois chutes e f(p). quadro guarda f(p0) e a derivada em p0.
        if historico is not None:
            historico.append((iteracao, p0, p, fp))
        if quadro is not None:
            quadro.append((fp0, dp0))
        # A última iteração solicitada já foi calculada, mesmo se o valor
        # arredondado se repetiu. Só o resíduo zero indica um zero numérico.
        if fp == 0 or (iteracoes_fixas and iteracao == max_iteracoes):
            return p
        # Se p ficou igual a p0, o computador não consegue mais mudar o chute.
        if p == p0:
            # O arredondamento pode ocultar uma correção já dentro da tolerância.
            if not iteracoes_fixas and abs(correcao) < tolerancia:
                return p
            raise ValueError("Newton não avançou: limite da precisão disponível.")
        # tolerancia é o limite para a diferença entre dois chutes seguidos. (Passo 4)
        # Se a questão pede uma volta específica, ativo iteracoes_fixas e sigo até ela ou até achar uma raiz exata.
        if not iteracoes_fixas and abs(p - p0) < tolerancia:
            return p
        # O chute novo passa a ser o ponto de partida da próxima volta. (Passo 6)
        p0 = p
    # Se as voltas acabaram antes de atingir a tolerância, aviso que o método falhou. (Passo 7)
    raise ValueError(f"O método falhou após {max_iteracoes} iterações. N0 = {max_iteracoes}.")
