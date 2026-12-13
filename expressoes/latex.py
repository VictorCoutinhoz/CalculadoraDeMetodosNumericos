"""Converte a entrada LaTeX da calculadora para expressões aritméticas."""

import re

from .funcoes import FUNCOES


_FUNCOES = {nome: nome for nome in FUNCOES} | {"sen": "sin", "ln": "log"}
_FRACOES = {r"\frac", r"\dfrac", r"\tfrac"}
_ESPACOS = {r"\,", "\\;", r"\:", r"\!", r"\quad", r"\qquad", "\\ "}
_DELIMITADORES = {"(": ")", "{": "}", "[": "]", r"\{": r"\}", r"\lvert": r"\rvert"}
_FECHAMENTOS = set(_DELIMITADORES.values())
_OPERADORES = {"+": 1, "-": 1, "*": 2, "/": 2}
_SIMBOLOS = {r"\cdot": "*", r"\times": "*", r"\div": "/", r"\pi": "pi", "π": "pi",
             "×": "*", "·": "*", "÷": "/", "−": "-", "–": "-"}
_NUMERO = re.compile(r"[0-9]+(?:[.,][0-9]+)?|\.[0-9]+")
_TOKENS = re.compile(r"\\(?:[A-Za-z]+|[^\n])|" + _NUMERO.pattern + r"|"
                     + r"(?:" + "|".join(_FUNCOES) + r"|pi)(?![A-Za-z])|[^\s]")
_RAIZES = {"bissecao", "newton"}


class _Conversor:
    def __init__(self, texto):
        texto = re.sub(r"(?<=[0-9])\{,\}(?=[0-9])", ",", texto)
        texto = re.sub(r"\\left\s*\|", r"\\lvert", texto)
        texto = re.sub(r"\\right\s*\|", r"\\rvert", texto)
        texto = re.sub(r"\\(?:left|right)\s*(?=[()[\]]|\\(?:[{}]|[lr]vert\b))", "", texto)
        self.texto = texto
        self.trechos = [m for m in _TOKENS.finditer(texto) if m[0] not in _ESPACOS]
        self.tokens = [_SIMBOLOS.get(m[0], m[0]) for m in self.trechos]
        self.posicao = 0
        self.fim = 0

    def proximo(self):
        return self.tokens[self.posicao] if self.posicao < len(self.tokens) else None

    def consumir(self):
        token = self.proximo()
        self.fim = self.trechos[self.posicao].end()
        self.posicao += 1
        return token

    def _esperado(self, mensagem):
        token = self.proximo()
        local = f"antes de `{token}`" if token is not None else "no fim da expressão"
        return ValueError(f"{mensagem} {local}.")

    def _grupo(self):
        abertura = self.consumir()
        conteudo = self._expressao()
        fechamento = _DELIMITADORES[abertura]
        if self.proximo() != fechamento:
            raise self._esperado(f"Feche o grupo com `{fechamento}`")
        self.consumir()
        return f"abs({conteudo})" if abertura == r"\lvert" else conteudo

    def _argumento(self, origem, *, digito_unico=False):
        token = self.proximo()
        if token in _DELIMITADORES and token != r"\lvert":
            return self._grupo()
        if not self._inicia_atomo(token):
            raise self._esperado(f"Informe um argumento para `{origem}`")
        if digito_unico and token.isdigit() and len(token) > 1:
            self.tokens[self.posicao] = token[1:]
            self.fim = self.trechos[self.posicao].end() - len(token) + 1
            return token[0]
        return self._atomo()

    @staticmethod
    def _inicia_atomo(token):
        return token is not None and token not in _FECHAMENTOS and (
            token in _DELIMITADORES or token.startswith("\\") or token[0].isalpha()
            or _NUMERO.fullmatch(token) is not None
        )

    def _atomo(self):
        token = self.proximo()
        if token in _DELIMITADORES:
            grupo = self._grupo()
            return grupo if token == r"\lvert" else f"({grupo})"
        if not self._inicia_atomo(token):
            raise self._esperado("Informe um número, uma variável ou uma operação")
        self.consumir()

        if _NUMERO.fullmatch(token):
            if _NUMERO.fullmatch(self.proximo() or ""):
                raise self._esperado("Use um operador entre os números")
            return token.replace(",", ".")
        if token in _FRACOES:
            numerador = self._argumento(token, digito_unico=True)
            denominador = self._argumento(token, digito_unico=True)
            return f"(({numerador})/({denominador}))"

        comando = token.removeprefix("\\")
        if comando in _FUNCOES:
            if comando == "sqrt" and self.proximo() == "[":
                raise ValueError(r"Use \sqrt{...} para a raiz quadrada.")
            argumento = self._argumento_funcao(token, comando)
            return f"{_FUNCOES[comando]}({argumento})"
        if token.startswith("\\"):
            raise ValueError(f"Comando LaTeX não permitido: {token}.")
        if self.proximo() != "_":
            return token
        self.consumir()
        indice = self._argumento("_", digito_unico=True)
        if not indice.isdigit():
            raise ValueError(f"Use um índice numérico no trecho `{token}_{{{indice}}}`.")
        return token + indice

    def _argumento_funcao(self, token, comando):
        proximo = self.proximo()
        if comando == "sqrt" or proximo in _DELIMITADORES or not self._inicia_atomo(proximo):
            return self._argumento(token, digito_unico=comando == "sqrt")
        inicio = self.trechos[self.posicao].start()
        argumento = self._fator()
        if _NUMERO.fullmatch(proximo) and re.fullmatch(r"[A-Za-z]", self.proximo() or ""):
            proximo = self.proximo()
            argumento += "*" + self._fator()
        seguinte = self.proximo()
        if not self._inicia_atomo(seguinte):
            return argumento
        if proximo in ("x", "t", "y") and seguinte.removeprefix("\\") in _FUNCOES:
            return argumento

        mensagem = f"Use parênteses para indicar onde termina o argumento de {token}."
        primeiro = self.texto[inicio:self.fim]
        separacao = max(self.fim, self.trechos[self.posicao].start())
        while self._inicia_atomo(self.proximo()):
            self._fator()
            if self.fim - inicio > 80:
                raise ValueError(mensagem)
        restante = self.texto[separacao:self.fim]
        produto = self.texto[inicio:self.fim]
        raise ValueError(rf"{mensagem} Por exemplo, {token}({produto}) ou {token}({primeiro})\cdot {restante}.")

    def _fator(self):
        base = self._atomo()
        if self.proximo() != "^":
            return base
        self.consumir()
        expoente = self._argumento("^", digito_unico=True)
        return f"{base}^({expoente})"

    def _expressao(self, minimo=1):
        token = self.proximo()
        if token in ("+", "-"):
            esquerda = self.consumir() + self._expressao(3)
        else:
            esquerda = self._fator()

        while True:
            operador = self.proximo()
            implicito = self._inicia_atomo(operador)
            nivel = 2 if implicito else _OPERADORES.get(operador, 0)
            if nivel < minimo:
                return esquerda
            if not implicito:
                self.consumir()
            esquerda += ("*" if implicito else operador) + self._expressao(nivel + 1)

    def converter(self):
        resultado = self._expressao()
        if self.proximo() is not None:
            raise self._esperado("Trecho LaTeX inesperado")
        return resultado


