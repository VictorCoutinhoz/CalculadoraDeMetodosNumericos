"""Regressões da edição de exercícios pessoais em um catálogo compartilhado."""

import json
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Thread

from interface import criar_servidor


FICHA = {
    "nome": "Raiz de dois",
    "metodo": "newton",
    "configuracao": {"funcao": "x^2-2", "p0": "1"},
    "enunciado_latex": "Use Newton com $p_0=1$.",
}


def requisicao(servidor, verbo, identificador=None, **campos):
    rota = "/api/exercicios" + (f"/{identificador}" if identificador else "")
    cabecalhos = {"Authorization": f"Bearer {servidor.token_sessao}", "Content-Type": "application/json"}
    corpo = None if verbo == "GET" else json.dumps(campos)
    with closing(HTTPConnection(servidor.host_local, timeout=10)) as cliente:
        cliente.request(verbo, rota, corpo, cabecalhos)
        resposta = cliente.getresponse()
        return resposta.status, json.load(resposta)


class TestRevisoes(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.banco = Path(pasta.name) / "catalogo.sqlite3"
        self.servidor = self.abrir_servidor()

    def abrir_servidor(self):
        servidor = criar_servidor(0, self.banco)
        thread = Thread(target=servidor.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        self.addCleanup(servidor.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(servidor.shutdown)
        return servidor

    def enviar(self, verbo, esperado, identificador=None, **campos):
        status, resposta = requisicao(self.servidor, verbo, identificador, **campos)
        self.assertEqual(status, esperado, resposta)
        return resposta

    def listar(self):
        return {item["id"]: item for item in self.enviar("GET", 200)["exercicios"]}

    def test_edicao_e_exclusao_desatualizadas_preservam_a_ultima_gravacao(self):
        ficha = self.enviar("POST", 201, **FICHA)
        chave = ficha["id"]
        self.assertIs(type(ficha["revisao"]), int)
        self.assertEqual(ficha["revisao"], 1)
        atual = self.enviar("PATCH", 200, chave, revisao=1, nome="Título atualizado")
        self.assertEqual(atual["revisao"], 2)
        self.assertEqual(atual["nome"], "Título atualizado")
        self.enviar("PATCH", 409, chave, revisao=1, nome="Título antigo")
        self.enviar("DELETE", 409, chave, revisao=1)
        self.assertEqual(self.listar()[chave], atual)
        self.enviar("DELETE", 200, chave, revisao=2)
        self.assertNotIn(chave, self.listar())

    def test_revisao_invalida_ou_edicao_recusada_nao_altera_a_ficha(self):
        self.enviar("POST", 400, **FICHA, revisao=7)
        self.enviar("POST", 400, **FICHA, enunciado_pendente=True)
        ficha = self.enviar("POST", 201, **FICHA)
        chave = ficha["id"]
        self.enviar("PATCH", 400, chave, nome="Outro")
        self.enviar("DELETE", 400, chave)
        for revisao in (None, True, "1", 1.0, 0, -1):
            with self.subTest(revisao=revisao):
                self.enviar("PATCH", 400, chave, nome="Outro", revisao=revisao)
                self.enviar("DELETE", 400, chave, revisao=revisao)
        self.enviar("PATCH", 400, chave, revisao=1)
        self.enviar("PATCH", 400, chave, revisao=1, nome=" ")
        self.enviar("PATCH", 400, chave, revisao=1, nome="Outro", enunciado_pendente=True)
        self.enviar("DELETE", 400, chave, revisao=1, nome="Outro")
        self.assertEqual(self.listar()[chave], ficha)

    def test_revisao_nao_permite_alterar_o_acervo(self):
        chave, ficha = next(iter(self.listar().items()))
        self.assertNotIn("revisao", ficha)
        self.enviar("PATCH", 403, chave, revisao=1, nome="Outro")
        self.enviar("DELETE", 403, chave, revisao=1)
        self.assertEqual(self.listar()[chave], ficha)

    def test_mudanca_de_parametro_exige_reescrever_o_enunciado(self):
        ficha = self.enviar("POST", 201, **FICHA)
        chave = ficha["id"]
        self.assertIs(ficha.get("enunciado_pendente", False), False)
        novos = ficha["configuracao"] | {"p0": "2"}
        alterada = self.enviar("PATCH", 200, chave, revisao=1, configuracao=novos)
        self.assertIs(alterada["enunciado_pendente"], True)
        self.assertEqual(alterada["enunciado_latex"], FICHA["enunciado_latex"])
        self.enviar("PATCH", 200, chave, revisao=2, observacao="Rever depois")
        self.assertIs(self.listar()[chave]["enunciado_pendente"], True)
        mesmo_texto = " " + FICHA["enunciado_latex"] + " "
        repetida = self.enviar("PATCH", 200, chave, revisao=3, enunciado_latex=mesmo_texto)
        self.assertIs(repetida["enunciado_pendente"], True)
        self.enviar("PATCH", 200, chave, revisao=4, enunciado_latex="Use Newton com $p_0=2$.")
        self.assertIs(self.listar()[chave].get("enunciado_pendente", False), False)

    def test_sem_enunciado_nao_ha_pendencia_mesmo_em_fichas_antigas(self):
        ficha = self.enviar("POST", 201, **(FICHA | {"enunciado_latex": ""}))
        novos = ficha["configuracao"] | {"p0": "2"}
        atual = self.enviar("PATCH", 200, ficha["id"], revisao=1, configuracao=novos)
        self.assertFalse(atual["enunciado_pendente"])

        antiga = atual | {"enunciado_pendente": True}
        with closing(sqlite3.connect(self.banco)) as conexao, conexao:
            conexao.execute("UPDATE exercicios SET dados = ? WHERE id = ?", (json.dumps(antiga), ficha["id"]))
        self.assertFalse(self.listar()[ficha["id"]]["enunciado_pendente"])

    def test_copia_conserva_pendencia_ate_reescrever_ou_apagar_o_texto(self):
        chave = self.enviar("POST", 201, **FICHA)["id"]
        novos = FICHA["configuracao"] | {"p0": "2"}
        original = self.enviar("PATCH", 200, chave, revisao=1, configuracao=novos)
        dados = FICHA | {"configuracao": novos, "copia_de": {"id": chave, "revisao": 2}}
        copia = self.enviar("POST", 201, **dados)
        self.assertTrue(copia["enunciado_pendente"])
        self.assertEqual(copia["revisao"], 1)
        self.assertNotIn("copia_de", copia)
        self.assertNotEqual(copia["id"], chave)
        vazia = self.enviar("PATCH", 200, copia["id"], revisao=1, enunciado_latex="  ")
        self.assertFalse(vazia["enunciado_pendente"])
        editada = self.enviar("POST", 201, **(dados | {"enunciado_latex": "Comece em 2."}))
        self.assertFalse(editada["enunciado_pendente"])
        self.assertEqual(self.listar()[chave], original)
        self.enviar("POST", 409, **(dados | {"copia_de": {"id": chave, "revisao": 1}}))
        self.enviar("POST", 400, **(dados | {"copia_de": {"id": chave}}))

    def test_copia_de_ficha_excluida_so_recupera_o_rascunho_quando_solicitado(self):
        chave = self.enviar("POST", 201, **FICHA)["id"]
        origem = {"id": chave, "revisao": 1}
        recuperar = origem | {"se_excluida": "salvar"}
        atual = self.enviar("PATCH", 200, chave, revisao=1, configuracao=FICHA["configuracao"] | {"p0": "2"})
        self.enviar("POST", 409, **FICHA, copia_de=recuperar)
        copia = self.enviar("POST", 201, **FICHA, copia_de=recuperar | {"revisao": 2})
        self.assertTrue(copia["enunciado_pendente"])
        self.assertNotIn("origem_excluida", copia)
        self.enviar("DELETE", 200, chave, revisao=atual["revisao"])
        self.enviar("PATCH", 404, chave, revisao=2, nome="Outro")
        self.enviar("POST", 404, **FICHA, copia_de=origem)
        self.enviar("POST", 400, **FICHA, copia_de=origem | {"se_excluida": True})

        for acao, texto, pendente in [
            ("salvar", "Texto revisado", False),
            ("salvar_com_aviso", FICHA["enunciado_latex"], True),
            ("salvar_com_aviso", "  ", False),
        ]:
            with self.subTest(acao=acao, texto=texto):
                dados = FICHA | {"enunciado_latex": texto, "copia_de": origem | {"se_excluida": acao}}
                nova = self.enviar("POST", 201, **dados)
                self.assertTrue(nova.pop("origem_excluida"))
                self.assertIs(nova["enunciado_pendente"], pendente)
                self.assertEqual(nova["revisao"], 1)
                self.assertNotIn("copia_de", nova)
                fichas = self.listar()
                self.assertNotIn(chave, fichas)
                self.assertEqual(fichas[nova["id"]], nova)

    def test_reenviar_parametros_ou_atualizar_o_texto_junto_nao_gera_pendencia(self):
        chave = self.enviar("POST", 201, **FICHA)["id"]
        mesma = self.enviar("PATCH", 200, chave, revisao=1, configuracao=FICHA["configuracao"])
        self.assertIs(mesma.get("enunciado_pendente", False), False)
        atual = self.enviar("PATCH", 200, chave, revisao=2, configuracao=FICHA["configuracao"] | {"p0": "2"},
                           enunciado_latex="Use Newton com $p_0=2$.")
        self.assertIs(atual.get("enunciado_pendente", False), False)

    def test_duas_instancias_disputam_a_mesma_revisao(self):
        chave = self.enviar("POST", 201, **FICHA)["id"]
        outra = self.abrir_servidor()
        inicio = Barrier(2, timeout=5)

        def editar(servidor, nome):
            inicio.wait()
            return requisicao(servidor, "PATCH", chave, revisao=1, nome=nome)

        with ThreadPoolExecutor(max_workers=2) as executor:
            resultados = list(executor.map(editar, [self.servidor, outra], ["Primeira", "Segunda"]))
        self.assertCountEqual([status for status, _ in resultados], [200, 409])
        vencedora = dict(resultados)[200]
        self.assertEqual(vencedora["revisao"], 2)
        self.assertEqual(self.listar()[chave], vencedora)

    def test_fichas_anteriores_e_importadas_comecam_na_primeira_revisao(self):
        antiga = FICHA | {"id": "antiga", "origem": {"tipo": "pessoal"}}
        with closing(sqlite3.connect(self.banco)) as conexao, conexao:
            conexao.execute("INSERT INTO exercicios (id, dados) VALUES (?, ?)", ("antiga", json.dumps(antiga)))
        legado = {"id": "legado", "nome": "Importada", "metodo": "newton", "tipo": "exercicio",
                  **FICHA["configuracao"]}
        arquivo = self.banco.with_suffix(".json")
        arquivo.write_text(json.dumps({"exercicios": [legado]}), encoding="utf-8")
        self.assertEqual(self.servidor.catalogo.importar_legado(arquivo), 1)
        fichas = self.listar()
        for chave in ("antiga", "legado"):
            with self.subTest(chave=chave):
                self.assertEqual(fichas[chave]["revisao"], 1)
                atual = self.enviar("PATCH", 200, chave, revisao=1, observacao="Revisada")
                self.assertEqual(atual["revisao"], 2)
                self.assertEqual(atual["configuracao"], FICHA["configuracao"])
