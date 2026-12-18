import json
import os
import sqlite3
import unittest
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from inspect import signature
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

from exercicios import Catalogo
from interface import criar_servidor


@contextmanager
def iniciar_servidor(**opcoes):
    with criar_servidor(0, **opcoes) as servidor:
        thread = Thread(target=servidor.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{servidor.server_port}", servidor.token_sessao
        finally:
            servidor.shutdown()
            thread.join()


def requisitar(sessao, rota="/api/exercicios", *, verbo="GET", dados=None):
    url, token = sessao
    corpo = None if dados is None else json.dumps(dados).encode("utf-8")
    cabecalhos = {"Content-Type": "application/json"}
    if rota.startswith("/api/"):
        cabecalhos["Authorization"] = f"Bearer {token}"
    requisicao = Request(url + rota, corpo, cabecalhos, method=verbo)
    try:
        resposta = urlopen(requisicao, timeout=5)
    except HTTPError as erro:
        resposta = erro
    with resposta:
        return resposta.status, json.load(resposta)


class TesteCatalogo(unittest.TestCase):
    def setUp(self):
        temporaria = TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        pasta = Path(temporaria.name)
        self.banco_padrao = pasta / "MetodosNumericos" / "exercicios.sqlite3"
        self.banco = pasta / "catálogo de teste" / "exercicios.sqlite3"
        ambiente = patch.dict(os.environ, {"LOCALAPPDATA": str(pasta), "XDG_DATA_HOME": str(pasta)})
        ambiente.start()
        self.addCleanup(ambiente.stop)
        self.exercicio = {
            "metodo": "bissecao",
            "nome": "Questão do João",
            "configuracao": {"funcao": "x-1", "a": "0", "b": "2"},
            "enunciado_latex": "Calcule $x$ em $x-1=0$.",
        }

    def test_aplica_protecoes_em_todas_as_conexoes_do_catalogo(self):
        conectar = sqlite3.connect
        conexoes = []
        teste = self

        class ConexaoObservada(sqlite3.Connection):
            def close(self):
                try:
                    conexoes.append(self.execute("PRAGMA trusted_schema").fetchone())
                    if hasattr(self, "getconfig"):
                        if hasattr(sqlite3, "SQLITE_DBCONFIG_DEFENSIVE"):
                            teste.assertTrue(self.getconfig(sqlite3.SQLITE_DBCONFIG_DEFENSIVE))
                        if hasattr(sqlite3, "SQLITE_DBCONFIG_ENABLE_LOAD_EXTENSION"):
                            teste.assertFalse(self.getconfig(sqlite3.SQLITE_DBCONFIG_ENABLE_LOAD_EXTENSION))
                    if hasattr(self, "getlimit"):
                        teste.assertEqual(self.getlimit(sqlite3.SQLITE_LIMIT_ATTACHED), 0)
                        teste.assertLessEqual(self.getlimit(sqlite3.SQLITE_LIMIT_LENGTH), 1_000_000)
                        teste.assertLessEqual(self.getlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH), 100_000)
                finally:
                    super().close()

        with patch.object(sqlite3, "connect", lambda caminho: conectar(caminho, factory=ConexaoObservada)):
            catalogo = Catalogo(self.banco)
            registro = catalogo.adicionar(self.exercicio)
            catalogo.editar(registro["id"], {"revisao": 1, "nome": "Título revisto"})
            catalogo.listar()
        estado = (0,) if sqlite3.sqlite_version_info >= (3, 31, 0) else None
        self.assertEqual(conexoes, [estado] * 4)

    def test_abre_edita_e_reabre_banco_criado_com_esquema_original(self):
        fonte = {"autor": "Catálogo anterior"}
        registro = self.exercicio | {
            "id": "pessoal-0123456789abcdef0123456789abcdef",
            "origem": {"tipo": "pessoal"},
            "como_usar": "Conferir o intervalo.",
            "observacao": "Anotação anterior.",
        }
        self.banco.parent.mkdir()
        with closing(sqlite3.connect(self.banco)) as conexao, conexao:
            conexao.execute("CREATE TABLE catalogo (fonte TEXT NOT NULL)")
            conexao.execute("CREATE TABLE exercicios (id TEXT PRIMARY KEY NOT NULL, dados TEXT NOT NULL)")
            conexao.execute("INSERT INTO catalogo (fonte) VALUES (?)", (json.dumps(fonte),))
            conexao.execute("INSERT INTO exercicios (id, dados) VALUES (?, ?)",
                            (registro["id"], json.dumps(registro, ensure_ascii=False)))
            conexao.execute("PRAGMA user_version = 1")

        catalogo = Catalogo(self.banco)
        registro.update(revisao=1, enunciado_pendente=False)
        self.assertEqual(catalogo.listar(), {"fonte": fonte, "exercicios": [registro]})
        revisao = {"observacao": "Conferido após reabrir o banco.", "revisao": 1}
        catalogo.editar(registro["id"], revisao)
        self.assertEqual(Catalogo(self.banco).listar(), {"fonte": fonte, "exercicios": [registro | revisao | {"revisao": 2}]})

    def test_atualiza_modos_adams_do_acervo_uma_vez_sem_alterar_pessoais(self):
        configuracao = {"funcao": "1", "a": "0", "b": "1", "h": "0.2", "alfa": "0",
                        "exata": "t", "iniciais": "0,2; 0,4; 0,6"}
        catalogo = Catalogo(self.banco)
        pessoal = catalogo.adicionar(self.exercicio | {"metodo": "adams", "configuracao": configuracao})
        esperado = catalogo.listar()
        adams = [item for item in esperado["exercicios"]
                 if item["metodo"] == "adams" and item["origem"]["tipo"] != "pessoal"]
        self.assertEqual([item["configuracao"]["inicio"] for item in adams],
                         ["exata", "exata", "exata", "informar"])
        with closing(sqlite3.connect(self.banco)) as conexao, conexao:
            conexao.execute("DROP TABLE importados")
            conexao.execute("PRAGMA user_version = 1")
            for item in adams:
                antiga = item["configuracao"].copy()
                antiga.pop("inicio")
                conexao.execute("UPDATE exercicios SET dados = ? WHERE id = ?",
                                (json.dumps(item | {"configuracao": antiga}), item["id"]))

        self.assertEqual(Catalogo(self.banco).listar(), esperado)
        with closing(sqlite3.connect(self.banco)) as conexao:
            self.assertEqual(conexao.execute("PRAGMA user_version").fetchone(), (2,))
        with patch("exercicios.ACERVO", self.banco.parent / "indisponível.json"):
            reaberto = Catalogo(self.banco)
        self.assertEqual(reaberto.listar(), esperado)
        self.assertIn(pessoal, reaberto.listar()["exercicios"])
        self.assertNotIn("inicio", pessoal["configuracao"])

    def test_migra_json_com_original_e_id_estavel_sem_ressuscitar_excluido(self):
        catalogo = Catalogo(self.banco)
        legado = self.banco.parent / "meus_exercicios.json"
        identificador = "0123456789abcdef0123456789abcdef"
        campos = {"funcao": "1", "a": "0", "b": "1", "h": "0.2", "alfa": "0",
                  "inicio": "informar", "iniciais": "0,2; 0,4; 0,6", "exata": "t"}
        item = campos | {"id": identificador, "nome": "Lista de cálculo", "metodo": "adams",
                         "tipo": "exemplo", "referencia": "Notas, p. 5", "nota": "Revisar passos."}
        bruto = json.dumps({"exercicios": [item]}, ensure_ascii=False, indent=2).encode("utf-8")
        legado.write_bytes(bruto)
        with ThreadPoolExecutor(max_workers=2) as executor:
            importacoes = list(executor.map(catalogo.importar_legado, (legado, legado)))
        self.assertEqual(sorted(importacoes), [0, 1])
        pessoal, = [item for item in catalogo.listar()["exercicios"] if item["origem"]["tipo"] == "pessoal"]
        self.assertEqual(pessoal, {"id": identificador, "nome": "Lista de cálculo", "metodo": "adams",
                                  "revisao": 1, "enunciado_pendente": False,
                                  "origem": {"tipo": "pessoal"}, "categoria": "exemplo",
                                  "referencia": "Notas, p. 5", "observacao": "Revisar passos.",
                                  "como_usar": "", "enunciado_latex": "", "configuracao": campos})
        copia = legado.with_name("cópia antiga.json")
        copia.write_bytes(bruto)
        reaberto = Catalogo(self.banco)
        editado = reaberto.editar(identificador, {"observacao": "Alterada depois de migrar.", "revisao": 1})
        self.assertEqual(reaberto.importar_legado(copia), 0)
        self.assertIn(editado, reaberto.listar()["exercicios"])
        self.assertEqual(reaberto.excluir(identificador, {"revisao": 2}), {"excluido": identificador})
        reaberto = Catalogo(self.banco)
        self.assertEqual(reaberto.importar_legado(legado), 0)
        self.assertEqual(reaberto.importar_legado(copia), 0)
        self.assertNotIn(identificador, {item["id"] for item in reaberto.listar()["exercicios"]})
        with self.assertRaises(LookupError):
            reaberto.excluir(identificador, {"revisao": 2})
        self.assertEqual(legado.read_bytes(), bruto)
        self.assertEqual(copia.read_bytes(), bruto)

    def test_json_invalido_preserva_sqlite_e_permite_corrigir_e_reimportar(self):
        catalogo = Catalogo(self.banco)
        pessoal = catalogo.adicionar(self.exercicio)
        esperado = catalogo.listar()
        arquivo = self.banco.parent / "legado.json"
        novo = {"id": "legado-1", "nome": "Lista 1", "tipo": "exercicio", "metodo": "bissecao",
                "funcao": "x-1", "a": "0", "b": "2", "criterio": "iteracoes", "iteracoes": "3"}
        invalido = {"id": "legado-2", "nome": "Nome privado"}
        arquivo.write_text(json.dumps({"exercicios": [novo, invalido]}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Exercício 2 inválido") as falha:
            catalogo.importar_legado(arquivo)
        self.assertNotIn(invalido["nome"], str(falha.exception))
        self.assertEqual(catalogo.listar(), esperado)

        colisao = novo | {"id": pessoal["id"]}
        arquivo.write_text(json.dumps({"exercicios": [novo, colisao]}), encoding="utf-8")
        with self.assertRaises(sqlite3.IntegrityError):
            catalogo.importar_legado(arquivo)
        self.assertEqual(catalogo.listar(), esperado)

        arquivo.write_text(json.dumps({"exercicios": [novo, novo]}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "identificador está repetido"):
            catalogo.importar_legado(arquivo)
        arquivo.write_text(json.dumps({"exercicios": [novo]}), encoding="utf-8")
        with patch("exercicios.MAX_ITENS_LEGADO", 0), self.assertRaisesRegex(ValueError, "limite"):
            catalogo.importar_legado(arquivo)
        with patch("exercicios.MAX_BYTES_LEGADO", 8), self.assertRaisesRegex(ValueError, "limite"):
            catalogo.importar_legado(arquivo)

        self.assertEqual(catalogo.importar_legado(arquivo), 1)
        self.assertEqual(catalogo.listar()["exercicios"][-1]["id"], novo["id"])
        self.assertIn(pessoal, catalogo.listar()["exercicios"])

    def test_valida_metadados_e_cada_modo_adams(self):
        catalogo = Catalogo(self.banco)
        acervo = catalogo.listar()["exercicios"][0]
        with self.assertRaises(PermissionError):
            catalogo.excluir(acervo["id"], {"revisao": 1})
        base = {"funcao": "1", "a": "0", "b": "1", "h": "0.2", "alfa": "0"}
        dados = self.exercicio | {"metodo": "adams", "categoria": "exemplo", "referencia": "p. 13"}
        for extras in ({"inicio": "rk4", "iniciais": "campo antigo não usado"},
                       {"inicio": "informar", "iniciais": "0,2; 0,4; 0,6"},
                       {"inicio": "exata", "exata": "t"},
                       {"iniciais": "0.2, 0.4, 0.6"}):
            with self.subTest(extras=extras):
                registro = catalogo.adicionar(dados | {"configuracao": base | extras})
                self.assertEqual(registro["categoria"], "exemplo")
                self.assertEqual(registro["referencia"], "p. 13")
                self.assertEqual(registro["configuracao"], base | extras)
                campos = {"categoria": "exercicio", "referencia": ""}
                self.assertEqual(catalogo.editar(registro["id"], campos | {"revisao": 1}),
                                 registro | campos | {"revisao": 2})
        for campos in ({"categoria": "invalida"}, {"referencia": False},
                       {"configuracao": base | {"inicio": "invalido"}},
                       {"configuracao": base | {"inicio": "exata"}},
                       {"configuracao": base | {"inicio": "informar", "iniciais": "1; 2"}}):
            with self.subTest(campos=campos), self.assertRaises(ValueError):
                catalogo.adicionar(dados | {"configuracao": base} | campos)

    def test_importa_acervo_e_preserva_identificadores_ao_reiniciar(self):
        with iniciar_servidor() as sessao:
            status, catalogo = requisitar(sessao)
            self.assertEqual(status, 200)
            itens = catalogo["exercicios"]
            self.assertEqual(Counter(item["origem"]["tipo"] for item in itens),
                             {"notas_de_aula": 45, "exemplo_da_calculadora": 3})
            self.assertEqual(catalogo["fonte"]["autor"], "Ranon de Souza Gomes")
            self.assertEqual(itens[0]["origem"]["pagina_impressa"], 12)
            self.assertEqual(itens[0]["origem"]["pagina_no_pdf"], [13])
            self.assertIn(r"$\sqrt{x}-\cos(x)=0$", itens[0]["enunciado_latex"])
            self.assertEqual(len({item["id"] for item in itens}), 48)
        self.assertTrue(self.banco_padrao.is_file())
        with iniciar_servidor() as sessao:
            self.assertEqual(requisitar(sessao), (200, catalogo))

    def test_configuracoes_importadas_reproduzem_resultados_tabelas_e_referencias(self):
        with iniciar_servidor() as sessao:
            status, catalogo = requisitar(sessao)
            self.assertEqual(status, 200)
            status, acervo_legado = requisitar(sessao, "/exercicios.json")
            self.assertEqual(status, 200)
            legados = {(metodo, item["nome"]): item
                       for metodo, itens in acervo_legado.items() for item in itens}
            self.assertEqual(len(legados), 48)
            for registro in catalogo["exercicios"]:
                metodo, nome = registro["metodo"], registro["nome"]
                with self.subTest(metodo=metodo, nome=nome):
                    original = legados.pop((metodo, nome))
                    status, esperado = requisitar(sessao, "/api/calcular", verbo="POST",
                                                  dados=original | {"metodo": metodo})
                    self.assertEqual(status, 200)
                    calculo = registro["configuracao"] | {"metodo": metodo}
                    status, resultado = requisitar(sessao, "/api/calcular", verbo="POST", dados=calculo)
                    self.assertEqual(status, 200)
                    self.assertEqual(resultado, esperado)
                    self.assertEqual(registro["origem"].get("pagina_impressa"), original.get("pagina"))
                    self.assertEqual(registro["observacao"], original.get("nota"))
            self.assertFalse(legados)

    def test_edita_anotacoes_de_exercicio_pessoal_e_reabre_no_banco_injetado(self):
        self.assertIn("banco", signature(criar_servidor).parameters)
        with iniciar_servidor(banco=self.banco) as sessao:
            status, registro = requisitar(sessao, verbo="POST", dados=self.exercicio)
            self.assertEqual(status, 201)
            self.assertEqual(registro["origem"], {"tipo": "pessoal"})
            self.assertEqual(registro["nome"], "Questão do João")
            rota = "/api/exercicios/" + registro["id"]
            status, novo = requisitar(sessao, rota, verbo="PATCH", dados={"observacao": "Revisão feita.", "revisao": 1})
            self.assertEqual(status, 200)
            self.assertEqual(novo, registro | {"observacao": "Revisão feita.", "revisao": 2})
        self.assertTrue(self.banco.is_file())
        pasta_original = Path.cwd()
        os.chdir(self.banco.parent)
        try:
            with iniciar_servidor(banco=self.banco) as sessao:
                status, catalogo = requisitar(sessao)
        finally:
            os.chdir(pasta_original)
        self.assertEqual(status, 200)
        self.assertIn(novo, catalogo["exercicios"])

    def test_bloqueia_edicao_do_acervo(self):
        with iniciar_servidor() as sessao:
            status, catalogo = requisitar(sessao)
            self.assertEqual(status, 200)
            item = catalogo["exercicios"][0]
            rota = "/api/exercicios/" + item["id"]
            status, _ = requisitar(sessao, rota, verbo="PATCH", dados={"nome": "Substituído", "revisao": 1})
            self.assertEqual(status, 403)
            self.assertEqual(requisitar(sessao), (200, catalogo))

    def test_preserva_valores_numericos_aceitos_pela_calculadora(self):
        configuracao = {"funcao": "x-1", "a": 0, "b": 2, "criterio": "iteracoes", "iteracoes": 3}
        with iniciar_servidor() as sessao:
            status, registro = requisitar(sessao, verbo="POST", dados=self.exercicio | {"configuracao": configuracao})
            self.assertEqual(status, 201)
            self.assertEqual(registro["configuracao"], configuracao)

    def test_valida_campos_e_expressao_antes_de_gravar(self):
        with iniciar_servidor() as sessao:
            invalidos = [
                {"metodo": ["bissecao"]},
                {"nome": " "},
                {"nome": "a" * 161},
                {"origem": {"tipo": "notas_de_aula"}},
                {"configuracao": {"funcao": "x +", "a": "0", "b": "2"}},
                {"configuracao": {"funcao": "x-1", "b": "2"}},
                {"configuracao": {"funcao": "x-1", "a": "x", "b": "2"}},
                {"configuracao": {"funcao": "x-1", "a": "0", "b": "2", "desconhecido": "0"}},
            ]
            for campos in invalidos:
                with self.subTest(campos=campos):
                    status, erro = requisitar(sessao, verbo="POST", dados=self.exercicio | campos)
                    self.assertEqual(status, 400)
                    self.assertTrue(erro["erro"])
            status, catalogo = requisitar(sessao)
            self.assertEqual(status, 200)
            self.assertEqual(len(catalogo["exercicios"]), 48)

    def test_salva_funcao_latex_original_e_recalcula_a_forma_normalizada(self):
        latex = r" f(x)=\sqrt{x}-\cos(x) "
        exercicio = self.exercicio | {
            "configuracao": {"funcao": latex, "formato_funcao": "latex",
                             "funcao_normalizada": "0", "a": "0", "b": "1",
                             "criterio": "iteracoes", "iteracoes": "3"},
        }
        with iniciar_servidor() as sessao:
            status, registro = requisitar(sessao, verbo="POST", dados=exercicio)
            self.assertEqual(status, 201)
            self.assertEqual(registro["configuracao"]["funcao"], latex)
            self.assertEqual(registro["configuracao"]["funcao_normalizada"], "sqrt(x)-cos(x)")
            rota = "/api/exercicios/" + registro["id"]
            configuracao = registro["configuracao"] | {"funcao": r"\desconhecido{x}"}
            status, _ = requisitar(sessao, rota, verbo="PATCH", dados={"configuracao": configuracao, "revisao": 1})
            self.assertEqual(status, 400)
            self.assertIn(registro, requisitar(sessao)[1]["exercicios"])
            status, resultado = requisitar(
                sessao, "/api/calcular", verbo="POST",
                dados=registro["configuracao"] | {"metodo": registro["metodo"]},
            )
            self.assertEqual(status, 200)
            self.assertEqual(resultado["resultado"], [0.625])
