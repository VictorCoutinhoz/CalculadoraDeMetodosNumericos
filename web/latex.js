"use strict";

function separarTrechosLatex(texto) {
  const delimitadores = {"$": "$", "$$": "$$", "\\(": "\\)", "\\[": "\\]"};
  const trechos = [];
  let abertura;
  let cursor = 0;

  function prosa(ate) {
    if (cursor === ate) return;
    const trecho = texto.slice(cursor, ate);
    trechos.push({texto: trecho, matematico: false, bloco: false, original: trecho});
  }

  for (const marcador of texto.matchAll(/\\(?:\\|\$)|\\[()[\]]|\$\$?/g)) {
    const simbolo = marcador[0];
    if (!abertura) {
      if (Object.hasOwn(delimitadores, simbolo)) abertura = marcador;
      continue;
    }
    if (simbolo !== delimitadores[abertura[0]]) continue;
    prosa(abertura.index);
    const fim = marcador.index + simbolo.length;
    const meio = texto.slice(abertura.index + abertura[0].length, marcador.index);
    trechos.push({texto: meio, matematico: true, bloco: simbolo === "$$" || simbolo === "\\]",
                  original: texto.slice(abertura.index, fim)});
    cursor = fim;
    abertura = undefined;
  }
  prosa(texto.length);
  return trechos;
}

const operadoresLatex = {
  cdot: "·", times: "×", div: "÷", pm: "±", mp: "∓", in: "∈", notin: "∉",
  le: "≤", leq: "≤", ge: "≥", geq: "≥", ne: "≠", neq: "≠", approx: "≈", equiv: "≡",
  to: "→", rightarrow: "→", infty: "∞", cup: "∪", cap: "∩",
  lvert: "|", rvert: "|", vert: "|", "|": "‖", "{": "{", "}": "}", "$": "$"
};
const simbolosLatex = {
  alpha: "α", beta: "β", gamma: "γ", delta: "δ", epsilon: "ε", varepsilon: "ε", theta: "θ",
  lambda: "λ", mu: "μ", pi: "π", rho: "ρ", sigma: "σ", tau: "τ", phi: "φ", omega: "ω",
  Delta: "Δ", Sigma: "Σ", Omega: "Ω"
};
const funcoesLatex = new Set(["sin", "sen", "cos", "tan", "ln", "log", "exp", "abs"]);
const espacosLatex = new Set(["\\,", "\\;", "\\:", "\\!", "\\ ", "\\quad", "\\qquad", "\\left", "\\right"]);

function mathmlDoEnunciado(texto) {
  const tokens = (texto.match(/\\(?:[A-Za-z]+|[^\n])|[0-9]+(?:[.,][0-9]+)?|[^\s]/gu) || [])
    .filter(token => !espacosLatex.has(token));
  let posicao = 0;

  function grupo(terminadores) {
    const termos = [];
    while (posicao < tokens.length && !terminadores.includes(tokens[posicao])) termos.push(termo());
    if (!termos.length) throw new SyntaxError("Expressão vazia");
    if (terminadores.length && posicao === tokens.length) throw new SyntaxError("Grupo aberto");
    return termos.length === 1 ? termos[0] : noDoQuadro("mrow", ...termos);
  }

  function argumento() {
    const token = tokens[posicao];
    if (/^[0-9]{2,}$/.test(token || "")) {
      tokens[posicao] = token.slice(1);
      return noDoQuadro("mn", token[0]);
    }
    return atomo();
  }

  function atomo() {
    const token = tokens[posicao++];
    if (token === "{" || token === "(" || token === "[") {
      const conteudo = grupo(token === "{" ? ["}"] : [")", "]"]);
      const fechamento = tokens[posicao++];
      return token === "{" ? conteudo : delimitadoNoQuadro(conteudo, token, fechamento);
    }
    if (token?.startsWith("\\")) {
      const nome = token.slice(1);
      if (["frac", "dfrac", "tfrac"].includes(nome)) return noDoQuadro("mfrac", argumento(), argumento());
      if (nome === "sqrt") return raizDoQuadro(argumento());
      if (Object.hasOwn(simbolosLatex, nome)) return noDoQuadro("mi", simbolosLatex[nome]);
      if (Object.hasOwn(operadoresLatex, nome)) return noDoQuadro("mo", operadoresLatex[nome]);
      if (!funcoesLatex.has(nome)) throw new SyntaxError("Comando LaTeX desconhecido");
      const funcao = noDoQuadro("mi", nome);
      funcao.setAttribute("mathvariant", "normal");
      return funcao;
    }
    if (/^[0-9]/.test(token || "")) return noDoQuadro("mn", token);
    if (/^\p{L}$/u.test(token || "")) return noDoQuadro("mi", token);
    if (/^[+\-−=<>≤≥≈≠∈∉;:,./|*×·!]$/.test(token || "")) return noDoQuadro("mo", token === "-" ? "−" : token);
    throw new SyntaxError("Símbolo LaTeX inesperado");
  }

  function termo() {
    const base = atomo();
    let subindice;
    let expoente;
    while (["_", "^", "'", "′"].includes(tokens[posicao])) {
      const sinal = tokens[posicao++];
      if (sinal === "_" && !subindice) {
        subindice = argumento();
      } else if (sinal === "^" && !expoente) {
        expoente = argumento();
      } else if ((sinal === "'" || sinal === "′") && !expoente) {
        let primas = "′";
        while (["'", "′"].includes(tokens[posicao])) {
          primas += "′";
          posicao++;
        }
        expoente = noDoQuadro("mo", primas);
      } else {
        throw new SyntaxError("Índice repetido");
      }
    }
    if (subindice && expoente) return noDoQuadro("msubsup", base, subindice, expoente);
    if (subindice) return noDoQuadro("msub", base, subindice);
    if (expoente) return noDoQuadro("msup", base, expoente);
    return base;
  }

  return noDoQuadro("math", grupo([]));
}

function renderizarEnunciado(container, texto) {
  const fragmento = document.createDocumentFragment();
  for (const trecho of separarTrechosLatex(texto)) {
    if (!trecho.matematico) {
      fragmento.append(trecho.texto.replace(/\\(?:\\|\$)/g, parte => parte === "\\$" ? "$" : parte));
      continue;
    }
    try {
      const math = mathmlDoEnunciado(trecho.texto);
      if (trecho.bloco) math.setAttribute("display", "block");
      fragmento.append(math);
    } catch (erro) {
      if (!(erro instanceof SyntaxError) && !(erro instanceof RangeError)) throw erro;
      fragmento.append(trecho.original);
    }
  }
  container.replaceChildren(fragmento);
}
