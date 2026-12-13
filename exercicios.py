"""Catálogo inicial e exercícios pessoais da calculadora."""

import json
import os
import re
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from stat import S_ISREG
from uuid import uuid4

from calculadora import INICIOS_ADAMS, METODOS, _inicio_adams, validar_entrada


ACERVO = Path(__file__).resolve().parent / "dados" / "catalogo.json"
LEGADO = ACERVO.parent.parent / "meus_exercicios.json"
MAX_BYTES_LEGADO = 64 * 1024 * 1024
MAX_ITENS_LEGADO = 500
TEXTOS = {"nome": 160, "enunciado_latex": 16000, "como_usar": 4000, "observacao": 4000,
          "referencia": 160}
CAMPOS_NUMERICOS = {"a", "b", "p0", "h", "alfa", "iniciais", "iteracoes", "tolerancia", "limite"}
CAMPOS_LEGADOS = CAMPOS_NUMERICOS | {"funcao", "criterio", "exata", "inicio"}
CAMPOS_CONFIGURACAO = CAMPOS_LEGADOS | {"formato_funcao"}
CAMPOS_REGISTRO = TEXTOS.keys() | {"metodo", "configuracao", "categoria"}
METODOS_RAIZ = ("bissecao", "newton")
REVISAO_INICIAL = {"revisao": 1, "enunciado_pendente": False}


class ConflitoRevisao(Exception):
    pass


def caminho_padrao():
    if os.name == "nt":
        pasta_local = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        pasta_local = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return pasta_local / "MetodosNumericos" / "exercicios.sqlite3"


def _serializar(dados):
    return json.dumps(dados, ensure_ascii=False, allow_nan=False)


def _ler_registro(dados):
    registro = json.loads(dados)
    if registro["origem"]["tipo"] == "pessoal":
        # Fichas dos bancos v1 e v2 podem ainda não ter os campos de revisão.
        registro = REVISAO_INICIAL | registro
        if not registro.get("enunciado_latex", "").strip():
            registro["enunciado_pendente"] = False
    return registro


def _enunciado_pendente(anterior, registro):
    enunciado = registro.get("enunciado_latex", "").strip()
    if not enunciado or enunciado != anterior.get("enunciado_latex", "").strip():
        return False
    return (anterior["enunciado_pendente"]
            or registro["metodo"] != anterior["metodo"]
            or registro["configuracao"] != anterior["configuracao"])


@contextmanager
def _conectar(caminho):
    with closing(sqlite3.connect(caminho)) as conexao:
        conexao.execute("PRAGMA trusted_schema = OFF")
        if hasattr(conexao, "setconfig") and hasattr(sqlite3, "SQLITE_DBCONFIG_DEFENSIVE"):
            conexao.setconfig(sqlite3.SQLITE_DBCONFIG_DEFENSIVE, True)
        if hasattr(conexao, "enable_load_extension"):
            conexao.enable_load_extension(False)
        if hasattr(conexao, "setlimit"):
            # O limite por registro comporta o JSON de exercícios com campos extensos.
            conexao.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)
            conexao.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 100_000)
            conexao.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
        yield conexao


