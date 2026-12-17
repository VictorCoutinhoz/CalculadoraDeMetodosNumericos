import unittest

from calculadora import calcular
from expressoes.derivada import derivar
from expressoes.funcoes import analisar, ler_funcao, ler_valor


class LimitesDeCalculoTest(unittest.TestCase):
    def test_fracao_nao_promete_precisao_perdida_na_saida(self):
        for f, a, b in [("x^2-2", "1", "5/3"), ("x-1-1/10^16", "1+1/10^16", "2")]:
            with self.subTest(f=f), self.assertRaisesRegex(ValueError, "precisão"):
                calcular(dict(metodo="bissecao", funcao=f, a=a, b=b, tolerancia="1e-21"))

    def test_newton_correcao_menor_que_um_ulp(self):
        for p in ("1.5", "1.414213562373095"):
            r = calcular(dict(metodo="newton", funcao="x^2-2", p0=p, tolerancia="1e-12"))
            self.assertEqual(r["estado"], "convergiu")
            self.assertLess(abs(r["detalhes"]["residuo"]), 1e-14)
        with self.assertRaisesRegex(ValueError, "precisão"):
            calcular(dict(metodo="newton", funcao="x^2-2", p0="1.5", tolerancia="1e-22"))

    def test_sinal_com_expoente_decimal_e_termos_nulos(self):
        for f in ("x^3.0-3*x^2+3*x-1", "x^3-3*x^2+3*x-1+sin(0)",
                  "x^3-3*x^2+3*x-1+10^-8-10^-8"):
            with self.subTest(f=f):
                r = calcular(dict(metodo="bissecao", funcao=f, a="0", b="2.000004"))
                self.assertLess(abs(r["resultado"][0]-1), 1e-6)

    def test_passo_decimal_curto_em_intervalo_deslocado(self):
        dados = dict(metodo="euler", funcao="1", a="1", b="1.000000000001", alfa="0", h="1e-12")
        r = calcular(dados)
        self.assertEqual(r["resultado"], [1e-12])
        self.assertEqual(r["detalhes"]["h"], 1e-12)
        with self.assertRaisesRegex(ValueError, "dividir"):
            calcular(dict(dados, h="3e-13"))

    def test_bissecao_mantem_raiz_apos_cancelamento_e_divisao(self):
        for funcao in ("x^5-5*x^4+10*x^3-10*x^2+5*x-1", "(x-1)^5",
                       "(x^3-3*x^2+3*x-1)/2", "(x^3-3*x^2+3*x-1)/3"):
            with self.subTest(funcao=funcao):
                resposta = calcular({"metodo": "bissecao", "funcao": funcao, "a": "0",
                                     "b": "2.000004", "tolerancia": "1e-6"})
                self.assertEqual(resposta["estado"], "convergiu")
                self.assertEqual(len(resposta["linhas"]), 21)
                self.assertLess(abs(resposta["resultado"][0] - 1), 1e-6)
                for _, a, b, p, fp, _ in resposta["linhas"]:
                    self.assertLessEqual(a, 1)
                    self.assertGreaterEqual(b, 1)
                    self.assertGreater((p - 1) * fp, 0)

    def test_newton_confere_funcao_e_derivada_antes_de_parar(self):
        resposta = calcular({"metodo": "newton", "funcao": "x^3-3*x^2+3*x-1",
                             "p0": "1.000002", "criterio": "iteracoes", "iteracoes": "2",
                             "quadro": True})
        self.assertEqual(len(resposta["linhas"]), 2)
        fp, dp = resposta["quadro"]["etapas"][0]
        self.assertAlmostEqual(fp, 8e-18, delta=1e-28)
        self.assertAlmostEqual(dp, 12e-12, delta=1e-22)

    def test_newton_entrega_ultima_iteracao_sem_confundir_estagnacao_com_raiz(self):
        dados = {"metodo": "newton", "funcao": "x^2-2", "p0": "1.5", "criterio": "iteracoes"}
        resposta = calcular(dict(dados, iteracoes="5"))
        self.assertEqual(len(resposta["linhas"]), 5)
        self.assertEqual(resposta["estado"], "iteracoes")
        self.assertNotEqual(resposta["detalhes"]["residuo"], 0)
        with self.assertRaisesRegex(ValueError, "precisão"):
            calcular(dict(dados, iteracoes="100"))

    def test_conferencia_limita_tamanho_do_denominador(self):
        with self.assertRaisesRegex(ValueError, "limite"):
            ler_funcao("(x/(10^32)^2)^32", conferir_sinal=True)(1)

    def test_recusa_decimal_alterado_antes_de_certificar_raiz(self):
        dados = {"metodo": "bissecao", "a": "0", "b": "2", "quadro": True}
        for literal in ("1.0000000000000001", "1.0000000000000001e0", "1e-400"):
            with self.subTest(literal=literal), self.assertRaisesRegex(ValueError, "precisão"):
                calcular(dict(dados, funcao=f"x-1-({literal}-1)*10^8*10^8"))
        self.assertEqual(calcular(dict(dados, funcao="x-1.0000000000000000"))["resultado"], [1])
        fracao = calcular(dict(dados, funcao="x-1-((1+1/10^16)-1)*10^8*10^8"))
        self.assertEqual(fracao["resultado"], [2])
        self.assertEqual(fracao["linhas"], [])

    def test_bissecao_confere_extremos_com_a_mesma_aritmetica_da_funcao(self):
        for a, b, raiz, esperado in (("0.1+0.2", "1", "0.1+0.2", 0.3),
                                     ("0", "0.3-0.2", "0.3-0.2", 0.1),
                                     ("1/3", "1", "1/3", 1/3)):
            with self.subTest(raiz=raiz):
                resultado = calcular({"metodo": "bissecao", "funcao": f"x-({raiz})", "a": a, "b": b})
                self.assertEqual(resultado["resultado"], [esperado])
                self.assertEqual(resultado["linhas"], [])
                self.assertEqual(resultado["detalhes"]["residuo"], 0)

    def test_tempo_final_no_rotulo_da_edo(self):
        resposta = calcular({"metodo": "euler", "funcao": "1000000", "a": "1", "b": "1.000001",
                             "h": "0.000001", "alfa": "0", "exata": "1000000*(t-1)", "comparar": True})
        self.assertEqual(resposta["rotulos"], ["y(1.000001)"])
        self.assertEqual(tuple(resposta["linhas"][0][1:]), (1, 0))
        self.assertEqual(resposta["linhas"][-1][1], 1.000001)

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

    def test_conferencia_racional_respeita_orcamento_e_dominio(self):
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
