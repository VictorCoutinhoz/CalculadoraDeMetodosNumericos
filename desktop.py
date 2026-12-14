"""Inicia a interface no Windows sem manter um console aberto."""
import ctypes
import errno
import os
import re
import select
import subprocess
import sys
import webbrowser
from pathlib import Path
from threading import BoundedSemaphore, Lock, Thread
from time import monotonic

from interface import ErroCatalogo, criar_servidor, importar_exercicios

PASTA = Path(__file__).resolve().parent
TITULO = "Calculadora de Métodos Numéricos"


class Abas:
    """Acompanha o navegador sem depender só do aviso de fechamento da página."""

    def __init__(self):
        self.lock = Lock()
        # Deixe conexões livres para a interface e os cálculos na mesma origem.
        self.canais = BoundedSemaphore(3)
        self.prazos = {}
        self.aguardar_ate = monotonic() + 60

    def acompanhar(self, dados, conexao):
        resposta = self.atualizar(dados)
        if not dados["aberta"] or dados.get("acompanhar") is not True or not self.canais.acquire(False):
            return resposta
        try:
            # O POST já foi lido por completo. Se a conexão fechar, a aba sumiu
            # mesmo que o navegador tenha sido encerrado sem enviar pagehide.
            try:
                desconectada = bool(select.select([conexao], [], [], 55)[0])
            except OSError:
                desconectada = True
            if desconectada:
                self.atualizar({"aba": dados["aba"], "aberta": False})
            return {"automatico": True, "renovar": True}
        finally:
            self.canais.release()

    def atualizar(self, dados):
        aba, aberta = dados.get("aba"), dados.get("aberta")
        if not isinstance(aba, str) or not re.fullmatch("[a-f0-9]{32}", aba) or type(aberta) is not bool:
            raise ValueError("Identificação de aba inválida.")
        with self.lock:
            agora = monotonic()
            if aberta:
                if aba not in self.prazos and len(self.prazos) >= 128:
                    raise ValueError("Feche algumas abas da calculadora.")
                # Margem para temporizadores limitados em abas em segundo plano.
                self.prazos[aba] = agora + 95
                self.aguardar_ate = agora
            elif self.prazos.pop(aba, None) is not None and not self.prazos:
                self.aguardar_ate = agora + 6  # Tempo para recarregar a página.
        return {"automatico": True}

    def ativas(self):
        with self.lock:
            agora = monotonic()
            self.prazos = {aba: fim for aba, fim in self.prazos.items() if fim > agora}
            return bool(self.prazos) or agora < self.aguardar_ate


def criar_atalho():
    # O Windows precisa dos caminhos da pasta já extraída para localizar o ícone.
    comando = r"""
$ErrorActionPreference = 'Stop'
$pasta = (Get-Location).Path
$destino = [Environment]::GetFolderPath('DesktopDirectory')
$shell = New-Object -ComObject WScript.Shell
$descricao = 'Calculadora de Métodos Numéricos'
$argumentos = '-B -X utf8 desktop.py'
foreach ($nome in @('Métodos Numéricos', $descricao)) {
    $arquivo = Join-Path $destino ($nome + '.lnk')
    $atalho = $shell.CreateShortcut($arquivo)
    if (Test-Path -LiteralPath $arquivo) {
        if ($atalho.Description -ne $descricao -or $atalho.Arguments -ne $argumentos) { continue }
    }
    $atalho.TargetPath = $env:METODOS_PYTHONW
    $atalho.WorkingDirectory = $pasta
    $atalho.Arguments = $argumentos
    $atalho.IconLocation = (Join-Path $pasta 'web\calculadora.ico') + ',0'
    $atalho.Description = $descricao
    $atalho.Save()
    exit 0
}
exit 1
"""
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    ambiente = dict(os.environ, METODOS_PYTHONW=sys.executable)
    try:
        subprocess.run([str(powershell), "-NoProfile", "-NonInteractive", "-Command", comando],
                       cwd=PASTA, env=ambiente, creationflags=subprocess.CREATE_NO_WINDOW, timeout=10, check=True)
    except (OSError, subprocess.SubprocessError):
        # Uma Área de Trabalho protegida não impede o uso pelo .bat.
        return False
    return True


def avisar(texto):
    ctypes.windll.user32.MessageBoxW(None, texto, TITULO, 0x30)


def iniciar():
    try:
        servidor = criar_servidor()
    except OSError as erro:
        if erro.errno != errno.EADDRINUSE and getattr(erro, "winerror", None) != 10048:
            raise
        servidor = criar_servidor(0)

    with servidor:
        try:
            importar_exercicios(servidor.catalogo)
        except ErroCatalogo as erro:
            avisar(str(erro))
        servidor.abas = Abas()
        servidor.timeout = 0.5
        if not webbrowser.open(f"{servidor.origem}/#sessao={servidor.token_sessao}"):
            avisar("Não foi possível abrir o navegador. Abra Aplicativo e execute abrir_interface.bat.")
            return
        if "--atalho" in sys.argv:
            Thread(target=criar_atalho, daemon=True).start()
        while servidor.abas.ativas():
            servidor.handle_request()


if __name__ == "__main__":
    # pythonw não fornece as saídas usadas pelo servidor HTTP e pelo importador.
    with open(os.devnull, "w") as saida:
        sys.stdout = sys.stderr = saida
        try:
            iniciar()
        except (ErroCatalogo, OSError) as erro:
            avisar(f"Não foi possível iniciar a calculadora.\n\n{erro}\n\n"
                   "Para ver os detalhes, abra abrir_interface.bat na pasta do aplicativo.")
