param(
    [string]$PythonZip,
    [string]$Destino = (Join-Path $PSScriptRoot '..\dist')
)

$ErrorActionPreference = 'Stop'
$projeto = Split-Path -Parent $PSScriptRoot
$versao = '3.15.3'
$hashEsperado = '7A81E95E5D28752C0A22B3EB6511738CE22749C78D58785BCD41678477B1BE50'
$sqliteEsperado = '3.53.4'
$nomeRuntime = "python-$versao-embed-amd64.zip"
$Destino = (New-Item -ItemType Directory -Path $Destino -Force).FullName
$temp = Join-Path $Destino ('metodos-' + [guid]::NewGuid().ToString('N'))
$pasta = Join-Path $temp 'Metodos Numericos'
$app = Join-Path $pasta 'Aplicativo'
$runtime = Join-Path $app 'runtime'
$arquivoFinal = Join-Path $Destino 'Metodos-Numericos-Windows-x64.zip'

if ($PythonZip) {
    $PythonZip = (Resolve-Path -LiteralPath $PythonZip).Path
}

try {
    New-Item -ItemType Directory -Path $runtime -Force | Out-Null
    if (-not $PythonZip) {
        $PythonZip = Join-Path $temp $nomeRuntime
        Invoke-WebRequest -UseBasicParsing -Uri "https://www.python.org/ftp/python/$versao/$nomeRuntime" -OutFile $PythonZip
    }
    if ((Get-FileHash -LiteralPath $PythonZip -Algorithm SHA256).Hash -ne $hashEsperado) {
        throw 'O SHA-256 do runtime não corresponde ao publicado no Python.org.'
    }
    Expand-Archive -LiteralPath $PythonZip -DestinationPath $runtime
    foreach ($binario in 'python.exe', 'pythonw.exe', '_sqlite3.pyd', 'sqlite3.dll') {
        $assinatura = Get-AuthenticodeSignature -LiteralPath (Join-Path $runtime $binario)
        if ($assinatura.Status -ne 'Valid' -or
            $assinatura.SignerCertificate.GetNameInfo([System.Security.Cryptography.X509Certificates.X509NameType]::SimpleName, $false) -ne 'Python Software Foundation') {
            throw "Assinatura da Python Software Foundation inválida: $binario."
        }
    }
    Set-Content -LiteralPath (Join-Path $runtime 'python315._pth') -Encoding ascii -Value @('python315.zip', '.', '..')
    if (-not (Test-Path -LiteralPath (Join-Path $runtime 'LICENSE.txt'))) {
        throw 'Não foi possível incluir a licença do Python.'
    }

    foreach ($nome in 'Abrir Calculadora.bat', 'LEIA-ME.txt') {
        Copy-Item -LiteralPath (Join-Path $projeto $nome) -Destination $pasta
    }
    foreach ($nome in 'abrir_interface.bat', 'desktop.py', 'interface.py', 'exercicios.py', 'calculadora.py', 'main.py') {
        Copy-Item -LiteralPath (Join-Path $projeto $nome) -Destination $app
    }
    $arquivosWeb = @('app.js', 'exercicios.js', 'exercicios.json', 'exportacao-latex.js',
                     'favicon.svg', 'calculadora.ico', 'index.html', 'latex.js', 'notacao-quadro.js', 'quadro.js', 'style.css')
    $arquivosDistribuidos = @{
        'dados' = @('catalogo.json')
        'expressoes' = @('derivada.py', 'funcoes.py', 'latex.py', 'notacao.py')
        'metodos' = @('adams_bashforth_4ordem.py', 'bissecao.py', 'euler.py', 'euler_modificado.py',
                      'newton.py', 'ponto_medio.py', 'runge_kutta_4ordem.py', 'runge_kutta_sistemas.py')
        'web' = $arquivosWeb
    }
    foreach ($diretorio in $arquivosDistribuidos.Keys) {
        $alvo = Join-Path $app $diretorio
        $null = New-Item -ItemType Directory -Path $alvo
        foreach ($arquivo in $arquivosDistribuidos[$diretorio]) {
            Copy-Item -LiteralPath (Join-Path (Join-Path $projeto $diretorio) $arquivo) -Destination $alvo
        }
    }

    $verificacao = @'
import sqlite3
import sys
from contextlib import closing

import interface
import desktop

assert sqlite3.sqlite_version == sys.argv[1], sqlite3.sqlite_version
with closing(sqlite3.connect(":memory:")) as conexao:
    assert conexao.execute("SELECT 1").fetchone() == (1,)
'@
    $verificacao | & (Join-Path $runtime 'python.exe') -B - $sqliteEsperado
    if ($LASTEXITCODE -ne 0) {
        throw 'O runtime empacotado não conseguiu importar a API ou o SQLite.'
    }
    Compress-Archive -LiteralPath $pasta -DestinationPath $arquivoFinal -Force
    Get-Item -LiteralPath $arquivoFinal
}
finally {
    $tempBase = [System.IO.Path]::GetFullPath($Destino).TrimEnd('\', '/') + [System.IO.Path]::DirectorySeparatorChar
    $tempFinal = [System.IO.Path]::GetFullPath($temp)
    if ($tempFinal.StartsWith($tempBase, [System.StringComparison]::OrdinalIgnoreCase) -and
        (Split-Path -Leaf $tempFinal) -match '^metodos-[0-9a-f]{32}$' -and (Test-Path -LiteralPath $tempFinal)) {
        Remove-Item -LiteralPath $tempFinal -Recurse -Force
    }
}