def _retirar_delimitadores(texto):
    for inicio, fim in (("$$", "$$"), ("$", "$"), (r"\(", r"\)"), (r"\[", r"\]")):
        if texto.startswith(inicio) and texto.endswith(fim) and len(texto) > len(inicio) + len(fim):
            return texto[len(inicio):-len(fim)].strip()
    return texto


def _converter_linha(texto, raiz):
    texto = _retirar_delimitadores(texto)
    if "=" in texto:
        if not raiz:
            raise ValueError("Informe apenas o lado direito da EDO.")
        prefixo = re.match(r"f\s*(?:\\left\s*)?\(\s*x\s*(?:\\right\s*)?\)\s*=\s*", texto)
        zero = re.search(r"\s*=\s*0(?:[.,]0+)?\s*$", texto)
        if prefixo and texto.count("=") == 1:
            texto = texto[prefixo.end():]
        elif zero and texto.count("=") == 1:
            texto = texto[:zero.start()]
        else:
            trecho = texto[texto.index("="):][:40]
            raise ValueError(f"Confira `{trecho}`: use f(x)=expressão ou expressão=0.")
    try:
        return _Conversor(texto).converter()
    except RecursionError as erro:
        raise ValueError("Simplifique os grupos e as operações da expressão LaTeX.") from erro


def normalizar_formulario(dados):
    """Retorna uma cópia pronta para a validação aritmética do método."""
    normalizado = dados.copy()
    if dados.get("formato_funcao") != "latex":
        return normalizado

    texto = dados.get("funcao")
    if not isinstance(texto, str) or not texto.strip() or len(texto) > 2000:
        raise ValueError("Informe uma expressão LaTeX com até 2000 caracteres.")
    raiz = dados.get("metodo") in _RAIZES
    if dados.get("metodo") == "sistemas":
        expressoes = [linha.strip() for linha in texto.splitlines() if linha.strip()]
        normalizado["funcao"] = "\n".join(_converter_linha(linha, raiz) for linha in expressoes)
    else:
        normalizado["funcao"] = _converter_linha(texto.strip(), raiz)
    return normalizado
