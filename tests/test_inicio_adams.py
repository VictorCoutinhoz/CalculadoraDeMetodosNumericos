import math
import unittest
from unittest.mock import patch

from calculadora import calcular, notacao_adams
from expressoes.funcoes import ler_funcao


class InicioAdamsTest(unittest.TestCase):
    dados = {"metodo": "adams", "funcao": "y", "a": "0", "b": "1", "h": "0.25",
             "alfa": "1", "quadro": True}

    def test_escolhe_rk4_mesmo_quando_ha_valores_iniciais_antigos(self):
        resultado = calcular({**self.dados, "inicio": "rk4", "iniciais": "99;99;99"})
        self.assertEqual(resultado["linhas"], calcular(self.dados)["linhas"])
        self.assertEqual(resultado["inicio"], "rk4")
        self.assertEqual(resultado["detalhes"]["inicio"], "rk4")
        self.assertEqual(len(resultado["quadro"]["etapas"][0]), 4)

    def test_preserva_iniciais_antigos_e_referencia_opcional(self):
        entrada = {**self.dados, "funcao": "1", "iniciais": "1,25;1,5;1,75", "exata": "1+t",
                   "comparar": True}
        esperado = calcular(entrada)
        self.assertEqual(esperado, calcular({**entrada, "inicio": "informar"}))
        self.assertEqual(esperado["inicio"], "informar")
        self.assertEqual([linha[2] for linha in esperado["linhas"][:4]], [1, 1.25, 1.5, 1.75])
        self.assertEqual(esperado["valores_exatos"], [[1], [1.25], [1.5], [1.75], [2]])
        sem_exata = calcular({**entrada, "exata": ""})
        self.assertEqual(sem_exata["linhas"], esperado["linhas"])
        self.assertNotIn("valores_exatos", sem_exata)

    def test_rejeita_referencia_incompativel_mesmo_sem_usar_a_exata_para_iniciar(self):
        for inicio, exata in [("informar", "2+t"), ("rk4", "1/t")]:
            with self.subTest(inicio=inicio), self.assertRaisesRegex(ValueError, "condição inicial"):
                calcular({**self.dados, "inicio": inicio, "iniciais": "1,25;1,5;1,75", "exata": exata})

    def test_usa_a_exata_para_iniciar_e_comparar_sem_mudar_o_formato(self):
        entrada = {**self.dados, "inicio": "exata", "exata": "exp(t)", "iniciais": "99;99;99"}
        resultado = calcular({**entrada, "comparar": True})
        exatos = [math.exp(linha[1]) for linha in resultado["linhas"]]
        self.assertEqual([linha[2] for linha in resultado["linhas"][:4]], exatos[:4])
        self.assertEqual(resultado["valores_exatos"], [[valor] for valor in exatos])
        self.assertEqual(resultado["detalhes"]["inicio"], "exata")
        self.assertEqual(resultado["inicio"], "exata")
        self.assertEqual(resultado["quadro"]["etapas"][:3], [None] * 3)
        self.assertNotIn("comparacao", resultado)
        self.assertNotIn("curva_exata", resultado)
        self.assertEqual(len(calcular(entrada)["curva_exata"]), 161)

    def test_valida_a_condicao_inicial_e_os_pontos_necessarios_ao_iniciar_pela_exata(self):
        casos = [("", "Informe a solução exata"), ("1/t", "condição inicial"),
                 ("2+t", "condição inicial"), ("1/(1-4*t)", r"a \+ h")]
        for exata, erro in casos:
            with self.subTest(exata=exata), self.assertRaisesRegex(ValueError, erro):
                calcular({**self.dados, "inicio": "exata", "exata": exata})

    def test_rejeita_modo_desconhecido_ou_iniciais_incompletos(self):
        for entrada, erro in [
            ({"inicio": "euler"}, "como obter"),
            ({"inicio": "informar"}, "Informe os valores"),
            ({"inicio": "informar", "iniciais": "1;2"}, "3 valores iniciais"),
        ]:
            with self.subTest(entrada=entrada), self.assertRaisesRegex(ValueError, erro):
                calcular({**self.dados, **entrada})

    def test_debita_as_quatro_avaliacoes_da_exata_antes_de_comparar(self):
        custo_edo = 4 * ler_funcao("y", ("t", "y")).custo
        custo_exata = ler_funcao("exp(t)", ("t",)).custo
        entrada = {**self.dados, "inicio": "exata", "exata": "exp(t)", "comparar": True}
        with patch("calculadora.MAX_CUSTO_CALCULO", custo_edo + 4 * custo_exata - 1):
            with self.assertRaisesRegex(ValueError, "limite de trabalho"):
                calcular(entrada)
        # Quatro avaliações para a inicialização e cinco para as linhas de t=0 a t=1.
        custo_total = custo_edo + (4 + 5) * custo_exata
        with patch("calculadora.MAX_CUSTO_CALCULO", custo_total - 1):
            with self.assertRaisesRegex(ValueError, "comparação.*limite"):
                calcular(entrada)
        with patch("calculadora.MAX_CUSTO_CALCULO", custo_total):
            self.assertEqual(calcular(entrada)["valores_exatos"], [[math.exp(i / 4)] for i in range(5)])

    def test_reserva_o_custo_dos_valores_informados_e_do_rk4(self):
        custo_edo = ler_funcao("y", ("t", "y")).custo
        custo_iniciais = sum(ler_funcao(str(numero), ()).custo for numero in (1, 2, 3))
        casos = [({"inicio": "informar", "iniciais": "1;2;3"}, 4 * custo_edo + custo_iniciais),
                 ({"inicio": "rk4"}, 16 * custo_edo)]
        for configuracao, limite in casos:
            with self.subTest(configuracao=configuracao):
                with patch("calculadora.MAX_CUSTO_CALCULO", limite - 1):
                    with self.assertRaisesRegex(ValueError, "limite de trabalho"):
                        calcular({**self.dados, **configuracao})
                with patch("calculadora.MAX_CUSTO_CALCULO", limite):
                    self.assertEqual(calcular({**self.dados, **configuracao})["estado"], "concluido")

    def test_previa_em_mathml_usa_as_tres_origens_e_suporta_latex(self):
        exata = notacao_adams({**self.dados, "inicio": "exata", "exata": "1+t"})
        self.assertEqual(len(exata["iniciais"]), 4)
        self.assertIn("<mn>0.25</mn>", exata["iniciais"][1])
        self.assertIn("<mn>1.25</mn>", exata["iniciais"][1])

        rk4 = notacao_adams({**self.dados, "inicio": "rk4", "formato_funcao": "latex",
                             "funcao": r"\frac{y}{1}"})
        self.assertEqual(len(rk4["iniciais"]), 4)
        self.assertIn("≈", rk4["iniciais"][1])
        self.assertEqual(rk4, notacao_adams({**self.dados, "inicio": "rk4", "funcao": "y/1"}))

        informados = notacao_adams({**self.dados, "inicio": "informar", "iniciais": "1;2;3"})
        self.assertEqual(len(informados["iniciais"]), 4)
        self.assertIn("<mo>=</mo><mn>2</mn>", informados["iniciais"][2])

    def test_previa_nao_executa_avaliacoes_acima_do_orcamento(self):
        with patch("calculadora.MAX_CUSTO_CALCULO", 1):
            for modo in ("exata", "rk4"):
                with self.subTest(modo=modo):
                    previa = notacao_adams({**self.dados, "inicio": modo, "exata": "exp(t)"})
                    self.assertEqual(len(previa["iniciais"]), 1)
                    self.assertIsNotNone(previa["exata"])


class QuadroBissecaoTest(unittest.TestCase):
    def test_registra_fa_por_iteracao_sem_estourar_a_meia_largura(self):
        resposta = calcular({"metodo": "bissecao", "funcao": "x-2", "a": "-1.7e308",
                              "b": "1.7e308", "criterio": "iteracoes", "iteracoes": 3,
                              "quadro": True})
        self.assertEqual(resposta["linhas"][0][-1], 1.7e308)
        self.assertTrue(all(math.isfinite(linha[-1]) for linha in resposta["linhas"]))
        self.assertEqual(resposta["quadro"]["etapas"], [(-1.7e308,), (-2.0,), (-2.0,)])