class Catalogo:
    def __init__(self, caminho):
        self.caminho = Path(caminho).expanduser().resolve()
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        with _conectar(self.caminho) as conexao, conexao:
            # Outra instância pode ter iniciado a importação deste mesmo banco.
            conexao.execute("BEGIN IMMEDIATE")
            versao, = conexao.execute("PRAGMA user_version").fetchone()
            if versao == 2:
                return
            if versao not in (0, 1):
                raise ValueError("O catálogo pertence a uma versão mais recente da calculadora.")

            inicial = json.loads(ACERVO.read_text(encoding="utf-8"))
            if versao == 0:
                conexao.execute("CREATE TABLE catalogo (fonte TEXT NOT NULL)")
                conexao.execute("CREATE TABLE exercicios (id TEXT PRIMARY KEY NOT NULL, dados TEXT NOT NULL)")
                conexao.execute("INSERT INTO catalogo (fonte) VALUES (?)", (_serializar(inicial["fonte"]),))
                for metodo, itens in inicial["exercicios"].items():
                    conexao.executemany(
                        "INSERT INTO exercicios (id, dados) VALUES (?, ?)",
                        [(item["id"], _serializar(item | {"metodo": metodo})) for item in itens],
                    )
            else:
                _atualizar_acervo_adams(conexao, inicial["exercicios"]["adams"])

            # O histórico continua no banco depois que um exercício importado é excluído.
            conexao.execute("CREATE TABLE importados (id TEXT PRIMARY KEY NOT NULL)")
            conexao.execute("PRAGMA user_version = 2")

    def listar(self):
        with _conectar(self.caminho) as conexao:
            fonte, = conexao.execute("SELECT fonte FROM catalogo").fetchone()
            registros = conexao.execute("SELECT dados FROM exercicios ORDER BY rowid")
            return {"fonte": json.loads(fonte), "exercicios": [_ler_registro(dados) for dados, in registros]}

    def adicionar(self, dados):
        origem = None
        if isinstance(dados, dict) and "copia_de" in dados:
            dados = dados.copy()
            revisao, origem = _separar_revisao(dados.pop("copia_de"))
            se_excluida = origem.pop("se_excluida", "recusar")
            if se_excluida not in ("recusar", "salvar", "salvar_com_aviso"):
                raise ValueError("Ação inválida para a cópia de uma ficha excluída.")
            if origem.keys() != {"id"} or not isinstance(origem["id"], str) or not origem["id"]:
                raise ValueError("Informe o identificador da ficha a copiar.")
        _validar_campos(dados)
        registro = _validar_registro({
            "enunciado_latex": "", "como_usar": "", "observacao": None,
            **dados, "id": "pessoal-" + uuid4().hex, "origem": {"tipo": "pessoal"}, **REVISAO_INICIAL,
        })
        origem_excluida = False
        with _conectar(self.caminho) as conexao, conexao:
            if origem is not None:
                conexao.execute("BEGIN IMMEDIATE")
                original = _exercicio_pessoal(
                    conexao, origem["id"], revisao, permitir_ausente=se_excluida != "recusar",
                )
                if original is None:
                    origem_excluida = True
                    registro["enunciado_pendente"] = (
                        se_excluida == "salvar_com_aviso" and bool(registro["enunciado_latex"].strip())
                    )
                else:
                    registro["enunciado_pendente"] = _enunciado_pendente(original, registro)
            conexao.execute("INSERT INTO exercicios (id, dados) VALUES (?, ?)",
                            (registro["id"], _serializar(registro)))
        if origem_excluida:
            return registro | {"origem_excluida": True}
        return registro

    def editar(self, identificador, dados):
        revisao, dados = _separar_revisao(dados)
        _validar_campos(dados)
        with _conectar(self.caminho) as conexao, conexao:
            conexao.execute("BEGIN IMMEDIATE")
            anterior = _exercicio_pessoal(conexao, identificador, revisao)
            registro = _validar_registro(anterior | dados,
                                         conferir_configuracao=bool(dados.keys() & {"metodo", "configuracao"}))
            registro["revisao"] = anterior["revisao"] + 1
            registro["enunciado_pendente"] = _enunciado_pendente(anterior, registro)
            conexao.execute("UPDATE exercicios SET dados = ? WHERE id = ?",
                            (_serializar(registro), identificador))
        return registro

    def excluir(self, identificador, dados):
        revisao, dados = _separar_revisao(dados)
        if dados:
            raise ValueError("Envie apenas a revisão da ficha para excluir.")
        with _conectar(self.caminho) as conexao, conexao:
            conexao.execute("BEGIN IMMEDIATE")
            _exercicio_pessoal(conexao, identificador, revisao, excluir=True)
            conexao.execute("DELETE FROM exercicios WHERE id = ?", (identificador,))
        return {"excluido": identificador}

    def importar_legado(self, caminho):
        registros = _ler_legado(caminho)
        inseridos = 0
        with _conectar(self.caminho) as conexao, conexao:
            conexao.execute("BEGIN IMMEDIATE")
            for identificador, dados in registros.items():
                cursor = conexao.execute("INSERT INTO importados (id) VALUES (?) ON CONFLICT(id) DO NOTHING",
                                         (identificador,))
                if cursor.rowcount:
                    conexao.execute("INSERT INTO exercicios (id, dados) VALUES (?, ?)", (identificador, dados))
                    inseridos += 1
        return inseridos


