"""Ciclo de vida da calculadora portátil e controles em janelas de notebook."""
import json
import sys
import tempfile
import unittest
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from threading import Event, Thread
from time import monotonic, sleep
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
    def test_suspensao_nao_desconta_tempo_da_aba_nem_prolonga_fechamento(self):
        from desktop import Abas
        with patch("desktop.monotonic", return_value=0) as tempo:
            abas = Abas()
            registro = {"aba": "a" * 32, "aberta": True}
            abas.atualizar(registro)
            for segundo in range(1, 55):
                tempo.return_value = segundo
                self.assertTrue(abas.ativas())
            tempo.return_value += 600
            self.assertTrue(abas.ativas())
            tempo.return_value += 1
            abas.atualizar(registro)
            for segundo in range(80):
                tempo.return_value += 1
                self.assertTrue(abas.ativas())
            abas.atualizar(dict(registro, aberta=False))
            tempo.return_value += 7
            self.assertFalse(abas.ativas())

    def test_congelamento_preserva_so_a_aba_pausada_e_tem_limite(self):
        from desktop import Abas
        with patch("desktop.monotonic", return_value=0) as tempo:
            abas = Abas()
            registro = {"aba": "b" * 32, "aberta": True}
            abas.atualizar({"aba": "a" * 32, "aberta": True})
            abas.atualizar(registro)
            abas.atualizar(dict(registro, congelada=True))
            for segundo in range(1, 181):
                tempo.return_value = segundo
                abas.ativas()
            self.assertEqual(set(abas.prazos), {"b" * 32})
            for segundo in range(181, 7202):
                tempo.return_value = segundo
                abas.ativas()
            self.assertFalse(abas.ativas())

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
            for _ in range(70):
                tempo.return_value += 1
                self.assertTrue(abas.ativas())
            self.enviar("d" * 32, True)
            for _ in range(94):
                tempo.return_value += 1
                self.assertTrue(abas.ativas())
            tempo.return_value += 2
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
        self.assertIsNone(pagina.get_attribute("#ampliar", "aria-pressed"))
        expect(pagina.locator("#ampliar")).to_have_accessible_name("Voltar ao formulário")
        self.assertFalse(pagina.locator("#formulario").is_visible())
        pagina.keyboard.press("Escape")
        expect(pagina.locator("#ampliar")).to_have_accessible_name("Ampliar")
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

    def test_primeira_coluna_acompanha_o_fundo_da_linha(self):
        pagina = self.pagina
        pagina.goto(self.url)
        pagina.click("#abrir-exemplo")
        pagina.click("#aba-tabela")
        pagina.click("#ampliar")
        for tema in ("claro", "escuro", "doutor"):
            pagina.select_option("#tema", tema)
            pagina.locator("#table-body tr").nth(1).hover()
            self.assertTrue(pagina.locator("#table-body tr").evaluate_all("""linhas =>
                linhas.every(tr => getComputedStyle(tr.cells[0]).backgroundColor ===
                    getComputedStyle(tr).backgroundColor)"""))

    def test_aba_congelada_volta_a_calcular_e_fecha(self):
        from desktop import Abas
        abas = self.servidor.abas = Abas()
        pagina = self.pagina
        pagina.goto(self.url)
        expect(pagina.locator("#abrir-exemplo")).to_be_visible()
        with pagina.expect_response(lambda r: r.url.endswith("/api/aba") and
                                    r.request.post_data_json.get("congelada")):
            pagina.evaluate("document.dispatchEvent(new Event('freeze'))")
        self.assertTrue(abas.congeladas)
        pagina.evaluate("document.dispatchEvent(new Event('resume'))")
        pagina.click("#abrir-exemplo")
        expect(pagina.locator("#resultado")).to_be_visible()
        pagina.close()
        fim = monotonic() + 3
        while abas.prazos and monotonic() < fim:
            sleep(0.05)
        self.assertFalse(abas.prazos)

    def test_calculo_autenticado_recupera_aba_apos_tres_falhas(self):
        from desktop import Abas
        abas = self.servidor.abas = Abas()
        primeira = self.pagina
        primeira.goto(self.url)
        expect(primeira.locator("#abrir-exemplo")).to_be_visible()
        segunda = self.navegador.new_page(reduced_motion="reduce")
        self.addCleanup(segunda.close)
        segunda.route("**/api/aba", lambda rota: rota.abort("connectionrefused"), times=3)
        segunda.goto(self.url)
        aviso = segunda.locator("#aviso-sessao")
        expect(aviso).to_be_visible(timeout=6000)
        segunda.click("#abrir-exemplo")
        expect(segunda.locator("#resultado")).to_be_visible()
        expect(aviso).to_be_hidden(timeout=3000)
        self.assertEqual(len(abas.prazos), 2)
        primeira.close()
        fim = monotonic() + 3
        while len(abas.prazos) > 1 and monotonic() < fim:
            sleep(0.05)
        self.assertEqual(len(abas.prazos), 1)
        with patch("desktop.monotonic", return_value=monotonic() + 7):
            self.assertTrue(abas.ativas())

    def _usar_encerramento_automatico(self):
        from desktop import Abas
        servidor = self.servidor
        servidor.shutdown()
        servidor.abas = Abas()
        servidor.timeout = 0.1
        parar = Event()

        def atender():
            while not parar.is_set() and servidor.abas.ativas():
                servidor.handle_request()
            servidor.server_close()

        thread = Thread(target=atender, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(parar.set)
        return thread

    def test_recarga_com_tres_falhas_lentas_preserva_ultima_aba(self):
        thread = self._usar_encerramento_automatico()
        pagina = self.pagina
        pagina.goto(self.url)
        expect(pagina.locator("#abrir-exemplo")).to_be_visible()
        falhas = []

        def atrasar(rota):
            if rota.request.post_data_json["aberta"] and len(falhas) < 3:
                falhas.append(monotonic())
                sleep(0.65)
                rota.abort("connectionrefused")
            else:
                rota.continue_()

        pagina.route("**/api/aba", atrasar)
        pagina.reload()
        pagina.wait_for_timeout(7500)
        self.assertEqual(len(falhas), 3)
        self.assertTrue(thread.is_alive())
        expect(pagina.locator("#aviso-sessao")).to_be_hidden()
        pagina.click("#abrir-exemplo")
        expect(pagina.locator("#resultado")).to_be_visible()

    def test_ultima_aba_recupera_registro_antes_do_encerramento(self):
        thread = self._usar_encerramento_automatico()
        primeira = self.pagina
        primeira.goto(self.url)
        expect(primeira.locator("#abrir-exemplo")).to_be_visible()
        segunda = self.navegador.new_page(reduced_motion="reduce")
        self.addCleanup(segunda.close)
        segunda.route("**/api/aba", lambda rota: rota.abort("connectionrefused"), times=3)
        segunda.goto(self.url)
        aviso = segunda.locator("#aviso-sessao")
        expect(aviso).to_be_visible(timeout=6000)
        primeira.close()
        segunda.wait_for_timeout(6800)
        self.assertTrue(thread.is_alive())
        expect(aviso).to_be_hidden()
        self.assertEqual(len(self.servidor.abas.prazos), 1)
        segunda.click("#abrir-exemplo")
        expect(segunda.locator("#resultado")).to_be_visible()
        segunda.close()
        thread.join(8)
        self.assertFalse(thread.is_alive())

    def test_retomada_preserva_registro_ate_confirmacao_apos_tres_falhas(self):
        thread = self._usar_encerramento_automatico()
        pagina = self.pagina
        pagina.goto(self.url)
        expect(pagina.locator("#abrir-exemplo")).to_be_visible()
        with pagina.expect_response(lambda r: r.url.endswith("/api/aba") and
                                    r.request.post_data_json.get("congelada")):
            pagina.evaluate("document.dispatchEvent(new Event('freeze'))")
        abas = self.servidor.abas
        registros = set(abas.congeladas)
        self.assertEqual(len(registros), 1)
        falhas = []

        def interromper_registro(rota):
            if rota.request.post_data_json["aberta"] and len(falhas) < 3:
                falhas.append(rota.request)
                rota.abort("connectionrefused")
            else:
                rota.continue_()

        pagina.route("**/api/aba", interromper_registro)
        pagina.evaluate("document.dispatchEvent(new Event('resume'))")
        aviso = pagina.locator("#aviso-sessao")
        expect(aviso).to_be_visible(timeout=6000)
        self.assertEqual(set(abas.prazos), registros)
        expect(aviso).to_be_hidden(timeout=4500)
        self.assertFalse(abas.congeladas)
        pagina.wait_for_timeout(3000)
        self.assertTrue(thread.is_alive())
        self.assertEqual(len(abas.prazos), 1)
        pagina.click("#abrir-exemplo")
        expect(pagina.locator("#resultado")).to_be_visible()

    def test_reconecta_sem_interacao_apos_pausa_de_trinta_segundos(self):
        pagina = self.pagina
        pagina.clock.install()
        pagina.route("**/api/aba", lambda rota: rota.abort("connectionrefused"), times=4)
        pagina.goto(self.url)
        aviso = pagina.locator("#aviso-sessao")
        expect(aviso).to_be_visible(timeout=6000)
        with pagina.expect_event("requestfailed", predicate=lambda r: r.url.endswith("/api/aba")):
            pagina.clock.fast_forward(3000)
        pagina.wait_for_timeout(100)
        with pagina.expect_response("**/api/aba"):
            pagina.clock.fast_forward(30000)
        expect(aviso).to_be_hidden()

    def test_falhas_de_conexao_interrompem_tentativas_rapidas_com_aviso(self):
        pagina = self.pagina
        pedidos = []

        def recusar(rota):
            pedidos.append(rota.request)
            rota.abort("connectionrefused")

        pagina.route("**/api/aba", recusar)
        pagina.clock.install()
        pagina.goto(self.url)
        expect(pagina.locator("#aviso-sessao")).to_contain_text("atalho", timeout=6000)
        expect(pagina.locator("#aviso-sessao")).to_be_visible(timeout=6000)
        self.assertEqual(len(pedidos), 3)
        for intervalo in (2500, 30000, 30000):
            with pagina.expect_event("requestfailed", predicate=lambda r: r.url.endswith("/api/aba")):
                pagina.clock.fast_forward(intervalo)
            pagina.wait_for_timeout(100)
        pagina.clock.fast_forward(60000)
        self.assertEqual(len(pedidos), 6)
        pagina.unroute("**/api/aba")
        with pagina.expect_response("**/api/aba"):
            pagina.click("#abrir-exemplo")
        expect(pagina.locator("#aviso-sessao")).not_to_be_visible()

    def test_residuo_numerico_nao_afirma_raiz_exata(self):
        pagina = self.pagina
        pagina.goto(self.url)
        for campo, valor in [("funcao", "x-1/3"), ("a", "0"), ("b", "2/3")]:
            pagina.fill("#" + campo, valor)
        pagina.click("#calcular")
        pagina.click("#calculo-final")
        expect(pagina.locator("#output-status")).to_have_text("Resíduo numérico zero")
        expect(pagina.locator("#result-parada")).to_contain_text("precisão do computador")
        self.assertNotIn("raiz exata", pagina.locator("#resultado").inner_text().lower())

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
