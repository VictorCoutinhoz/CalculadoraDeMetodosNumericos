import json
import unittest
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import sleep

from interface import criar_servidor


class TesteApiLocal(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)
        self.servidor = criar_servidor(0, self.pasta / "catalogo.sqlite3")
        self.addCleanup(self.servidor.server_close)
        self.porta = self.servidor.server_port
        thread = Thread(target=self.servidor.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.servidor.shutdown)

    def requisitar(self, metodo, rota, *, cabecalhos=None, dados=None, cabecalhos_esperados=()):
        conexao = HTTPConnection("127.0.0.1", self.porta, timeout=5)
        try:
            headers = {"Content-Type": "application/json", **(cabecalhos or {})}
            corpo = None if dados is None else json.dumps(dados)
            conexao.request(metodo, rota, body=corpo, headers=headers)
            resposta = conexao.getresponse()
            resposta.read()
            self.assertIsNone(resposta.getheader("Access-Control-Allow-Origin"))
            for nome, valor in cabecalhos_esperados:
                self.assertEqual(resposta.getheader(nome), valor)
            return resposta.status
        finally:
            conexao.close()

    def autorizacao(self):
        self.assertTrue(getattr(self.servidor, "token_sessao", None))
        return {"Authorization": f"Bearer {self.servidor.token_sessao}"}

    def test_api_exige_token_em_todos_os_metodos(self):
        rotas = [("GET", "/api/exercicios", None),
                 ("POST", "/api/derivar", {"funcao": "x^2"}),
                 ("PATCH", "/api/exercicios/teste", {"observacao": "Revisão"})]
        for metodo, rota, dados in rotas:
            for cabecalhos in ({}, {"Authorization": "Bearer sessao-de-teste-incorreta"}):
                with self.subTest(metodo=metodo, tem_token=bool(cabecalhos)):
                    self.assertEqual(self.requisitar(metodo, rota, cabecalhos=cabecalhos, dados=dados), 401)

    def test_token_correto_aceita_host_local_e_origem_opcional(self):
        cabecalhos = {**self.autorizacao(), "Host": f"127.0.0.1:{self.porta}"}
        self.assertEqual(self.requisitar("GET", "/api/exercicios", cabecalhos=cabecalhos), 200)
        cabecalhos["Origin"] = f"http://127.0.0.1:{self.porta}"
        self.assertEqual(self.requisitar("POST", "/api/derivar", cabecalhos=cabecalhos,
                                         dados={"funcao": "x^2"}), 200)

    def test_api_entrega_rejeicao_quando_o_corpo_chega_depois_dos_cabecalhos(self):
        corpo = b'{"funcao":"x^2"}'

        def enviar_corpo():
            sleep(0.05)
            yield corpo

        conexao = HTTPConnection("127.0.0.1", self.porta, timeout=5)
        try:
            conexao.request("POST", "/api/derivar", body=enviar_corpo(), headers={
                "Content-Type": "application/json",
                "Content-Length": str(len(corpo)),
            })
            resposta = conexao.getresponse()
            self.assertEqual(resposta.status, 401)
            self.assertIn("erro", json.load(resposta))
        finally:
            conexao.close()

    def test_api_rejeita_host_ou_origem_de_outro_endereco(self):
        for extras in ({"Host": f"localhost:{self.porta}"},
                       {"Host": "127.0.0.1:0"},
                       {"Origin": "https://exemplo.invalid"},
                       {"Origin": "null"}):
            with self.subTest(extras=extras):
                cabecalhos = {**self.autorizacao(), **extras}
                self.assertEqual(self.requisitar("GET", "/api/exercicios", cabecalhos=cabecalhos), 403)

    def test_interface_e_acervo_estatico_abrem_sem_token(self):
        for rota in ("/", "/app.js", "/exercicios.json"):
            with self.subTest(rota=rota):
                self.assertEqual(self.requisitar("GET", rota), 200)

    def test_interface_impede_embutimento_e_omite_referenciador(self):
        protecoes = (
            ("Content-Security-Policy", "frame-ancestors 'none'"),
            ("Referrer-Policy", "no-referrer"),
        )
        self.assertEqual(self.requisitar("GET", "/", cabecalhos_esperados=protecoes), 200)

    def test_api_recusa_json_sem_campos(self):
        self.assertEqual(self.requisitar("POST", "/api/calcular", cabecalhos=self.autorizacao(), dados=[]), 400)

    def test_cada_servidor_tem_sua_propria_sessao(self):
        self.autorizacao()
        with criar_servidor(0, self.pasta / "segundo.sqlite3") as outro:
            self.assertNotEqual(self.servidor.token_sessao, outro.token_sessao)
