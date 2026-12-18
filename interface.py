"""Execute python interface.py para abrir a calculadora no navegador."""
import argparse
import io
import json
import secrets
import sqlite3
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socket import SHUT_WR
from threading import BoundedSemaphore
from time import monotonic
from urllib.parse import urlsplit

from calculadora import calcular, derivar, notacao_adams, notacao_funcao
from exercicios import LEGADO, Catalogo, ConflitoRevisao, caminho_padrao


WEB = Path(__file__).resolve().parent / "web"
ARQUIVOS = {"/": ("index.html", "text/html"),
            "/style.css": ("style.css", "text/css"),
            "/app.js": ("app.js", "text/javascript"),
            "/quadro.js": ("quadro.js", "text/javascript"),
            "/notacao-quadro.js": ("notacao-quadro.js", "text/javascript"),
            "/exercicios.js": ("exercicios.js", "text/javascript"),
            "/latex.js": ("latex.js", "text/javascript"),
            "/exportacao-latex.js": ("exportacao-latex.js", "text/javascript"),
            "/exercicios.json": ("exercicios.json", "application/json"),
            "/favicon.svg": ("favicon.svg", "image/svg+xml")}
OPERACOES = {"/api/calcular": calcular, "/api/derivar": derivar,
             "/api/notacao-adams": notacao_adams, "/api/notacao-funcao": notacao_funcao}
ROTA_EXERCICIOS = "/api/exercicios"
PRAZO_LEITURA = 5
MAX_CONEXOES = 16
MAX_CALCULOS = 4
MAX_CORPO = 65536


class ErroCatalogo(Exception):
    pass


class LeituraComPrazo(io.RawIOBase):
    def __init__(self, conexao):
        self.conexao = conexao
        self.prazo = monotonic() + PRAZO_LEITURA

    def readable(self):
        return True

    def readinto(self, buffer):
        restante = self.prazo - monotonic()
        if restante <= 0:
            raise TimeoutError("Prazo de leitura encerrado.")
        self.conexao.settimeout(restante)
        return self.conexao.recv_into(buffer)


class ServidorLocal(ThreadingHTTPServer):
    def __init__(self, porta):
        super().__init__(("127.0.0.1", porta), InterfaceHandler)
        self.host_local = "127.0.0.1" if self.server_port == 80 else f"127.0.0.1:{self.server_port}"
        self.origem = f"http://{self.host_local}"
        self.token_sessao = secrets.token_urlsafe(32)
        self.conexoes = BoundedSemaphore(MAX_CONEXOES)
        self.calculos = BoundedSemaphore(MAX_CALCULOS)
        self.abas = None

    def process_request(self, request, client_address):
        if self.conexoes.acquire(blocking=False):
            try:
                super().process_request(request, client_address)
            except BaseException:
                self.conexoes.release()
                raise
            return

        corpo = '{"erro":"Muitas conexões abertas. Tente novamente em instantes."}'.encode("utf-8")
        headers = (
            "HTTP/1.0 503 Service Unavailable\r\n"
            "Content-Type: application/json; charset=utf-8\r\n"
            f"Content-Length: {len(corpo)}\r\n"
            "Cache-Control: no-store\r\n"
            "X-Content-Type-Options: nosniff\r\n"
            "Retry-After: 1\r\n"
            "Connection: close\r\n\r\n"
        ).encode("ascii")
        try:
            request.settimeout(0.1)
            request.sendall(headers + corpo)
        except OSError:
            pass
        finally:
            self.shutdown_request(request)

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.conexoes.release()


