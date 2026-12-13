"""Testes opcionais de navegador com Playwright, Edge no Windows ou Chromium."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from interface import criar_servidor

try:
    from playwright.sync_api import expect, sync_playwright
except ModuleNotFoundError as erro:
    if erro.name != "playwright":
        raise
    sync_playwright = None


@unittest.skipIf(sync_playwright is None, "Playwright não instalado")
class TestExportacao(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        canal = "msedge" if sys.platform == "win32" else None
        cls.navegador = playwright.chromium.launch(channel=canal)
        cls.addClassCleanup(cls.navegador.close)

    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        servidor = criar_servidor(0, Path(pasta.name) / "catalogo.sqlite3")
        thread = Thread(target=servidor.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        self.addCleanup(servidor.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(servidor.shutdown)
        self.url = f"{servidor.origem}/#sessao={servidor.token_sessao}"
        self.contexto = self.navegador.new_context(accept_downloads=True)
        self.addCleanup(self.contexto.close)
        self.pagina = self.abrir_catalogo()
        self.pagina.locator('[data-id="acervo-bissecao-01"]').click()
        self.pagina.locator("#ficha-duplicar").click()
        self.pagina.locator("#editor-nome").fill("Minha bisseção")
        self.salvar(self.pagina)
        expect(self.pagina.locator("#ficha-titulo")).to_have_text("Minha bisseção")

    def abrir_catalogo(self):
        pagina = self.contexto.new_page()
        pagina.goto(self.url)
        pagina.locator("#aba-exercicios").click()
        return pagina

    def salvar(self, pagina):
        pagina.locator("#editor-confirmar").click()
        expect(pagina.locator("#editor-exercicio")).to_be_hidden()

    def baixar(self, pagina):
        pagina.locator("#exportar-tex").click()
        with pagina.expect_download() as evento:
            pagina.locator("#exportar-confirmar").click()
        arquivo = evento.value
        self.assertTrue(arquivo.suggested_filename.endswith(".tex"))
        texto = arquivo.path().read_text(encoding="utf-8")
        pagina.locator("#exportar-cancelar").click()
        return texto

    def test_variacao_persiste_ate_corrigir_enunciado_sem_recalcular(self):
        pagina = self.pagina
        pagina.locator("#ficha-usar").click()
        expect(pagina.locator("#iteracoes")).to_have_value("3")
        pagina.locator("#iteracoes").fill("4")
        pagina.locator("#calcular").click()
        pagina.locator("#calculo-final").click()
        pedidos = []
        pagina.on("request", lambda pedido: pedidos.append(pedido.url))
        pagina.locator("#salvar-exercicio").click()
        expect(pagina.locator("#editor-aviso-variacao")).to_be_visible()
        pagina.locator("#editor-nota").fill("Conferir na aula")
        self.salvar(pagina)
        texto = self.baixar(pagina)
        self.assertIn("Conferir na aula", texto)
        self.assertIn("Variação do exercício", texto)
        self.assertIn(r"\subsection*{Iteração 4}", texto)

        reaberta = self.abrir_catalogo()
        reaberta.locator("#filtro-origem").select_option("pessoal")
        reaberta.locator("#ficha-resolver").click()
        reaberta.locator("#calculo-final").click()
        expect(reaberta.locator("#exercicio-variacao")).to_contain_text("Variação")
        self.assertIn("Variação do exercício", self.baixar(reaberta))

        pagina.locator("#aba-exercicios").click()
        pagina.locator("#ficha-editar").click()
        enunciado = "Faça quatro iterações de bisseção."
        pagina.locator("#editor-enunciado").fill(enunciado)
        self.salvar(pagina)
        pagina.locator("#aba-calculadora").click()
        expect(pagina.locator("#exercicio-variacao")).to_have_text("")
        expect(pagina.locator("#quadro-etapa option:checked")).to_have_text("4")
        corrigido = self.baixar(pagina)
        self.assertIn(enunciado, corrigido)
        self.assertNotIn("Variação do exercício", corrigido)
        self.assertIn(r"\subsection*{Iteração 4}", corrigido)
        self.assertFalse(any(url.endswith("/api/calcular") for url in pedidos))

    def test_copia_pendente_preserva_texto_e_pode_ficar_sem_enunciado(self):
        pagina = self.pagina
        pagina.locator("#ficha-usar").click()
        pagina.locator("#iteracoes").fill("4")
        pagina.locator("#salvar-exercicio").click()
        original = pagina.locator("#editor-enunciado").input_value()
        self.assertTrue(original)
        self.salvar(pagina)
        pagina.locator("#ver-salvo").click()
        pagina.locator("#ficha-duplicar").click()
        expect(pagina.locator("#editor-enunciado")).to_have_value(original)
        expect(pagina.locator("#editor-aviso-variacao")).to_be_visible()
        self.salvar(pagina)
        pagina.locator("#ficha-resolver").click()
        pagina.locator("#calculo-final").click()
        self.assertIn("Variação do exercício", self.baixar(pagina))

        pagina.locator("#aba-exercicios").click()
        pagina.locator("#ficha-editar").click()
        pagina.locator("#editor-enunciado").fill("")
        self.salvar(pagina)
        pagina.locator("#aba-calculadora").click()
        self.assertNotIn("Variação do exercício", self.baixar(pagina))
        pagina.locator("#iteracoes").fill("5")
        pagina.locator("#calcular").click()
        pagina.locator("#calculo-final").click()
        self.assertNotIn("Variação do exercício", self.baixar(pagina))
        pagina.locator("#salvar-exercicio").click()
        expect(pagina.locator("#editor-aviso-variacao")).to_be_hidden()
        self.salvar(pagina)
        self.assertNotIn("Variação do exercício", self.baixar(pagina))

    def excluir_ficha(self, pagina):
        pagina.locator("#ficha-excluir").click()
        pagina.locator("#excluir-confirmar").click()
        expect(pagina.locator("#excluir-exercicio")).to_be_hidden()

    def test_copia_salva_mesmo_se_outra_aba_excluir_a_original(self):
        pagina = self.pagina
        itens = pagina.locator("#lista-exercicios [data-id]")
        original = itens.get_attribute("data-id")
        pagina.locator("#ficha-duplicar").click()
        pagina.locator("#editor-nome").fill("Cópia da aula")
        pagina.locator("#editor-detalhes summary").click()
        pagina.locator("#editor-nota").fill("Comparar com Newton")

        outra = self.abrir_catalogo()
        outra.locator("#filtro-origem").select_option("pessoal")
        self.excluir_ficha(outra)
        self.salvar(pagina)
        expect(itens).to_have_count(1)
        self.assertNotEqual(itens.get_attribute("data-id"), original)
        expect(pagina.locator("#catalogo-status")).to_contain_text("excluída em outra aba")
        expect(pagina.locator("#ficha-titulo")).to_have_text("Cópia da aula")
        expect(pagina.locator("#ficha-observacao")).to_have_text("Comparar com Newton")
        pagina.locator("#ficha-usar").click()
        expect(pagina.locator("#funcao")).to_have_value("sqrt(x) - cos(x)")
        expect(pagina.locator("#iteracoes")).to_have_value("3")

    def test_copia_de_original_excluida_mantem_rascunho_separado_na_calculadora(self):
        pagina = self.pagina
        pagina.locator("#ficha-editar").click()
        pagina.locator("#editor-nota").fill("Anotação da calculadora")
        pagina.locator("#editor-editar-dados").click()
        pagina.locator("#iteracoes").fill("5")
        pagina.locator("#aba-exercicios").click()
        pagina.locator("#ficha-duplicar").click()
        outra = self.abrir_catalogo()
        outra.locator("#filtro-origem").select_option("pessoal")
        self.excluir_ficha(outra)
        self.salvar(pagina)
        expect(pagina.locator("#ficha-observacao-campo")).to_be_hidden()

        pagina.locator("#aba-calculadora").click()
        expect(pagina.locator("#iteracoes")).to_have_value("5")
        pagina.locator("#salvar-exercicio").click()
        expect(pagina.locator("#editor-nota")).to_have_value("Anotação da calculadora")
        pagina.locator("#editor-nome").fill("Cinco iterações")
        self.salvar(pagina)
        pagina.locator("#ver-salvo").click()
        expect(pagina.locator("#lista-exercicios [data-id]")).to_have_count(2)
        expect(pagina.locator("#ficha-observacao")).to_have_text("Anotação da calculadora")

    def test_copia_pendente_se_original_for_excluida_apos_conflito(self):
        pagina = self.pagina
        pagina.locator("#ficha-usar").click()
        pagina.locator("#iteracoes").fill("4")
        pagina.locator("#salvar-exercicio").click()
        self.salvar(pagina)
        pagina.locator("#ver-salvo").click()
        pagina.locator("#ficha-duplicar").click()
        pagina.locator("#editor-nota").fill("Minha anotação")

        outra = self.abrir_catalogo()
        outra.locator("#filtro-origem").select_option("pessoal")
        outra.locator("#ficha-editar").click()
        outra.locator("#editor-nota").fill("Outra anotação")
        self.salvar(outra)
        with pagina.expect_response(lambda resposta: resposta.url.endswith("/api/exercicios")) as evento:
            pagina.locator("#editor-confirmar").click()
        self.assertEqual(evento.value.status, 409)
        self.excluir_ficha(outra)
        pagina.locator("#editor-recarregar").click()
        pagina.locator('#descartar [value="descartar"]').click()
        expect(pagina.locator("#editor-recarregar")).to_be_hidden()
        expect(pagina.locator("#editor-confirmar")).to_be_visible()
        expect(pagina.locator("#editor-nota")).to_have_value("Minha anotação")
        self.salvar(pagina)

        reaberta = self.abrir_catalogo()
        reaberta.locator("#filtro-origem").select_option("pessoal")
        reaberta.locator("#ficha-resolver").click()
        reaberta.locator("#calculo-final").click()
        texto = self.baixar(reaberta)
        self.assertIn("Minha anotação", texto)
        self.assertIn("Variação do exercício", texto)

    def test_sobrescritos_nos_titulos_das_copias(self):
        pagina = self.pagina
        for item, potencias in [("newton-05", ["x", "-x"]), ("euler-01", ["3t"]), ("euler-05", ["t-y"])]:
            with self.subTest(item=item):
                pagina.locator("#aba-exercicios").click()
                pagina.locator("#filtro-origem").select_option("prontos")
                pagina.locator(f'[data-id="acervo-{item}"]').click()
                pagina.locator("#ficha-duplicar").click()
                self.salvar(pagina)
                pagina.locator("#ficha-resolver").click()
                pagina.locator("#calculo-final").click()
                texto = self.baixar(pagina)
                titulo = texto.split(r"\section*{Enunciado}")[1].split(r"\smallskip")[0]
                self.assertNotIn("U+", titulo)
                for potencia in potencias:
                    self.assertIn("^{" + potencia + "}", titulo)

    def test_conflito_preserva_rascunho_e_exportacao_anterior(self):
        pagina = self.pagina
        pagina.locator("#ficha-resolver").click()
        pagina.locator("#calculo-final").click()
        anterior = self.baixar(pagina)
        pagina.locator("#aba-exercicios").click()
        pagina.locator("#ficha-editar").click()
        pagina.locator("#editor-nota").fill("Minha anotação")

        outra = self.abrir_catalogo()
        outra.locator("#filtro-origem").select_option("pessoal")
        outra.locator("#ficha-editar").click()
        outra.locator("#editor-nota").fill("Anotação da outra aba")
        self.salvar(outra)
        with pagina.expect_response(lambda resposta: resposta.request.method == "PATCH") as evento:
            pagina.locator("#editor-confirmar").click()
        self.assertEqual(evento.value.status, 409)
        expect(pagina.locator("#editor-exercicio")).to_be_visible()
        expect(pagina.locator("#editor-recarregar")).to_be_visible()
        expect(pagina.locator("#editor-erro")).to_contain_text("outra aba")
        expect(pagina.locator("#editor-nota")).to_have_value("Minha anotação")
        pagina.locator("#editor-recarregar").click()
        pagina.locator('#descartar [value="cancelar"]').click()
        expect(pagina.locator("#editor-nota")).to_have_value("Minha anotação")
        pagina.locator("#editor-recarregar").click()
        pagina.locator('#descartar [value="descartar"]').click()
        expect(pagina.locator("#editor-nota")).to_have_value("Anotação da outra aba")
        pagina.locator("#editor-cancelar").click()
        pagina.locator("#aba-calculadora").click()
        self.assertEqual(self.baixar(pagina), anterior)

    def test_rascunho_de_copia_nao_recupera_enunciado_automatico(self):
        pagina = self.pagina
        pagina.locator("#filtro-origem").select_option("prontos")
        pagina.locator('[data-id="acervo-bissecao-01"]').click()
        pagina.locator("#ficha-usar").click()
        pagina.locator("#salvar-exercicio").click()
        pagina.locator("#editor-detalhes summary").click()
        pagina.locator("#editor-nota").fill("Preservar esta nota")
        pagina.locator("#editor-editar-dados").click()
        pagina.locator("#iteracoes").fill("4")
        pagina.locator("#calcular").click()
        pagina.locator("#calculo-final").click()
        pagina.locator("#salvar-exercicio").click()
        expect(pagina.locator("#editor-enunciado")).to_have_value("")
        expect(pagina.locator("#editor-nota")).to_have_value("Preservar esta nota")
        pagina.locator("#editor-nome").fill("Bisseção em quatro iterações")
        self.salvar(pagina)
        texto = self.baixar(pagina)
        self.assertIn("Preservar esta nota", texto)
        self.assertNotIn("Variação do exercício", texto)
        self.assertNotIn("determinar", texto)

    def test_calculo_em_andamento_nao_recebe_enunciado_de_outra_funcao(self):
        pagina = self.pagina
        pagina.locator("#ficha-editar").click()
        pagina.locator("#editor-editar-dados").click()
        pendentes = []
        pagina.route("**/api/calcular", lambda rota: pendentes.append(rota))
        pagina.locator("#calcular").click()
        outra = self.abrir_catalogo()
        outra.locator("#filtro-origem").select_option("pessoal")
        outra.locator("#ficha-usar").click()
        outra.locator("#funcao").fill("x^2-0.5")
        outra.locator("#salvar-exercicio").click()
        outra.locator("#editor-enunciado").fill("Equação da segunda aba")
        self.salvar(outra)

        pagina.locator("#aba-exercicios").click()
        pagina.locator("#ficha-editar").click()
        pagina.locator("#editor-nota").fill("Nota da primeira aba")
        pagina.locator("#editor-confirmar").click()
        expect(pagina.locator("#editor-erro")).to_contain_text("outra aba")
        pagina.locator("#editor-cancelar").click()
        pagina.locator('#descartar [value="descartar"]').click()
        pagina.locator("#aba-calculadora").click()
        self.assertEqual(len(pendentes), 1)
        pendentes[0].continue_()
        pagina.locator("#calculo-final").click()
        texto = self.baixar(pagina)
        self.assertNotIn("Equação da segunda aba", texto)
        self.assertIn(r"\sqrt{x}", texto)
        self.assertIn(r"\subsection*{Iteração 3}", texto)
