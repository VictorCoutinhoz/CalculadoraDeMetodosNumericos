"use strict";

const letrasGregasLatex = {
  α: "\\alpha", β: "\\beta", γ: "\\gamma", δ: "\\delta", ε: "\\varepsilon", θ: "\\theta",
  λ: "\\lambda", μ: "\\mu", π: "\\pi", ρ: "\\rho", σ: "\\sigma", φ: "\\varphi", ω: "\\omega",
  Γ: "\\Gamma", Δ: "\\Delta", Θ: "\\Theta", Λ: "\\Lambda", Σ: "\\Sigma", Φ: "\\Phi", Ω: "\\Omega",
};
const simbolosExportacaoLatex = {
  ...letrasGregasLatex, "−": "-", "·": "\\cdot", "×": "\\times", "÷": "\\div", "√": "\\surd",
  "±": "\\pm", "≈": "\\approx", "≠": "\\neq", "≤": "\\leq", "≥": "\\geq", "∞": "\\infty",
  "∈": "\\in", "∉": "\\notin", "∂": "\\partial", "′": "\\prime",
};
const indicesSubLatex = "₀₁₂₃₄₅₆₇₈₉₋";
const indicesSupLatex = "⁰¹²³⁴⁵⁶⁷⁸⁹⁻ˣᵗʸ";

function escaparTextoLatex(valor) {
  const escapes = {
    "\\": "\\textbackslash{}", "{": "\\{", "}": "\\}", "$": "\\$", "&": "\\&", "#": "\\#",
    "%": "\\%", "_": "\\_", "^": "\\textasciicircum{}", "~": "\\textasciitilde{}", "\"": "\\textquotedbl{}",
    "–": "\\textendash{}", "—": "\\textemdash{}", "…": "\\ldots{}", "·": "\\textperiodcentered{}",
  };
  return String(valor ?? "").normalize("NFC").replace(/\r\n?/g, "\n").replace(
    /[₀-₉₋]+|[⁰¹²³⁴-⁹⁻ˣᵗʸ]+|./gu, (trecho) => {
      const indices = indicesSubLatex.includes(trecho[0]) ? indicesSubLatex
        : indicesSupLatex.includes(trecho[0]) ? indicesSupLatex : "";
      if (indices) {
        const valorIndice = Array.from(trecho, (letra) => "0123456789-xty"[indices.indexOf(letra)]).join("");
        return "\\ensuremath{{}" + (indices === indicesSubLatex ? "_" : "^") + "{" + valorIndice + "}}";
      }
      if (escapes[trecho]) return escapes[trecho];
      if (simbolosExportacaoLatex[trecho]) return "\\ensuremath{" + simbolosExportacaoLatex[trecho] + "}";
      if (/^[\t\x20-\x7e\u00a0-\u00ff‘’“”]$/u.test(trecho)) return trecho;
      return "\\texttt{U+" + trecho.codePointAt(0).toString(16).toUpperCase() + "}";
    }
  );
}

function numeroEmLatex(texto) {
  const [base, expoente] = String(texto).toLowerCase().replace("−", "-").split("e");
  const mantissa = base.replace(".", "{,}");
  return expoente === undefined ? mantissa : mantissa + "\\cdot 10^{" + Number(expoente) + "}";
}

function numeroParaExportar(valor) {
  if (valor === 0) return "0";
  const modulo = Math.abs(valor);
  return modulo < 1e-6 || modulo >= 1e10 ? Number(valor.toPrecision(7)).toExponential()
    : Number(valor.toPrecision(11)).toString();
}

function valorEmLatex(valor, precisao = 0) {
  return numeroEmLatex(precisao ? numeroDaTabela(valor, precisao) : numeroParaExportar(valor));
}

function numeroDaTabela(valor, precisao = 0) {
  // Nas tabelas, evite colunas largas só por causa de zeros à esquerda.
  if (valor !== 0 && (Math.abs(valor) < 1e-3 || Math.abs(valor) >= 1e10)) {
    return Number(valor.toPrecision(precisao || 7)).toExponential();
  }
  return precisao ? String(Number(valor.toPrecision(precisao))) : numeroParaExportar(valor);
}

function precisaoBissecao(linhas) {
  // Limite o erro de impressão de cada ponto a 1% da meia largura da vez.
  // Os mesmos dígitos valem para o ponto que vira extremo na linha seguinte.
  let precisao = 0;
  for (const [, a, b, p, , meiaLargura] of linhas) {
    if (!(meiaLargura > 0)) continue;
    for (const valor of [a, b, p]) {
      while (precisao < 17 && Math.abs(Number(numeroDaTabela(valor, precisao)) - valor) > meiaLargura / 100) {
        precisao = precisao ? precisao + 1 : 11;
      }
    }
  }
  return precisao;
}