class InterfaceHandler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.rfile.close()
        self.rfile = io.BufferedReader(LeituraComPrazo(self.connection))

    def parse_request(self):
        if not super().parse_request():
            return False
        if self.headers.get_all("Host") != [self.server.host_local]:
            return self.rejeitar(403, "Use o endereço local da calculadora.")
        if self.headers.get_all("Origin") not in (None, [self.server.origem]):
            return self.rejeitar(403, "Origem da requisição não permitida.")
        try:
            endereco = urlsplit(self.path)
        except ValueError:
            return self.rejeitar(400, "Endereço da requisição inválido.")
        if not self.path.startswith("/") or endereco.netloc:
            return self.rejeitar(400, "Endereço da requisição inválido.")
        self.rota = endereco.path
        if self.rota == "/api" or self.rota.startswith("/api/"):
            autorizacoes = self.headers.get_all("Authorization", [])
            esquema, _, token = autorizacoes[0].partition(" ") if len(autorizacoes) == 1 else ("", "", "")
            if esquema.lower() != "bearer" or not secrets.compare_digest(
                    token.encode("utf-8"), self.server.token_sessao.encode("ascii")):
                return self.rejeitar(401, "Abra a calculadora pelo atalho ou use o endereço completo do terminal.")
        return True

    def rejeitar(self, status, mensagem):
        self.json(status, {"erro": mensagem})
        try:
            tamanho = int(self.headers.get("Content-Length", "0"))
            if 0 < tamanho <= MAX_CORPO:
                # No Windows, fechar com dados ainda chegando pode abortar a entrega da resposta.
                self.connection.shutdown(SHUT_WR)
                self.rfile.read(tamanho)
        except (OSError, ValueError):
            pass
        return False

    def responder(self, status, conteudo, tipo):
        self.connection.settimeout(PRAZO_LEITURA)
        self.send_response(status)
        self.send_header("Content-Type", tipo + "; charset=utf-8")
        self.send_header("Content-Length", str(len(conteudo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
        self.send_header("Referrer-Policy", "no-referrer")
        if status == 401:
            self.send_header("WWW-Authenticate", "Bearer")
        if status == 429:
            self.send_header("Retry-After", "1")
        self.end_headers()
        self.wfile.write(conteudo)

    def json(self, status, dados):
        conteudo = json.dumps(dados, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.responder(status, conteudo, "application/json")

    def do_GET(self):
        rota = self.rota
        if rota == ROTA_EXERCICIOS:
            try:
                self.json(200, self.server.catalogo.listar())
            except sqlite3.Error as erro:
                self.erro_catalogo(erro)
            return
        if rota not in ARQUIVOS:
            self.json(404, {"erro": "Página não encontrada."})
            return
        arquivo, tipo = ARQUIVOS[rota]
        try:
            conteudo = (WEB / arquivo).read_bytes()
        except FileNotFoundError:
            self.json(404, {"erro": "Página não encontrada."})
            return
        self.responder(200, conteudo, tipo)

    def do_POST(self):
        rota = self.rota
        if rota == "/api/aba":
            abas = self.server.abas
            try:
                self.operacao_json(lambda dados: abas.acompanhar(dados, self.connection)
                                   if abas else {"automatico": False}, 200)
            except ConnectionError:
                # Ao fechar ou retomar a aba, o navegador cancela a espera em curso.
                pass
            return
        if rota == ROTA_EXERCICIOS:
            self.operacao_json(self.server.catalogo.adicionar, 201)
            return
        operacao = OPERACOES.get(rota)
        if operacao is None:
            self.json(404, {"erro": "Rota não encontrada."})
            return
        self.operacao_json(operacao, 200, self.server.calculos)

    def do_PATCH(self):
        identificador = self.identificador_exercicio()
        if identificador is not None:
            self.operacao_json(lambda dados: self.server.catalogo.editar(identificador, dados), 200)

    def do_DELETE(self):
        identificador = self.identificador_exercicio()
        if identificador is not None:
            self.operacao_json(lambda dados: self.server.catalogo.excluir(identificador, dados), 200)

    def identificador_exercicio(self):
        prefixo = ROTA_EXERCICIOS + "/"
        identificador = self.rota.removeprefix(prefixo)
        if not self.rota.startswith(prefixo) or not identificador or "/" in identificador:
            self.json(404, {"erro": "Rota não encontrada."})
            return None
        return identificador

    def operacao_json(self, operacao, status, limite=None):
        if self.headers.get_content_type() != "application/json":
            self.json(415, {"erro": "Envie os campos como JSON."})
            return
        try:
            tamanho = int(self.headers.get("Content-Length", "0"))
            if not 0 < tamanho <= MAX_CORPO:
                raise ValueError("O formulário deve ter até 64 KB.")
            try:
                corpo = self.rfile.read(tamanho)
            except TimeoutError:
                self.json(408, {"erro": "O formulário não chegou dentro do prazo. Tente novamente."})
                return
            if len(corpo) != tamanho:
                raise ValueError("O formulário recebido está incompleto.")
            dados = json.loads(corpo.decode("utf-8"))
            if not isinstance(dados, dict):
                raise ValueError("Envie os campos do formulário como um objeto JSON.")
        except (ValueError, RecursionError) as erro:
            self.json(400, {"erro": str(erro) or "Confira os campos do formulário."})
            return
        self.executar_operacao(lambda: operacao(dados), status, limite)

    def executar_operacao(self, operacao, status, limite=None):
        try:
            if limite is not None and not limite.acquire(blocking=False):
                self.json(429, {"erro": "Há vários cálculos em andamento. Tente novamente em instantes."})
                return
            try:
                resultado = operacao()
            finally:
                if limite is not None:
                    limite.release()
            self.json(status, resultado)
        except PermissionError as erro:
            self.json(403, {"erro": str(erro)})
        except LookupError as erro:
            self.json(404, {"erro": str(erro)})
        except ConflitoRevisao as erro:
            self.json(409, {"erro": str(erro)})
        except sqlite3.Error as erro:
            self.erro_catalogo(erro)
        except (ValueError, ArithmeticError, TypeError, RecursionError) as erro:
            self.json(400, {"erro": str(erro) or "Confira os valores e o domínio da função."})

    def erro_catalogo(self, erro):
        self.log_error("Erro no catálogo: %s", erro)
        self.json(500, {"erro": "Não foi possível acessar o catálogo de exercícios."})


def criar_servidor(porta=8765, banco=None):
    servidor = ServidorLocal(porta)
    try:
        servidor.catalogo = Catalogo(banco if banco is not None else caminho_padrao())
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError) as erro:
        servidor.server_close()
        raise ErroCatalogo(f"Não foi possível abrir o catálogo de exercícios: {erro}") from erro
    return servidor


def importar_exercicios(catalogo, caminho=None):
    try:
        quantidade = catalogo.importar_legado(caminho if caminho is not None else LEGADO)
    except FileNotFoundError:
        if caminho is not None:
            raise ErroCatalogo("Arquivo de exercícios anterior não encontrado.") from None
        return
    except (OSError, sqlite3.Error):
        raise ErroCatalogo("Não foi possível importar os exercícios anteriores. Confira o arquivo e o banco.") from None
    except ValueError as erro:
        raise ErroCatalogo(f"Não foi possível importar os exercícios anteriores. {erro}") from None
    if quantidade or caminho is not None:
        print(f"Exercícios anteriores importados: {quantidade}.", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Interface local de métodos numéricos")
    parser.add_argument("--porta", type=int, default=8765)
    parser.add_argument("--banco", type=Path, help="caminho alternativo do banco de exercícios")
    parser.add_argument("--importar-exercicios", type=Path, help="caminho do arquivo JSON de uma versão anterior")
    parser.add_argument("--sem-abrir", action="store_true")
    args = parser.parse_args()
    try:
        servidor = criar_servidor(args.porta, args.banco)
    except ErroCatalogo as erro:
        parser.exit(1, f"{erro}\n")
    except (OSError, OverflowError) as erro:
        parser.exit(1, f"Não foi possível abrir a porta {args.porta}: {erro}\n"
                       "No Windows, tente abrir_interface.bat --porta 8766 pelo terminal.\n"
                       "Pelo código-fonte, tente python interface.py --porta 8766.\n")
    try:
        try:
            importar_exercicios(servidor.catalogo, args.importar_exercicios)
        except ErroCatalogo as erro:
            if args.importar_exercicios is not None:
                parser.exit(1, f"{erro}\n")
            print(erro, file=sys.stderr, flush=True)
        url = f"{servidor.origem}/#sessao={servidor.token_sessao}"
        print(f"Calculadora disponível em {url}\nCtrl+C encerra o servidor.", flush=True)
        if not args.sem_abrir:
            try:
                abriu = webbrowser.open(url)
            except (OSError, webbrowser.Error):
                abriu = False
            if not abriu:
                print(f"Abra {url} no seu navegador.", flush=True)
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()


if __name__ == "__main__":
    main()