def _atualizar_acervo_adams(conexao, itens):
    for item in itens:
        inicio = item["configuracao"].get("inicio")
        if inicio is None:
            continue
        linha = conexao.execute("SELECT dados FROM exercicios WHERE id = ?", (item["id"],)).fetchone()
        if linha is None:
            continue
        registro = json.loads(linha[0])
        if registro["metodo"] == "adams" and registro["origem"]["tipo"] != "pessoal":
            configuracao = registro["configuracao"]
            if "inicio" not in configuracao:
                configuracao["inicio"] = inicio
                conexao.execute("UPDATE exercicios SET dados = ? WHERE id = ?",
                                (_serializar(registro), item["id"]))


def _separar_revisao(dados):
    if not isinstance(dados, dict) or type(dados.get("revisao")) is not int or dados["revisao"] < 1:
        raise ValueError("Informe a revisão da ficha como um inteiro positivo.")
    campos = dados.copy()
    return campos.pop("revisao"), campos


def _exercicio_pessoal(conexao, identificador, revisao, *, excluir=False, permitir_ausente=False):
    linha = conexao.execute("SELECT dados FROM exercicios WHERE id = ?", (identificador,)).fetchone()
    if linha is None:
        if permitir_ausente:
            return None
        raise LookupError("Exercício não encontrado.")
    registro = _ler_registro(linha[0])
    if registro["origem"]["tipo"] != "pessoal":
        if excluir:
            raise PermissionError("Apenas exercícios pessoais podem ser excluídos.")
        raise PermissionError("Salve uma cópia pessoal para editar um exercício do acervo.")
    if registro["revisao"] != revisao:
        acao = "excluir" if excluir else "salvar"
        raise ConflitoRevisao(f"Esta ficha foi alterada em outra aba. Recarregue antes de {acao}.")
    return registro


def _objeto_legado(pares):
    dados = dict(pares)
    if len(dados) != len(pares):
        raise ValueError("O arquivo tem campos repetidos.")
    return dados


def _ler_legado(caminho):
    caminho = Path(caminho).expanduser()
    estado = caminho.stat()
    if not S_ISREG(estado.st_mode):
        raise ValueError("Informe um arquivo JSON de exercícios.")
    erro_limite = f"O arquivo excede o limite de {MAX_BYTES_LEGADO // (1024 * 1024)} MB."
    if estado.st_size > MAX_BYTES_LEGADO:
        raise ValueError(erro_limite)
    with caminho.open("rb") as arquivo:
        conteudo = arquivo.read(MAX_BYTES_LEGADO + 1)
    if len(conteudo) > MAX_BYTES_LEGADO:
        raise ValueError(erro_limite)
    try:
        documento = json.loads(conteudo.decode("utf-8-sig"), object_pairs_hook=_objeto_legado)
    except (ValueError, RecursionError) as erro:
        raise ValueError("O conteúdo não é um JSON válido de exercícios.") from erro
    if not isinstance(documento, dict) or not isinstance(documento.get("exercicios"), list):
        raise ValueError("O arquivo deve conter uma lista no campo exercicios.")
    if len(documento["exercicios"]) > MAX_ITENS_LEGADO:
        raise ValueError(f"O arquivo excede o limite de {MAX_ITENS_LEGADO} exercícios.")
    registros = {}
    for posicao, item in enumerate(documento["exercicios"], start=1):
        try:
            registro = _converter_legado(item)
            identificador = registro["id"]
            if identificador in registros:
                raise ValueError("O identificador está repetido no arquivo.")
            dados = _serializar(registro)
            dados.encode("utf-8")
        except UnicodeError as erro:
            raise ValueError(f"Exercício {posicao} com texto Unicode inválido.") from erro
        except ValueError as erro:
            raise ValueError(f"Exercício {posicao} inválido. {erro}") from erro
        registros[identificador] = dados
    return registros


