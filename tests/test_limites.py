import unittest

from calculadora import calcular
from expressoes.derivada import derivar
from expressoes.funcoes import analisar, ler_funcao, ler_valor


class LimitesDeCalculoTest(unittest.TestCase):
    def test_bissecao_confere_o_sinal_apesar_do_cancelamento(self):
        dados = {"metodo": "bissecao", "a": "0", "b": "2.000004", "tolerancia": "10^-6",
                 "funcao": "x^3-3*x^2+3*x-1", "quadro": True}
        resposta = calcular(dados)
        self.assertAlmostEqual(resposta["linhas"][0][4], 8e-18, delta=1e-26)
        self.assertLess(abs(resposta["resultado"][0] - 1), 1e-6)
        self.assertLess(resposta["linhas"][-1][-1], 1e-6)
        self.assertEqual(resposta["estado"], "convergiu")
        for _, _, _, p, fp, _ in resposta["linhas"]:
            self.assertEqual(fp > 0, p > 1)

    def test_conferencia_decimal_respeita_orcamento_e_dominio(self):
        dados = {"metodo": "bissecao", "a": "0", "b": "2", "limite": 5000}
        with self.assertRaisesRegex(ValueError, "limite de trabalho"):
            calcular(dict(dados, funcao=" + ".join(["x^2"] * 5) + "-1"))
        with self.assertRaisesRegex(ValueError, "precisão disponível"):
            calcular(dict(dados, funcao="x^3", a="1e-120"))
        self.assertEqual(calcular(dict(dados, funcao="x^2-1"))["resultado"], [1.0])

    def test_recusa_potencia_inteira_acima_do_limite(self):
        with self.assertRaisesRegex(ValueError, "inteiro.*limite"):
            ler_valor("2^4100 / 2^4100")

    def test_recusa_produto_inteiro_acima_do_limite(self):
        with self.assertRaisesRegex(ValueError, "inteiro.*limite"):
            ler_valor("2^3000 * 2^1500 / 2^4095")

    def test_mantem_a_precisao_inteira_ate_a_divisao(self):
        self.assertEqual(ler_valor("(2^60 + 1) - 2^60"), 1)
        self.assertEqual(ler_valor("2^4095 / 2^4095"), 1.0)

    def test_recusa_uma_arvore_profunda(self):
        with self.assertRaisesRegex(ValueError, "expressão.*complexa"):
            ler_funcao("-" * 65 + "x")

    def test_recusa_uma_arvore_com_muitos_termos(self):
        expressao = "x"
        for _ in range(8):
            expressao = f"({expressao}+{expressao})"
        with self.assertRaisesRegex(ValueError, "expressão.*complexa"):
            ler_funcao(expressao)

    def test_recusa_texto_comprido_antes_de_ler_a_arvore(self):
        with self.assertRaisesRegex(ValueError, "4000 caracteres"):
            ler_funcao("(" + " " * 4000 + "x)")

    def test_recusa_expansao_simbolica_acima_do_limite(self):
        raiz = analisar("sin(" * 30 + "x" + ")" * 30)
        with self.assertRaisesRegex(ValueError, "derivada.*complexa"):
            derivar(raiz)

    def test_recusa_o_custo_combinado_de_iteracoes_e_expressao(self):
        with self.assertRaisesRegex(ValueError, "limite de trabalho"):
            calcular({"metodo": "bissecao", "funcao": " + ".join(["sin(x)"] * 12),
                      "a": 0, "b": 1, "criterio": "iteracoes", "iteracoes": 5000})

    def test_recusa_um_sistema_com_tabela_acima_do_limite(self):
        with self.assertRaisesRegex(ValueError, "passos.*equações"):
            calcular({"metodo": "sistemas", "funcao": "\n".join(["1"] * 13),
                      "a": 0, "b": 2, "h": "0.001", "alfa": ";".join(["0"] * 13)})

    def test_confere_a_quantidade_de_iniciais_antes_de_avaliar_os_valores(self):
        with self.assertRaisesRegex(ValueError, "2 valores iniciais"):
            calcular({"metodo": "sistemas", "funcao": "1\n-2", "a": 0, "b": 2,
                      "h": "0.1", "alfa": "0;0;valor"})

    def test_rk4_aceita_cinco_mil_passos_em_uma_edo_simples(self):
        resultado = calcular({"metodo": "rk4", "funcao": "t", "a": 0, "b": 5,
                              "h": "0.001", "alfa": 0})
        self.assertEqual(len(resultado["linhas"]), 5001)
        self.assertAlmostEqual(resultado["resultado"][0], 12.5)

    def test_sistema_com_duas_equacoes_mantem_resultados(self):
        resultado = calcular({"metodo": "sistemas", "funcao": "1\n-2", "a": 0, "b": 2,
                              "h": "0.1", "alfa": "0;0", "quadro": True})
        self.assertEqual(len(resultado["linhas"]), 21)
        self.assertEqual(len(resultado["quadro"]["etapas"]), 20)
        self.assertAlmostEqual(resultado["resultado"][0], 2)
        self.assertAlmostEqual(resultado["resultado"][1], -4)
