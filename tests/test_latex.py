import unittest

from calculadora import calcular, derivar, notacao_funcao


class EntradaLatexTest(unittest.TestCase):
    def test_calcula_os_oito_metodos_com_a_mesma_tabela_da_funcao_padrao(self):
        fixas = {"criterio": "iteracoes", "iteracoes": "3"}
        edo = {"a": "0", "b": "1", "h": "0.2", "alfa": "1"}
        casos = [
            ("bissecao", r"f(x)=\sqrt{x}-\cos(x)", "sqrt(x)-cos(x)",
             {**fixas, "a": "0", "b": "1"}),
            ("newton", r"x^2-\frac{4}{\frac{6}{3}}=0", "x^2-4/(6/3)",
             {**fixas, "p0": "1"}),
            ("euler", r"0,5ty+\pi", "0.5*t*y+pi", edo),
            ("ponto_medio", r"(t+1)^{-2}y", "(t+1)^(-2)*y", edo),
            ("euler_modificado", r"\ln\left(t+1\right)+\exp\{y\}", "log(t+1)+exp(y)",
             {**edo, "alfa": "-1"}),
            ("rk4", r"\sin(\pi t)\cdot y", "sin(pi*t)*y", edo),
            ("sistemas", "\\frac{y_{2}}{2}\n-2y_1", "y2/2\n-2*y1",
             {**edo, "alfa": "0;1"}),
            ("adams", r"1+\frac{y}{t+1}", "1+y/(t+1)", edo),
        ]
        for metodo, latex, padrao, outros in casos:
            with self.subTest(metodo=metodo):
                dados = {"metodo": metodo, "quadro": True, **outros}
                esperado = calcular({**dados, "funcao": padrao})
                atual = calcular({**dados, "funcao": latex, "formato_funcao": "latex"})
                for chave in ("resultado", "linhas", "quadro", "estado"):
                    self.assertEqual(atual[chave], esperado[chave])

    def test_previa_e_derivada_usam_a_mesma_conversao(self):
        dados = {"metodo": "newton", "funcao": r"\sqrt{x}-\cos(x)", "formato_funcao": "latex"}
        self.assertEqual(notacao_funcao(dados), {"linhas": ["f(x) = sqrt(x) - cos(x)"]})
        self.assertEqual(derivar(dados), derivar({"funcao": "sqrt(x)-cos(x)"}))
        self.assertEqual(derivar({**dados, "funcao": "x^{2}-2=0"}), derivar({"funcao": "x^2-2"}))

    def test_previa_e_calculo_indicam_comandos_trechos_e_nomes_invalidos(self):
        casos = [(r"\sum{x}", r"\\sum"), (r"\frac{1}", r"\\frac"),
                 ("(x+1]", r"\]"), ("x=1", "=1"), ("x+z", "z"),
                 (r"\sqrt[3]{x}", r"\\sqrt"), ("x_2", "x2")]
        dados = {"metodo": "bissecao", "formato_funcao": "latex", "a": "0", "b": "1"}
        for funcao, trecho in casos:
            for operacao in (notacao_funcao, calcular):
                with self.subTest(funcao=funcao, operacao=operacao.__name__):
                    with self.assertRaisesRegex(ValueError, trecho):
                        operacao({**dados, "funcao": funcao})

    def test_conversao_preserva_original_e_retorna_os_campos_normalizados(self):
        from expressoes.latex import normalizar_formulario

        entrada = {"funcao": r"\(\sqrt{x}-\cos(x)\)", "formato_funcao": "latex", "metodo": "newton"}
        self.assertEqual(normalizar_formulario(entrada)["funcao"], "sqrt(x)-cos(x)")
        self.assertEqual(entrada["funcao"], r"\(\sqrt{x}-\cos(x)\)")

    def test_interpreta_raiz_curta_e_argumentos_trigonometricos_abreviados(self):
        dados = {"metodo": "bissecao", "a": "0", "b": "1", "criterio": "iteracoes"}
        latex = r"f\left(x\right)=\sqrt12 + \sin 2x^2 - 2.5"
        atual = calcular({**dados, "funcao": latex, "formato_funcao": "latex"})
        esperado = calcular({**dados, "funcao": "sqrt(1)*2+sin(2*x^2)-2.5"})
        self.assertEqual(atual["linhas"], esperado["linhas"])

    def test_rejeita_equacao_completa_na_entrada_de_edo(self):
        with self.assertRaisesRegex(ValueError, "lado direito"):
            notacao_funcao({"funcao": "y'=ty", "formato_funcao": "latex", "metodo": "euler"})


class ComparacaoExataTest(unittest.TestCase):
    def test_avalia_cada_componente_exata_no_tempo_real_de_cada_linha(self):
        dados = {"metodo": "sistemas", "funcao": "y2\n-y1", "a": "0", "b": "1", "h": "0.5",
                 "alfa": "0;1", "exata": ["t^2", "1-t"], "comparar": True}
        resposta = calcular(dados)
        self.assertEqual(resposta["valores_exatos"], [[0, 1], [0.25, 0.5], [1, 0]])
        self.assertNotIn("curva_exata", resposta)

    def test_distingue_referencia_ausente_de_referencia_indefinida(self):
        dados = {"metodo": "euler", "funcao": "t", "a": "0", "b": "1", "h": "0.5", "alfa": "0"}
        self.assertEqual(calcular({**dados, "comparar": True})["resultado"], [0.25])
        with self.assertRaisesRegex(ValueError, "condição inicial"):
            calcular({**dados, "exata": "1/t", "comparar": True})
        with self.assertRaisesRegex(ValueError, r"t = 0\.5"):
            calcular({**dados, "exata": "t/(t-0.5)", "comparar": True})

    def test_chamadas_anteriores_preservam_a_curva_exata(self):
        dados = {"metodo": "euler", "funcao": "t", "a": "0", "b": "1", "h": "0.5", "alfa": "0"}
        resposta = calcular({**dados, "exata": "t^2"})
        self.assertEqual(len(resposta["curva_exata"]), 161)
        self.assertNotIn("valores_exatos", resposta)