function celulaEmLatex(valor, precisao) {
  return "\\(" + numeroEmLatex(numeroDaTabela(valor, precisao)) + "\\)";
}

function intervaloEmLatex(a, b, precisao) {
  return "[" + valorEmLatex(a, precisao) + ";\\," + valorEmLatex(b, precisao) + "]";
}

function grupoQuadroLatex(no, semParenteses = false) {
  if (typeof no === "string") return no;
  return semParenteses ? no.grupo : "\\left(" + no.grupo + "\\right)";
}

const renderizarQuadroLatex = {
  grupo: (conteudo) => ({grupo: grupoQuadroLatex(conteudo)}),
  numero: numeroEmLatex,
  simbolo(nome) {
    if (nome.endsWith("′")) return this.simbolo(nome.slice(0, -1)) + "^{\\prime}";
    const variavel = nome.match(/^([fpkwyt])(\d+)$/);
    if (variavel) return variavel[1] + "_{" + variavel[2] + "}";
    if (nome === "pi") return "\\pi ";
    if (/^[a-z]$/i.test(nome)) return nome;
    return "\\mathrm{" + escaparTextoLatex(nome) + "}";
  },
  chamada(nome, argumentos) {
    const primeiro = grupoQuadroLatex(argumentos[0], true);
    if (argumentos.length === 1) {
      if (nome === "sqrt") return "\\sqrt{" + primeiro + "}";
      if (nome === "exp") return "e^{" + primeiro + "}";
      if (nome === "abs") return "\\left|" + primeiro + "\\right|";
    }
    const funcao = {sin: "\\sin", sen: "\\operatorname{sen}", cos: "\\cos", tan: "\\tan", log: "\\ln", ln: "\\ln"};
    return (funcao[nome] ?? this.simbolo(nome)) + "(" + argumentos.map((arg) => grupoQuadroLatex(arg)).join(", ") + ")";
  },
  indice(simbolo, indices) {
    const base = grupoQuadroLatex(simbolo);
    const subscrito = indices.map(indice => grupoQuadroLatex(indice, true)).join(",");
    return (base.includes("_") ? "{" + base + "}" : base) + "_{" + subscrito + "}";
  },
  unario(operador, termo) {
    return (operador === "−" ? "-" : operador) + grupoQuadroLatex(termo);
  },
  binario(operador, esquerda, direita) {
    if (operador === "/") {
      return "\\frac{" + grupoQuadroLatex(esquerda, true) + "}{" + grupoQuadroLatex(direita, true) + "}";
    }
    if (operador === "^") return "{" + grupoQuadroLatex(esquerda) + "}^{" + grupoQuadroLatex(direita, true) + "}";
    const entre = {"−": " - ", "·": " \\cdot ", "+": " + "};
    const termo = grupoQuadroLatex(direita);
    return grupoQuadroLatex(esquerda) + entre[operador] + (termo.startsWith("-") ? "(" + termo + ")" : termo);
  },
};

function expressaoEmLatex(texto) {
  try {
    return grupoQuadroLatex(expressaoDoQuadro(texto, renderizarQuadroLatex));
  } catch (erro) {
    if (!(erro instanceof SyntaxError) && !(erro instanceof RangeError)) throw erro;
    return "\\text{" + escaparTextoLatex(texto) + "}";
  }
}

function contasEmLatex(linhas) {
  const blocos = [];
  let equacoes = [];
  let esquerdaAnterior = "";
  const nota = " (valor inicial informado)";
  const operadores = {"=": " = ", "≈": "\\approx ", ",": ",\\quad "};

  function fecharEquacoes() {
    if (!equacoes.length) return;
    blocos.push("\\begin{align*}", equacoes.join(" \\\\\n"), "\\end{align*}");
    equacoes = [];
    esquerdaAnterior = "";
  }

  for (const linha of linhas) {
    if (!/[=≈]/.test(linha)) {
      fecharEquacoes();
      blocos.push(escaparTextoLatex(linha), "");
      continue;
    }
    const temNota = linha.endsWith(nota);
    const conta = temNota ? linha.slice(0, -nota.length) : linha;
    const [inicio, operador, ...restante] = conta.split(separadoresDaConta);
    const esquerda = inicio.trim();
    const repetir = operador === "≈" && esquerda === esquerdaAnterior;
    const direita = restante.map(parte => {
      // Mantenha as substituições extensas e alinhe a aproximação na linha seguinte.
      if (parte === "≈" && conta.length > 78) return " \\\\\n  &\\approx ";
      return operadores[parte.trim()] ?? expressaoEmLatex(parte.trim());
    }).join("");
    const relacao = operador === "=" ? "= " : operadores[operador.trim()];
    const observacao = temNota ? "\\quad\\text{(valor inicial informado)}" : "";
    if (repetir && /^p\d+$/.test(esquerda)) {
      equacoes[equacoes.length - 1] += " " + relacao + direita;
      continue;
    }
    equacoes.push("  " + (repetir ? "" : expressaoEmLatex(esquerda) + " ") + "&" + relacao + direita + observacao);
    esquerdaAnterior = esquerda;
  }
  fecharEquacoes();
  return blocos;
}

