"""Ciclo de vida da calculadora portátil e controles em janelas de notebook."""
import json
import sys
import tempfile
import unittest
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from unittest.mock import patch

from interface import criar_servidor

try:
    from playwright.sync_api import expect, sync_playwright
except ModuleNotFoundError:
    sync_playwright = None


class ServidorDeTeste(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.servidor = criar_servidor(0, Path(temp.name) / "teste.sqlite3")
        self.addCleanup(self.servidor.server_close)
        thread = Thread(target=self.servidor.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.servidor.shutdown)


class TestDesktop(ServidorDeTeste):
    def enviar(self, aba, aberta, autenticar=True):
        headers = {"Content-Type": "application/json"}
        if autenticar:
            headers["Authorization"] = "Bearer " + self.servidor.token_sessao
        with closing(HTTPConnection(self.servidor.host_local, timeout=5)) as cliente:
            cliente.request("POST", "/api/aba", json.dumps({"aba": aba, "aberta": aberta}), headers)
            resposta = cliente.getresponse()
            return resposta.status, json.load(resposta)

    def test_servidor_normal_independe_de_abas(self):
        self.assertEqual(self.enviar("a" * 32, True), (200, {"automatico": False}))

    def test_fechamento_aguarda_ultima_aba_e_permite_recarregar(self):
        from desktop import Abas
        with patch("desktop.monotonic", return_value=0) as tempo:
            abas = self.servidor.abas = Abas()
            a, b = "a" * 32, "b" * 32
            self.assertEqual(self.enviar(a, True), (200, {"automatico": True}))
            self.assertEqual(self.enviar(b, True)[0], 200)
            self.assertEqual(self.enviar(b, False, False)[0], 401)
            self.assertEqual(self.enviar(b, "false")[0], 400)
            self.assertEqual(self.enviar(a, False)[0], 200)
            tempo.return_value = 20
            self.assertTrue(abas.ativas())
            self.enviar(b, False)
            tempo.return_value = 21
            self.assertTrue(abas.ativas())
            self.enviar(a, True)
            tempo.return_value = 40
            self.assertTrue(abas.ativas())
            self.enviar(a, False)
            tempo.return_value = 55
            self.assertFalse(abas.ativas())

    def test_expira_se_o_navegador_nao_abrir_ou_parar_de_responder(self):
        from desktop import Abas
        with patch("desktop.monotonic", return_value=0) as tempo:
            abas = Abas()
            tempo.return_value = 120
            self.assertFalse(abas.ativas())
            self.servidor.abas = abas = Abas()
            self.enviar("d" * 32, True)
            tempo.return_value += 70
            self.enviar("d" * 32, True)
            tempo.return_value += 75
            self.assertTrue(abas.ativas())
            tempo.return_value += 25
            self.assertFalse(abas.ativas())

    def test_desconexao_sem_pagehide_libera_aba(self):
        import socket
        from desktop import Abas
        with patch("desktop.monotonic", return_value=0) as tempo:
            abas = Abas()
            cliente, servidor = socket.socketpair()
            with servidor:
                cliente.close()
                abas.acompanhar({"aba": "a" * 32, "aberta": True, "acompanhar": True}, servidor)
            tempo.return_value = 7
            self.assertFalse(abas.ativas())

    def test_muitas_abas_reservam_conexoes_para_calculos(self):
        from desktop import Abas
        abas = Abas()
        for _ in range(3):
            self.assertTrue(abas.canais.acquire(False))
        resposta = abas.acompanhar({"aba": "b" * 32, "aberta": True, "acompanhar": True}, None)
        self.assertEqual(resposta, {"automatico": True})
        self.assertTrue(abas.ativas())


@unittest.skipIf(sync_playwright is None, "Playwright não instalado")
class TestInterfaceDesktop(ServidorDeTeste):
    @classmethod
    def setUpClass(cls):
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.navegador = pw.chromium.launch(channel="msedge" if sys.platform == "win32" else None)
        cls.addClassCleanup(cls.navegador.close)

    def setUp(self):
        super().setUp()
        self.url = f"{self.servidor.origem}/#sessao={self.servidor.token_sessao}"
        self.pagina = self.navegador.new_page(viewport={"width": 1100, "height": 620}, reduced_motion="reduce")
        self.addCleanup(self.pagina.close)
        self.pagina.set_default_timeout(5000)

    def test_exemplo_e_tabela_ampliada_em_janela_baixa(self):
        pagina = self.pagina
        pagina.goto(self.url)
        pagina.click("#abrir-exemplo")
        pagina.click("#aba-tabela")
        self.assertIn("0.625", pagina.locator("#table-body tr").last.inner_text())
        pagina.click("#ampliar")
        self.assertFalse(pagina.locator("#formulario").is_visible())
        pagina.keyboard.press("Escape")
        self.assertTrue(pagina.locator("#formulario").is_visible())
        pagina.click("#aba-exercicios")
        pagina.click('[data-id="acervo-adams-01"]')
        pagina.click("#ficha-resolver")
        pagina.wait_for_selector("#resultado")
        botao = pagina.locator("#calcular").bounding_box()
        self.assertLessEqual(botao["y"] + botao["height"], 620)

    def test_newton_primeira_e_ultima_linha_visiveis_sem_ampliar(self):
        pagina = self.pagina
        pagina.goto(self.url)
        pagina.select_option("#metodo-compacto", "newton")
        pagina.click("#abrir-exemplo")
        pagina.click("#aba-tabela")
        for largura, altura in [(768, 540), (721, 520), (1121, 520)]:
            pagina.set_viewport_size({"width": largura, "height": altura})
            for fim in (False, True):
                with self.subTest(largura=largura, altura=altura, fim=fim):
                    visivel = pagina.locator("#table-scroll").evaluate("""(painel, fim) => {
                        painel.scrollTop = fim ? painel.scrollHeight : 0;
                        const linhas = painel.querySelector('tbody').rows;
                        const linha = linhas[fim ? linhas.length - 1 : 0];
                        const celula = linha.cells[0].getBoundingClientRect();
                        const topo = painel.getBoundingClientRect().top + painel.clientTop;
                        const cabecalho = painel.querySelector('th').getBoundingClientRect();
                        const fimPainel = painel.parentElement.getBoundingClientRect().bottom;
                        return celula.top >= cabecalho.bottom - 1 &&
                            celula.bottom <= Math.min(innerHeight, fimPainel, topo + painel.clientHeight) + 1;
                    }""", fim)
                    self.assertTrue(visivel)

    def test_exemplo_aguarda_calculo_anterior_apos_troca_de_metodo(self):
        pagina = self.pagina
        pendentes = []
        pagina.route("**/api/calcular", lambda rota: pendentes.append(rota), times=1)
        pagina.goto(self.url)
        with pagina.expect_request("**/api/calcular"):
            pagina.click("#abrir-exemplo")
        pagina.select_option("#metodo-compacto", "euler")
        expect(pagina.locator("#abrir-exemplo")).to_be_visible()
        self.assertTrue(pagina.is_disabled("#abrir-exemplo"))
        self.assertTrue(pagina.is_disabled("#ficha-resolver"))
        pendentes[0].continue_()
        expect(pagina.locator("#abrir-exemplo")).to_be_enabled()
        expect(pagina.locator("#ficha-resolver")).to_be_enabled()
        with pagina.expect_request("**/api/calcular") as pedido:
            pagina.click("#abrir-exemplo")
        self.assertEqual(pedido.value.post_data_json["metodo"], "euler")
        expect(pagina.locator("#resultado")).to_be_visible()

    def test_salvar_ficha_pessoal_oculta_exemplo(self):
        pagina = self.pagina
        pagina.goto(self.url)
        expect(pagina.locator("#abrir-exemplo")).to_be_visible()
        for campo, valor in [("funcao", "x^2-2"), ("a", "1"), ("b", "2")]:
            pagina.fill("#" + campo, valor)
        pagina.click("#salvar-exercicio")
        pagina.fill("#editor-nome", "Minha raiz")
        pagina.click("#editor-confirmar")
        expect(pagina.locator("#exercicio-titulo")).to_have_text("Minha raiz")
        self.assertFalse(pagina.is_visible("#exemplo"))

    def test_sessao_invalida_para_de_renovar_e_aceita_nova_sessao(self):
        pagina = self.pagina
        respostas = []
        pagina.on("response", lambda r: respostas.append(r.status) if r.url.endswith("/api/aba") else None)
        with pagina.expect_response("**/api/aba"):
            pagina.goto(self.servidor.origem + "/#sessao=invalida")
        pagina.wait_for_timeout(1300)
        self.assertEqual(respostas, [401])
        with pagina.expect_response("**/api/aba"):
            pagina.goto(self.url)
        expect(pagina.locator("#abrir-exemplo")).to_be_visible()
        self.assertEqual(respostas, [401, 200])