def _converter_legado(item):
    if not isinstance(item, dict) or item.keys() - (CAMPOS_LEGADOS | {"id", "nome", "metodo", "tipo",
                                                                    "referencia", "nota"}):
        raise ValueError("O registro tem um formato desconhecido.")
    identificador = item.get("id")
    if not isinstance(identificador, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", identificador):
        raise ValueError("Informe um identificador de exercício válido.")
    configuracao = {campo: valor for campo, valor in item.items() if campo in CAMPOS_LEGADOS}
    if any(not isinstance(valor, str) or len(valor) > 2000 for valor in configuracao.values()):
        raise ValueError("Os campos do formulário devem conter texto de até 2000 caracteres.")
    registro = {"id": identificador, "nome": item.get("nome"), "metodo": item.get("metodo"),
                "categoria": item.get("tipo"), "origem": {"tipo": "pessoal"},
                "enunciado_latex": "", "como_usar": "", "observacao": item.get("nota"),
                "configuracao": configuracao, **REVISAO_INICIAL}
    if "referencia" in item:
        registro["referencia"] = item["referencia"]
    # Arquivos antigos podem conter fórmulas que a versão atual só verifica no cálculo.
    _validar_registro(registro, conferir_configuracao=False)
    _validar_preenchimento(registro["metodo"], configuracao)
    _validar_inicio(registro["metodo"], configuracao)
    return registro


def _validar_campos(dados):
    if not isinstance(dados, dict) or not dados:
        raise ValueError("Envie os campos do exercício.")
    if dados.keys() - CAMPOS_REGISTRO:
        raise ValueError("Há campos não reconhecidos no exercício.")


def _validar_registro(registro, *, conferir_configuracao=True):
    metodo = registro.get("metodo")
    if not isinstance(metodo, str) or metodo not in METODOS:
        raise ValueError("Selecione um método válido.")
    nome = registro.get("nome")
    if not isinstance(nome, str) or not nome.strip():
        raise ValueError("Informe o título do exercício.")
    for campo, limite in TEXTOS.items():
        if campo not in registro:
            continue
        texto = registro[campo]
        if campo == "observacao" and texto is None:
            continue
        if not isinstance(texto, str) or len(texto) > limite:
            raise ValueError(f"O campo {campo} deve conter texto de até {limite} caracteres.")
    if "categoria" in registro and registro["categoria"] not in ("exercicio", "exemplo"):
        raise ValueError("Escolha se é um exercício ou um exemplo.")
    registro["nome"] = nome.strip()
    if conferir_configuracao:
        registro["configuracao"] = _validar_configuracao(metodo, registro.get("configuracao"))
    return registro


def _validar_configuracao(metodo, configuracao):
    if not isinstance(configuracao, dict):
        raise ValueError("Informe a configuração da calculadora.")
    configuracao = configuracao.copy()
    configuracao.pop("funcao_normalizada", None)
    if configuracao.keys() - CAMPOS_CONFIGURACAO:
        raise ValueError("Há campos não reconhecidos na configuração da calculadora.")
    for campo in configuracao.keys() - {"exata"}:
        texto = configuracao[campo]
        if campo in CAMPOS_NUMERICOS and type(texto) in (int, float):
            continue
        if not isinstance(texto, str) or len(texto) > 2000:
            raise ValueError(f"O campo {campo} deve conter texto de até 2000 caracteres.")

    _validar_preenchimento(metodo, configuracao)
    _validar_inicio(metodo, configuracao)
    if metodo in METODOS_RAIZ and configuracao.get("exata") not in (None, ""):
        raise ValueError("A solução exata y(t) se aplica a equações diferenciais.")
    expressao = validar_entrada(configuracao | {"metodo": metodo})
    if configuracao.get("formato_funcao") == "latex":
        configuracao["funcao_normalizada"] = expressao
    return configuracao


def _validar_preenchimento(metodo, configuracao):
    obrigatorios = {"funcao", "p0"} if metodo == "newton" else {"funcao", "a", "b"}
    if metodo not in METODOS_RAIZ:
        obrigatorios.update(("h", "alfa"))
    for campo in sorted(obrigatorios):
        if not str(configuracao.get(campo, "")).strip():
            raise ValueError(f"Preencha o campo {campo}.")

    if configuracao.get("criterio", "tolerancia") not in ("iteracoes", "tolerancia"):
        raise ValueError("Selecione um critério de parada válido.")


def _validar_inicio(metodo, configuracao):
    if "inicio" in configuracao and (metodo != "adams" or configuracao["inicio"] not in INICIOS_ADAMS):
        raise ValueError("Escolha como obter os três valores iniciais do método de Adams-Bashforth.")
    if metodo != "adams":
        return None
    inicio = _inicio_adams(configuracao)
    if inicio == "informar" and not str(configuracao.get("iniciais", "")).strip():
        raise ValueError("Informe os três valores iniciais.")
    if inicio == "exata":
        exata = configuracao.get("exata")
        if not isinstance(exata, str) or not exata.strip():
            raise ValueError("Informe a solução exata y(t) para obter os valores iniciais.")