const macrosMathLatex = new Set((
  "sin cos tan cot sec csc arcsin arccos arctan ln log exp min max lim " +
  "alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu xi pi rho varrho " +
  "sigma varsigma tau upsilon phi varphi chi psi omega Gamma Delta Theta Lambda Xi Pi Sigma Upsilon Phi Psi Omega " +
  "cdot times div pm mp approx equiv neq ne leq le geq ge in notin subset subseteq supset supseteq cup cap " +
  "infty partial nabla sum prod int iint oint sqrt prime ldots cdots dots to rightarrow leftarrow " +
  "langle rangle lvert rvert lVert rVert vert Vert quad qquad dfrac tfrac frac mathrm mathit mathbf mathbb " +
  "operatorname overline underline hat bar vec dot ddot binom"
).split(/\s+/));
const macrosComGruposLatex = {
  frac: 2, dfrac: 2, tfrac: 2, binom: 2, sqrt: 1, mathrm: 1, mathit: 1, mathbf: 1, mathbb: 1,
  operatorname: 1, overline: 1, underline: 1, hat: 1, bar: 1, vec: 1, dot: 1, ddot: 1,
};

function sanearFormulaLatex(texto) {
  const tokens = texto.match(/\\(?:[a-zA-Z]+|.)|\s+|./gsu) ?? [];
  let i = 0;
  const falhar = () => { throw new SyntaxError("Notação matemática fora do subconjunto de exportação."); };

  function pularEspacos() {
    while (tokens[i] && /^\s/.test(tokens[i])) i++;
  }

  function iniciar(esperado) {
    pularEspacos();
    if (tokens[i++] !== esperado) falhar();
  }

  function grupo(final, nivel) {
    if (nivel > 64) falhar();
    let saida = "";
    let base = false;
    let sobrescrito = false;
    let subscrito = false;
    while (i < tokens.length && tokens[i] !== final) {
      const token = tokens[i];
      if (/^\s/.test(token)) {
        i++;
        saida += " ";
      } else if (token === "^" || token === "_") {
        if (!base || (token === "^" ? sobrescrito : subscrito)) falhar();
        if (token === "^") sobrescrito = true;
        else subscrito = true;
        i++;
        pularEspacos();
        saida += token + "{" + atomo(nivel + 1) + "}";
      } else {
        if ((token === "'" || token === "′") && sobrescrito && !saida.endsWith("'")) falhar();
        saida += atomo(nivel + 1);
        base = true;
        sobrescrito = saida.endsWith("'");
        subscrito = false;
      }
    }
    if (final) iniciar(final);
    return saida;
  }

  function atomo(nivel) {
    if (nivel > 64) falhar();
    const token = tokens[i++];
    if (token === "{") return "{" + grupo("}", nivel) + "}";
    if (token && /^[a-z0-9.,:;?!+*/=|<>()\[\]'-]$/i.test(token)) return token;
    if (token === "′") return "'";
    if (Object.hasOwn(simbolosExportacaoLatex, token)) return simbolosExportacaoLatex[token] + " ";
    if (/^\\[{}%$#_&!,;: ]$/.test(token ?? "")) return token;
    if (token === "\\|") return "\\Vert ";
    if (token === "\\sen" || token === "\\abs") return "\\operatorname{" + token.slice(1) + "}";
    if (token === "\\left" || token === "\\right") {
      // Delimitadores fixos mantêm o símbolo mesmo em pares incompletos, sem afetar o restante do documento.
      pularEspacos();
      const delimitador = tokens[i++];
      if (delimitador === ".") return "";
      if (/^[()[\]|]$/.test(delimitador ?? "") || /^\\(?:[{}|]|langle|rangle|lvert|rvert|lVert|rVert)$/.test(delimitador ?? "")) {
        return delimitador + (/^\\[a-z]/.test(delimitador) ? " " : "");
      }
      falhar();
    }
    const comando = token?.slice(1);
    if (!token?.startsWith("\\") || !macrosMathLatex.has(comando)) falhar();
    let saida = token;
    const obrigatorios = Object.hasOwn(macrosComGruposLatex, comando) ? macrosComGruposLatex[comando] : 0;
    if (comando === "sqrt" && tokens[i] === "[") {
      i++;
      saida += "[" + grupo("]", nivel) + "]";
    }
    for (let n = 0; n < obrigatorios; n++) {
      iniciar("{");
      saida += "{" + grupo("}", nivel) + "}";
    }
    return saida + (obrigatorios || saida.endsWith("]") ? "" : " ");
  }

  return grupo(null, 0);
}

function enunciadoEmLatex(texto) {
  return separarTrechosLatex(texto).map((trecho) => {
    if (!trecho.matematico) return escaparTextoLatex(trecho.texto);
    try {
      const formula = sanearFormulaLatex(trecho.texto)
        .replace(/(\d),(\d)/g, "$1{,}$2").replace(/;(?=[-+\d])/g, ";\\,");
      return trecho.bloco ? "\n\\[\n" + formula + "\n\\]\n" : "\\(" + formula + "\\)";
    } catch (erro) {
      if (!(erro instanceof SyntaxError)) throw erro;
      return escaparTextoLatex(trecho.original);
    }
  }).join("");
}

const titulosExportacaoLatex = {
  bissecao: "Bisseção", newton: "Newton", euler: "Euler", ponto_medio: "Ponto médio",
  euler_modificado: "Euler modificado", rk4: "Runge-Kutta de quarta ordem",
  sistemas: "Runge-Kutta para sistemas", adams: "Adams-Bashforth de quarta ordem",
};

function referenciaEmLatex(exercicio, incluirItem) {
  const origem = exercicio.origem;
  if (origem?.tipo === "exemplo_da_calculadora") return "Exemplo da calculadora";
  if (origem?.tipo === "pessoal") return escaparTextoLatex(exercicio.referencia ?? "");
  const fonte = exercicio.fonte ?? origem?.fonte;
  const partes = [fonte?.autor, fonte?.titulo, fonte?.local, fonte?.ano];
  if (incluirItem) partes.push(origem?.item);
  const pagina = origem?.pagina_impressa ?? exercicio.pagina;
  const referencia = partes.filter(Boolean).map(escaparTextoLatex);
  if (pagina) referencia.push("p.~" + escaparTextoLatex(pagina));
  return referencia.join(", ");
}

function formulaQuebravel(texto) {
  const formula = expressaoEmLatex(texto);
  if (formula.length < 100) return formula;
  // Pares dimensionados por \left e \right impedem quebras internas no TeX.
  return formula.replaceAll("\\left(", "(").replaceAll("\\right)", ")")
    .replace(/ (\\cdot|[+-]) /g, " $1\\allowbreak ");
}

function valoresUsadosEmLatex(resultado, dados, chave, precisao) {
  const detalhes = resultado.detalhes ?? {};
  const expressoes = resultado.quadro?.expressoes ?? String(resultado.expressao ?? dados.funcao ?? "").split(/\r?\n/);
  const funcao = chave === "sistemas"
    ? expressoes.map((texto, i) => "\\(f_{" + (i + 1) + "} = " + expressaoEmLatex(texto) + "\\)").join("\\par\n    ")
    : "\\(" + (chave === "bissecao" || chave === "newton" ? "f(x) = " : "f(t,y) = ") + expressaoEmLatex(expressoes[0]) + "\\)";
  const campos = [[chave === "sistemas" ? "Funções" : "Função", funcao]];
  if (chave === "newton" && expressoes[1]) campos.push(["Derivada", "\\(f'(x) = " + formulaQuebravel(expressoes[1]) + "\\)"]);
  const campo = (titulo, valor) => {
    if (valor === undefined || valor === null || valor === "") return;
    const itens = Array.isArray(valor) ? valor : [valor];
    campos.push([titulo, itens.map((item) => {
      const formula = typeof item === "number" ? numeroEmLatex(numeroParaExportar(item))
        : expressaoEmLatex(String(item).replace(/(\d),(\d)/g, "$1.$2"));
      return "\\(" + formula + "\\)";
    }).join("; ")]);
  };
  const lista = (texto) => typeof texto === "string" ? texto.split(texto.includes(";") ? ";" : ",") : texto;
  if (chave === "newton") campo("Aproximação inicial", resultado.linhas[0]?.[1] ?? resultado.resultado[0]);
  if (chave !== "newton" && detalhes.intervalo?.length === 2) {
    campos.push(["Intervalo", "\\(" + intervaloEmLatex(...detalhes.intervalo, precisao) + "\\)"]);
  } else if (chave !== "newton") {
    campo("Limite inferior", detalhes.intervalo?.[0] ?? dados.a);
    campo("Limite superior", detalhes.intervalo?.[1] ?? dados.b);
  }
  if (chave === "bissecao" || chave === "newton") {
    const criterio = detalhes.criterio ?? dados.criterio;
    if (criterio === "iteracoes") campo("Iterações solicitadas", detalhes.solicitadas ?? dados.iteracoes);
    else {
      campo("Tolerância", detalhes.tolerancia ?? dados.tolerancia);
      campo("Limite de iterações", detalhes.solicitadas ?? dados.limite);
    }
  } else {
    campo("Tamanho do passo", detalhes.h ?? resultado.h ?? dados.h);
    campo("Condição inicial", resultado.linhas[0]?.slice(2));
    if (chave === "adams") {
      const inicio = detalhes.inicio ?? resultado.inicio ?? dados.inicio ?? (dados.iniciais ? "informar" : "rk4");
      const nomes = {rk4: "Runge-Kutta de 4ª ordem", exata: "Solução exata", informar: "Valores informados"};
      if (nomes[inicio]) campos.push(["Inicialização de Adams", nomes[inicio]]);
      if (inicio === "informar" && dados.iniciais) campo("Valores iniciais informados", lista(dados.iniciais));
    }
    if (dados.exata) campo("Solução exata de referência", dados.exata);
  }
  const linhas = [];
  let curtos = [];
  function concluirLinha() {
    if (curtos.length) linhas.push(curtos.join("\\qquad\n") + "\\par");
    curtos = [];
  }
  for (const [titulo, valor] of campos) {
    const campo = "\\textbf{" + titulo + "}\\enspace " + valor;
    if (["Função", "Funções", "Derivada", "Solução exata de referência", "Inicialização de Adams",
      "Valores iniciais informados"].includes(titulo)) {
      concluirLinha();
      linhas.push(campo + "\\par");
    } else {
      curtos.push(campo);
    }
  }
  concluirLinha();
  return linhas;
}

// Para escrever "=" precisamos confirmar a conta com os decimais impressos.
// A escala é fixa e as operações são limitadas. Na dúvida, usamos aproximação.
const escalaLatex = 10n ** 12n;
function decimalLatex(texto) {
  const partes = /^(-?\d{1,12})(?:\.(\d{1,12}))?$/.exec(texto);
  return partes ? BigInt(partes[1] + (partes[2] ?? "").padEnd(12, "0")) : null;
}

function valorSemArredondar(valor) {
  const texto = numeroParaExportar(valor);
  return Number(texto) === valor ? decimalLatex(texto) : null;
}

function mediaExataLatex([, a, b, p]) {
  const [inicio, fim, meio] = [a, b, p].map(valorSemArredondar);
  return inicio !== null && fim !== null && meio !== null && inicio + fim === 2n * meio;
}

function avaliacaoExataLatex(expressao, argumento, resultado) {
  const x = valorSemArredondar(argumento);
  const esperado = valorSemArredondar(resultado);
  if (!expressao || x === null || esperado === null) return false;
  const unidade = escalaLatex;
  const dividir = (a, b) => b !== 0n && a % b === 0n ? a / b : null;
  try {
    return expressaoDoQuadro(expressao, {
      grupo: valor => valor,
      numero: decimalLatex,
      simbolo: nome => nome === "x" ? x : null,
      indice: () => null,
      unario: (op, a) => a === null || op === "+" ? a : -a,
      binario(op, a, b) {
        if (a === null || b === null) return null;
        if (op === "+") return a + b;
        if (op === "−") return a - b;
        if (op === "/") return dividir(a * unidade, b);
        if (a > unidade ** 2n || a < -(unidade ** 2n)) return null;
        if (op === "·") return dividir(a * b, unidade);
        if (op === "^" && b % unidade === 0n && b >= unidade && b <= 10n * unidade) {
          const n = b / unidade;
          return dividir(a ** n, unidade ** (n - 1n));
        }
        return null;
      },
      chamada(nome, args) {
        if (args.length !== 1) return null;
        const [a] = args;
        if (a === 0n && ["sqrt", "sin", "sen", "tan"].includes(nome)) return 0n;
        if (a === 0n && ["cos", "exp"].includes(nome)) return unidade;
        if (a === unidade && ["ln", "log"].includes(nome)) return 0n;
        if (a === unidade && nome === "sqrt") return unidade;
        return null;
      },
    }) === esperado;
  } catch (erro) {
    if (erro instanceof SyntaxError || erro instanceof RangeError) return false;
    throw erro;
  }
}

function iteracaoBissecaoLatex(resultado, indice, precisao) {
  const [i, a, b, p, fp] = resultado.linhas[indice];
  const fa = resultado.quadro.etapas?.[indice]?.[0];
  const proxima = resultado.linhas[indice + 1];
  const ponto = "p_{" + i + "}";
  const numero = x => valorEmLatex(x, precisao);
  const soma = numero(a) + (b < 0 ? " - " : " + ") + numero(Math.abs(b));
  const sinal = mediaExataLatex(resultado.linhas[indice]) ? "=" : "\\approx";
  const linhas = [
    "\\begin{align*}",
    "  " + ponto + " &" + sinal + " \\frac{" + soma + "}{2} " + sinal + " " + numero(p),
    "\\end{align*}",
  ];
  // A expressão completa está nos dados. Evite repeti-la se ocupar mais de uma linha.
  const valor = precisao ? numeroDaTabela(p, precisao) : numeroParaExportar(p);
  const expressao = resultado.quadro.expressoes[0];
  const substituicao = expressao.replace(/\bx\b/g, p < 0 ? "(" + valor + ")" : valor);
  const avaliar = (x, fx) => (avaliacaoExataLatex(expressao, x, fx) ? " = " : " \\approx ") + valorEmLatex(fx);
  const avaliacoes = [];
  if (fa != null) avaliacoes.push("f(" + numero(a) + ")" + avaliar(a, fa));
  avaliacoes.push("f(" + numero(p) + ")" + (substituicao.length <= 26 ? " = " + expressaoEmLatex(substituicao) : "") +
    avaliar(p, fp));
  // O LaTeX pode quebrar no espaço entre as avaliações, mantendo cada conta inteira.
  linhas.push("\\begingroup\\raggedright",
    avaliacoes.map(conta => "  \\mbox{\\(" + conta + "\\)}").join("\\qquad\n"),
    "\\par");
  if (proxima) {
    const sinais = proxima[1] === a ? "sinais opostos" : "o mesmo sinal";
    linhas.push("\\(f(a)\\) e \\(f(" + ponto + ")\\) têm " + sinais +
      ". O próximo intervalo é \\(" + intervaloEmLatex(proxima[1], proxima[2], precisao) + "\\).\\par");
  }
  linhas.push("\\endgroup");
  return linhas;
}

const colunasExportacaoLatex = {
  "p anterior": "p_{i-1}", "pᵢ": "p_i", "f(pᵢ)": "f(p_i)", "(b − a)/2": "\\frac{b-a}{2}",
  "|pᵢ − pᵢ₋₁|": "\\lvert p_i-p_{i-1}\\rvert", "y ≈ w": "y\\approx w",
};

function gruposDaTabelaEmLatex(resultado, raiz, precisao) {
  const colunas = resultado.colunas.map((coluna, indice) => ({
    cabecalho: coluna === "i" ? "\\textbf{" + (raiz ? "Iteração" : "Passo") + "}"
      : "\\(" + (colunasExportacaoLatex[coluna] ?? expressaoEmLatex(coluna)) + "\\)",
    valor: (linha) => linha[indice],
    precisao: indice >= 1 && indice <= 3 ? precisao : 0,
  }));
  if (precisao) {
    // Separe os intervalos e os resíduos sem perder a iteração de referência.
    return [colunas.slice(0, 4), [colunas[0], ...colunas.slice(3)]];
  }
  const fixas = colunas.slice(0, 2);
  const exatos = resultado.valores_exatos;
  if (exatos) return colunas.slice(2).map((coluna, i) => [
    ...fixas, coluna,
    {cabecalho: "\\textbf{Valor exato}", valor: (_, indice) => exatos[indice][i]},
    {cabecalho: "\\textbf{Erro absoluto}", valor: (linha, indice) => Math.abs(linha[i + 2] - exatos[indice][i])},
  ]);
  if (colunas.length <= 6) return [colunas];

  const grupos = [];
  for (let inicio = 2; inicio < colunas.length; inicio += 4) {
    grupos.push([...fixas, ...colunas.slice(inicio, inicio + 4)]);
  }
  return grupos;
}

async function gerarLatex({resultado, dados = {}, exercicio, variacao, modo = "ambos", escopo = "todos", passo, progresso}) {
  const chave = dados.metodo ?? resultado.metodo;
  const titulo = titulosExportacaoLatex[chave] ?? resultado.metodo;
  const raiz = chave === "bissecao" || chave === "newton";
  const sistema = chave === "sistemas";
  const tabela = modo === "tabela" || modo === "ambos";
  const resolucao = modo === "resolucao" || modo === "ambos";
  const {linhas, colunas} = resultado;
  const indices = linhas.length ? linhas.map((_, indice) => indice) : [-1];
  const atual = Number.isInteger(passo) && indices.includes(passo) ? passo : indices.at(-1);
  const passos = !resolucao ? [] : escopo === "atual" ? [atual] : indices;
  const componentes = sistema ? resultado.quadro?.expressoes.length ?? colunas.length - 2 : 1;
  const precisao = chave === "bissecao" ? precisaoBissecao(linhas) : 0;
  const grupos = tabela ? gruposDaTabelaEmLatex(resultado, raiz, precisao) : [];
  const total = linhas.length * grupos.length + passos.length * componentes;
  let feitos = 0;
  let ultimoProgresso = 0;
  async function pausarLote() {
    const percentual = Math.floor((100 * feitos) / total);
    if (percentual > ultimoProgresso) progresso?.(percentual);
    ultimoProgresso = percentual;
    await new Promise((continuar) => setTimeout(continuar, 0));
  }

  progresso?.(0);
  const partes = [
    "% Métodos Numéricos",
    "\\documentclass[12pt,a4paper,fleqn]{article}",
    "",
    "% Idioma, fórmulas e tabela",
    "\\usepackage[T1]{fontenc}",
    "\\usepackage[utf8]{inputenc}",
    "\\usepackage{lmodern}",
    "\\usepackage[brazil]{babel}",
    "\\usepackage{amsmath,amssymb}",
    "\\usepackage{booktabs,longtable}",
    "\\usepackage{xcolor,titlesec,needspace}",
    "\\usepackage[a4paper,hmargin=22mm,top=18mm,bottom=22mm,footskip=11mm]{geometry}",
    "",
    "% Apresentação",
    "\\definecolor{AzulCalculo}{HTML}{163D69}",
    "\\definecolor{Secundario}{HTML}{46596D}",
    "\\linespread{1.12}",
    "\\titleformat{\\section}{\\large\\sffamily\\bfseries\\color{AzulCalculo}}{}{0pt}{}",
    "\\titleformat{\\subsection}{\\normalsize\\sffamily\\bfseries}{}{0pt}{}",
    "\\titlespacing*{\\section}{0pt}{11pt plus 2pt minus 2pt}{4pt}",
    "\\titlespacing*{\\subsection}{0pt}{7pt plus 1pt}{2pt}",
    "\\setlength{\\parindent}{0pt}",
    "\\setlength{\\emergencystretch}{2em}",
    "\\setlength{\\mathindent}{0pt}",
    "\\setlength{\\jot}{4pt}",
    "\\allowdisplaybreaks[1]",
    "\\raggedbottom",
    "\\widowpenalty=10000",
    "\\clubpenalty=10000",
    "\\setlength{\\LTpre}{4pt}",
    "\\setlength{\\LTpost}{4pt}",
    "",
    "\\begin{document}",
    "\\setlength{\\abovedisplayskip}{5pt plus 2pt}",
    "\\setlength{\\belowdisplayskip}{5pt plus 2pt}",
    "\\setlength{\\abovedisplayshortskip}{3pt plus 2pt}",
    "\\setlength{\\belowdisplayshortskip}{4pt plus 2pt}",
    "",
    "{\\sffamily\\color{AzulCalculo}",
    "  \\small\\bfseries MÉTODOS NUMÉRICOS\\par",
    "  \\LARGE " + escaparTextoLatex(titulo) + "\\par",
    "  \\vspace{4pt}\\hrule height 0.8pt",
    "}",
    "",
  ];

  if (exercicio) {
    const nome = exercicio.id?.startsWith("acervo-") && exercicio.enunciado_latex
      ? exercicio.origem?.item ?? exercicio.nome
      : exercicio.nome ?? exercicio.titulo;
    partes.push("% Enunciado e referência", "\\section*{Enunciado}", "");
    if (nome) partes.push("\\textbf{" + escaparTextoLatex(String(nome).replace(/\s+/g, " ")) + "}\\par");
    if (exercicio.enunciado_latex) partes.push(enunciadoEmLatex(exercicio.enunciado_latex), "");
    const fonte = referenciaEmLatex(exercicio, nome !== exercicio.origem?.item);
    if (fonte) partes.push("\\smallskip", "{\\footnotesize\\color{Secundario}" + fonte + ".\\par}", "");
    const nota = exercicio.anotacoes ?? exercicio.observacao ?? exercicio.nota;
    if (nota) partes.push("\\textbf{Observação.} " + escaparTextoLatex(nota) + "\\par", "");
    if (variacao) partes.push("\\textbf{Variação do exercício.} Os dados utilizados constam na seção seguinte.\\par", "");
  }
  partes.push("% Dados usados no cálculo", "\\section*{Dados do cálculo}", "");
  partes.push("\\begingroup\\raggedright", ...valoresUsadosEmLatex(resultado, dados, chave, precisao), "\\endgroup");
  const versao = resultado.versao ?? dados.versao;
  if (versao) partes.push("\\textbf{Versão da calculadora} " + escaparTextoLatex(versao) + "\\par");
  partes.push("");
  const detalhes = resultado.detalhes ?? {};
  const funcao = resultado.quadro?.expressoes?.[0];
  const residuoExato = raiz && detalhes.residuo !== undefined &&
    avaliacaoExataLatex(funcao, resultado.resultado[0], detalhes.residuo);
  // Um zero em ponto flutuante não prova que o decimal impresso seja raiz.
  const raizExata = resultado.estado === "exata" && detalhes.residuo === 0 && residuoExato;

  if (resolucao) {
    partes.push("% Desenvolvimento passo a passo", "\\Needspace{8\\baselineskip}", "\\section*{Resolução}", "");
    if (!resultado.quadro) partes.push("A resolução não está disponível para este cálculo.", "");
    const quadro = {...resultado, metodo: chave, h: detalhes.h ?? resultado.h};
    for (const indice of resultado.quadro ? passos : []) {
      const rotulo = indice < 0 ? "Verificação inicial" : (raiz ? "Iteração " : "Passo ") + linhas[indice][0];
      for (let componente = 0; componente < componentes; componente++) {
        if (sistema) partes.push("\\begin{minipage}{\\linewidth}");
        else partes.push("\\Needspace{6\\baselineskip}");
        if (componente === 0) partes.push("\\subsection*{" + escaparTextoLatex(rotulo) + "}", "");
        if (sistema) partes.push("\\textbf{Componente \\(y_{" + (componente + 1) + "}\\)}");
        if (chave === "bissecao" && indice >= 0) {
          partes.push(...iteracaoBissecaoLatex(quadro, indice, precisao), "");
        } else {
          const linhasDoPasso = linhasDoQuadro(quadro, indice, componente, numeroParaExportar,
            {reutilizarEtapas: true, raizExata});
          const definicoes = chave === "newton" && indice >= 0 ? 2 : 1;
          partes.push(...contasEmLatex(linhasDoPasso.slice(definicoes)), "");
        }
        if (sistema) partes.push("\\end{minipage}\\par\\smallskip", "");
        if (++feitos % 32 === 0 && feitos < total) await pausarLote();
      }
    }
  }

  partes.push("% Resultado", "\\Needspace{5\\baselineskip}", "\\section*{Resultado}", "");
  const resultados = resultado.resultado.map((valor, i) => {
    const rotulo = resultado.rotulos?.[i] ?? (raiz ? "Raiz" : sistema ? "y" + (i + 1) : "y");
    if (chave === "bissecao" && linhas.length && mediaExataLatex(linhas.at(-1))) {
      return (raizExata ? "x = " : "x \\approx ") + expressaoEmLatex(rotulo) + " = " + valorEmLatex(valor, precisao);
    }
    const igualdade = raizExata ? " = " : "\\approx ";
    return expressaoEmLatex(rotulo) + igualdade + valorEmLatex(valor, precisao);
  });
  if (resultados.length === 1) partes.push("{\\large\\color{AzulCalculo}\\(" + resultados[0] + "\\)}");
  else partes.push("{\\color{AzulCalculo}", resultados.map(valor => "\\(" + valor + "\\)").join("\\qquad\n"), "\\par}");
  if (raiz) {
    const resumo = [];
    if (detalhes.iteracoes !== undefined) resumo.push(escaparTextoLatex(detalhes.iteracoes) + (detalhes.iteracoes === 1 ? " iteração" : " iterações"));
    if (detalhes.residuo !== undefined) {
      resumo.push("Resíduo \\(f(p) " + (residuoExato ? "= " : "\\approx ") + valorEmLatex(detalhes.residuo) + "\\)");
    }
    if (resumo.length) partes.push("\\quad " + resumo.join("\\quad "));
  }
  partes.push("\\par", "");

  if (tabela) {
    const reserva = 6 + Math.min(6, linhas.length);
    partes.push("% Tabela de valores calculados", "\\Needspace{" + reserva + "\\baselineskip}", "\\section*{Tabela}", "");
    if (!linhas.length) partes.push("Nenhuma iteração foi necessária.", "");
    for (const grupo of linhas.length ? grupos : []) {
      // No artigo de 12 pt, footnotesize mantém as seis colunas em 10 pt.
      const larga = grupo.length === 6 || precisao > 0;
      const cabecalho = "  " + grupo.map((coluna) => coluna.cabecalho).join(" & ") + " \\\\";
      partes.push(
        "\\begingroup", larga ? "\\footnotesize" : "\\small",
        "\\setlength{\\LTleft}{0pt}", "\\setlength{\\LTright}{0pt}",
        "\\setlength{\\tabcolsep}{" + (larga ? 2 : 3) + "pt}", "\\renewcommand{\\arraystretch}{1.17}",
        "\\begin{longtable}{@{\\extracolsep{\\fill}}" + "r".repeat(grupo.length) + "@{}}",
        "  \\toprule", cabecalho, "  \\midrule", "  \\endfirsthead", "",
        "  \\toprule", cabecalho, "  \\midrule", "  \\endhead",
        "  \\bottomrule", "  \\endfoot", ""
      );
      for (const [indice, linha] of linhas.entries()) {
        const celulas = grupo.map((coluna) => celulaEmLatex(coluna.valor(linha, indice), coluna.precisao));
        const unir = indice < linhas.length - 1 && (linhas.length <= 6 || indice === linhas.length - 2);
        partes.push("  " + celulas.join(" & ") + " \\\\" + (unir ? "*" : ""));
        if (++feitos % 32 === 0 && feitos < total) await pausarLote();
      }
      partes.push("\\end{longtable}", "\\endgroup", "");
    }
  }

  partes.push("\\end{document}", "");
  const documento = partes.join("\n");
  progresso?.(100);
  return documento;
}
