"use strict";

const assert = require("node:assert/strict");
const {spawnSync} = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const projeto = path.resolve(__dirname, "..");
const windowsLauncher = process.platform === "win32" && !process.env.METODOS_TEST_PYTHON;
const python = process.env.METODOS_TEST_PYTHON || (windowsLauncher ? "py" : "python3");
const casos = {
  micro: {metodo: "bissecao", funcao: "x-0.0000000123456789",
    a: "0.000000012345678", b: "0.00000001234568", tolerancia: "1e-16"},
  composta: {metodo: "newton", funcao: "x^3+sin(2*x^2)*cos(2*x^2)*exp(2*x^2)-1", p0: "0.5"},
  estreito: {metodo: "bissecao", funcao: "x-0.000123456789",
    a: "0.00012345678", b: "0.0001234568", tolerancia: "1e-12"},
  derivadaLonga: {metodo: "newton", funcao: "x^3-cos(x)+x*sin(x)",
    p0: "1.3", criterio: "iteracoes", iteracoes: "4"},
  tempoFinal: {metodo: "euler", funcao: "1000000", a: "1", b: "1.000001",
    h: "0.000001", alfa: "0", exata: "1000000*(t-1)", comparar: true},
  cancelamento: {metodo: "bissecao", funcao: "x^3-3x^2+3x-1", a: "0", b: "2.000004", tolerancia: "10^-6"},
  terco: {metodo: "bissecao", funcao: "x-1/3", a: "0", b: "2/3"},
  tercoExtremo: {metodo: "bissecao", funcao: "x-1/3", a: "1/3", b: "1"},
  tercoNewton: {metodo: "newton", funcao: "x-1/3", p0: "1/3"},
  meioExato: {metodo: "bissecao", funcao: "x-1", a: "0", b: "2"},
  negativo: {metodo: "bissecao", funcao: "x^2-2", a: "-2", b: "-1"},
  radical: {metodo: "bissecao", funcao: "sqrt(x)-cos(x)", a: "0", b: "1"},
  pequeno: {metodo: "bissecao", funcao: "x-0.00001", a: "0", b: "1"},
  menor: {metodo: "bissecao", funcao: "x-0.000005", a: "0", b: "1"},
  precisao: {metodo: "bissecao", funcao: "x^2-2", a: "1", b: "2", criterio: "tolerancia", tolerancia: "10^-6"},
  produto: {metodo: "bissecao", funcao: "3*(x+1)*(x-1/2)*(x-1)", a: "-2", b: "1.5", criterio: "iteracoes", iteracoes: "3"},
  bissecao: {metodo: "bissecao", funcao: "sqrt(x)-cos(x)", a: "0", b: "1", criterio: "iteracoes", iteracoes: "3"},
  newton: {metodo: "newton", funcao: "x^2-2", p0: "1.5", criterio: "iteracoes", iteracoes: "2"},
  euler: {metodo: "euler", funcao: "y", a: "0", b: "1", h: "0.25", alfa: "1"},
  ponto_medio: {metodo: "ponto_medio", funcao: "t+y", a: "0", b: "1", h: "0.25", alfa: "1"},
  euler_modificado: {metodo: "euler_modificado", funcao: "t+y", a: "0", b: "1", h: "0.25", alfa: "1"},
  rk4: {metodo: "rk4", funcao: "y", a: "0", b: "1", h: "0.25", alfa: "1"},
  sistemas: {metodo: "sistemas", funcao: "y2\n-y1", a: "0", b: "1", h: "0.25", alfa: "1; 0"},
  adams: {metodo: "adams", funcao: "y", a: "0", b: "1", h: "0.25", alfa: "1"},
  extremo: {metodo: "bissecao", funcao: "x-1", a: "1", b: "2"},
  longo: {metodo: "euler", funcao: "0", a: "0", b: "1", h: "0.002", alfa: "1e-8"},
  comparacao: {metodo: "euler", funcao: "2*t", a: "0", b: "1", h: "0.5", alfa: "1", exata: "t^2+1", comparar: true},
  largo: {
    metodo: "sistemas", funcao: Array(20).fill("0").join("\n"), a: "0", b: "1", h: "1",
    alfa: Array.from({length: 20}, (_, i) => i + 1).join("; "),
  },
};
const calculo = spawnSync(python, [...(windowsLauncher ? ["-3"] : []), "-B", "-c", [
  "import json, os, sys",
  "sys.path.insert(0, os.getcwd())",
  "from calculadora import calcular",
  "casos = json.loads(sys.stdin.buffer.read())",
  "print(json.dumps({chave: calcular(dict(dados, quadro=True)) for chave, dados in casos.items()}))",
].join("\n")], {cwd: projeto, input: JSON.stringify(casos), encoding: "utf8"});
assert.equal(calculo.status, 0, (calculo.error?.message ?? calculo.stderr) +
  "\nDefina METODOS_TEST_PYTHON se o executável Python estiver fora do PATH.");
const resultados = JSON.parse(calculo.stdout);

const navegador = vm.createContext({setTimeout});
for (const arquivo of ["quadro.js", "notacao-quadro.js", "latex.js", "exportacao-latex.js"]) {
  const caminho = path.join(projeto, "web", arquivo);
  if (fs.existsSync(caminho)) vm.runInContext(fs.readFileSync(caminho, "utf8"), navegador, {filename: arquivo});
}
const tex = String.raw;

async function exportar(caso, sobrescrever = {}) {
  assert.equal(typeof navegador.gerarLatex, "function", "a página expõe gerarLatex");
  return navegador.gerarLatex({
    resultado: resultados[caso], dados: casos[caso], modo: "ambos", escopo: "todos", ...sobrescrever,
  });
}

function guardar(nome, documento) {
  if (!process.env.LATEX_TEST_OUTPUT) return;
  fs.mkdirSync(process.env.LATEX_TEST_OUTPUT, {recursive: true});
  fs.writeFileSync(path.join(process.env.LATEX_TEST_OUTPUT, nome + ".tex"), documento, "utf8");
}

const metodos = [
  ["bissecao", "Bisseção", 3, tex`\sqrt{0{,}5}`],
  ["newton", "Newton", 2, tex`f^{\prime}`],
  ["euler", "Euler", 5, /w_\{4\} &= .*\n +&\\approx 2\{,\}44140625/],
  ["ponto_medio", "Ponto médio", 5, tex`k_{2}`],
  ["euler_modificado", "Euler modificado", 5, tex`k_{2}`],
  ["rk4", "Runge-Kutta", 5, tex`k_{4}`],
  ["sistemas", "Runge-Kutta", 5, /k_\{1\} &=/],
  ["adams", "Adams-Bashforth", 5, /55\s*\\cdot/],
];

for (const [chave, nome, linhas, formula] of metodos) {
  test(`${chave} inclui dados, resultado, todas as linhas e as etapas do método`, async () => {
    const documento = await exportar(chave);
    assert.match(documento, /^\\documentclass/m);
    assert.ok(documento.trimEnd().endsWith(tex`\end{document}`));
    assert.ok(documento.includes(nome));
    assert.ok(documento.includes(tex`\section*{Dados do cálculo}`));
    assert.ok(documento.includes(tex`\section*{Resultado}`));
    assert.equal([...documento.matchAll(/^\s*\\\(\d+\\\) &/gm)].length, linhas);
    const resolucao = documento.split(tex`\section*{Resolução}`)[1];
    assert.ok(resolucao);
    assert.ok(typeof formula === "string" ? resolucao.includes(formula) : formula.test(resolucao));
    guardar(chave, documento);
  });
}

test("organiza a bisseção em blocos alinhados e mantém a função nos dados", async () => {
  const documento = await exportar("bissecao", {
    exercicio: {
      id: "acervo-bissecao-01",
      nome: "Exercício 1 · √x − cos(x) · p₃",
      origem: {tipo: "notas_de_aula", item: "Exercício 1", pagina_impressa: 12},
      enunciado_latex: "Calcule $p_3$.",
    },
  });
  assert.match(documento, /^% Enunciado e referência$/m);
  assert.match(documento, /\\section\*\{Enunciado\}/);
  assert.doesNotMatch(documento, /\\surd/);
  const [, resolucao] = documento.split("\\section*{Resolução}");
  assert.equal((resolucao.match(/\\begin\{align\*\}/g) ?? []).length, 3);
  assert.doesNotMatch(resolucao, /f\(x\)\s*=?\s*\\sqrt/);
  assert.match(resolucao, /^  p_\{3\} &= \\frac\{/m);
  assert.match(resolucao, /^  p_\{3\} &= .* = 0\{,\}625/m);
  assert.match(documento, /^  \\toprule/m);
  guardar("bissecao-ficha", documento);
});

test("a bisseção distingue a média exata, a avaliação arredondada e a estimativa da raiz", async () => {
  const documento = await exportar("bissecao");
  assert.ok(documento.includes("p_{1} &= \\frac{0 + 1}{2} = 0{,}5"));
  assert.ok(documento.includes("f(0) = -1"));
  assert.match(documento, /f\(0\{,\}5\) = .*\\approx -0\{,\}1704757807/);
  assert.ok(documento.includes("x \\approx p_{3} = 0{,}625"));
  const polinomio = await exportar("precisao");
  assert.ok(polinomio.includes("f(1{,}5) = {1{,}5}^{2} - 2 = 0{,}25"));
  assert.match(polinomio, /p_\{19\} &\\approx \\frac.*\\approx/);
  assert.ok((await exportar("extremo")).includes("Resíduo \\(f(p) = 0\\)"));
});

test("um zero em ponto flutuante não prova que o ponto médio é raiz", async () => {
  const real = resultados.cancelamento;
  guardar("cancelamento", await exportar("cancelamento"));
  const anterior = {...real, estado: "exata", resultado: [1.000002], rotulos: ["p1"],
    detalhes: {...real.detalhes, iteracoes: 1, residuo: 0},
    linhas: [[1, 0, 2.000004, 1.000002, 0, 1.000002]]};
  const documento = await exportar("cancelamento", {resultado: anterior});
  assert.ok(documento.includes("x \\approx p_{1} = 1{,}000002"));
  assert.ok(documento.includes("f(p) \\approx 0"));
  assert.ok((await exportar("meioExato")).includes("x = p_{1} = 1"));
});

test("o decimal impresso de um terço é uma aproximação mesmo com resíduo numérico zero", async () => {
  for (const caso of ["terco", "tercoExtremo", "tercoNewton"]) {
    const documento = await exportar(caso);
    guardar(caso, documento);
    const resumo = documento.split("\\section*{Resultado}")[1].split("% Tabela")[0];
    assert.match(resumo, /\\approx 0\{,\}33333333333/);
    assert.doesNotMatch(documento, /(?:Raiz|p_\{\d+\}) &?= 0\{,\}33333333333|= 0(?:\\\)|$)/m);
  }
});

test("a tabela de bisseção conserva todas as linhas com números negativos e muito pequenos", async () => {
  for (const caso of ["negativo", "radical", "pequeno", "menor"]) {
    const documento = await exportar(caso);
    guardar(caso, documento);
    const tabela = documento.split("\\section*{Tabela}")[1];
    assert.equal([...tabela.matchAll(/^\s*\\\(\d+\\\) &/gm)].length, resultados[caso].linhas.length);
    assert.ok(tabela.includes("\\endhead"));
    assert.match(tabela, /3\{,\}814697\\cdot 10\^\{-6\}/);
    assert.doesNotMatch(tabela, /0\{,\}000003814697/);
  }
});

test("a tabela distingue os extremos e o ponto médio em intervalos estreitos", async () => {
  const tabela = (await exportar("estreito")).split("\\section*{Tabela}")[1];
  const linhas = tabela.split("\\end{longtable}")[0].split("\n").filter(l => /^\s*\\\(\d+\\\) &/.test(l));
  assert.equal(linhas.length, 5);
  const ler = celula => Number(celula.split("\\)")[0].replace("\\(", "").replace("{,}", ".")
    .replace(/\\cdot 10\^\{(-?\d+)\}/, "e$1"));
  const pontos = linhas.map((linha, i) => {
    const [a, b, p] = linha.split(" & ").slice(1, 4).map(ler);
    assert.ok(a < p && p < b, linha);
    const meiaLargura = resultados.estreito.linhas[i][5];
    assert.ok(Math.abs((b - a) / 2 - meiaLargura) < meiaLargura / 100);
    assert.ok(Math.abs(p - resultados.estreito.linhas[i][3]) < meiaLargura / 100);
    return p;
  });
  assert.equal(new Set(pontos).size, 5);
});

test("Newton mantém a derivada nos dados e evita repetir substituições extensas", async () => {
  const [dados, passos] = (await exportar("derivadaLonga")).split("\\section*{Resolução}");
  assert.match(dados, /Derivada.*\\cos/);
  assert.equal((passos.match(/f\^\{\\prime\}/g) ?? []).length, 4);
  assert.match(passos, /f\^\{\\prime\}.*&\\approx/);
});

test("o resultado de Euler identifica o instante final da tabela", async () => {
  const resultado = (await exportar("tempoFinal")).split("\\section*{Resultado}")[1].split("% Tabela")[0];
  assert.match(resultado, /y.*1\{,\}000001.*\\approx/);
});

test("intervalo, etapas e resumo preservam a precisão da tabela", async () => {
  const doc = await exportar("micro");
  const [dados, passos] = doc.split("\\section*{Resolução}");
  assert.ok(dados.includes("1{,}2345678\\cdot 10^{-8}"));
  const [contas, resumo] = passos.split("\\section*{Resultado}");
  const tabela = resumo.split("\\section*{Tabela}")[1];
  for (const linha of resultados.micro.linhas) {
    const p = navegador.numeroEmLatex(navegador.numeroDaTabela(linha[3], 11));
    assert.ok(contas.includes(p) && tabela.includes(p));
  }
  assert.ok(resumo.split("% Tabela")[0].includes("1{,}2345678938\\cdot 10^{-8}"));
});

test("a derivada composta permite quebras dentro dos produtos", async () => {
  const dados = (await exportar("composta")).split("\\section*{Resolução}")[0];
  const derivada = dados.split("\\textbf{Derivada}")[1].split("\\par")[0];
  assert.match(derivada, /\\cos/);
  assert.match(derivada, /\\allowbreak/);
});

if (process.env.LATEX_TEST_COMPILE === "1") {
  test("os casos personalizados cabem no A4 ao compilar com Tectonic", async () => {
    const pasta = process.env.LATEX_TEST_OUTPUT;
    assert.ok(pasta, "Defina LATEX_TEST_OUTPUT para guardar os arquivos compilados.");
    for (const caso of ["precisao", "negativo", "radical", "pequeno", "menor", "cancelamento", "terco",
                        "derivadaLonga", "estreito", "tempoFinal", "micro", "composta"]) {
      guardar(caso, await exportar(caso));
      const compilacao = spawnSync("tectonic", ["--only-cached", "--keep-logs", caso + ".tex"],
        {cwd: pasta, encoding: "utf8", timeout: 30000});
      assert.equal(compilacao.status, 0, compilacao.error?.message ?? compilacao.stderr);
      const log = fs.readFileSync(path.join(pasta, caso + ".log"), "utf8");
      const excesso = log.split("\n").filter(linha => /Overfull|Missing character/.test(linha));
      assert.deepEqual(excesso, [], caso + " ultrapassou a margem ou perdeu caracteres");
    }
  });
}

test("a bisseção por tolerância permite quebrar a linha entre as duas avaliações", async () => {
  const documento = await exportar("precisao");
  guardar("precisao", documento);
  const trecho = documento.split("\\subsection*{Iteração 19}")[1].split("\\subsection*")[0];
  assert.match(trecho, /p_\{19\} &\\approx \\frac/);
  const avaliacoes = trecho.split("\\end{align*}")[1];
  assert.equal((avaliacoes.match(/\\mbox\{\\\(f\(1\{,\}\d+\).*\\approx/g) ?? []).length, 2);
  assert.ok(avaliacoes.includes("\\qquad\n"));
});

test("folha A4 do exercício 2a mantém sinais e intervalos em notação matemática", async () => {
  const documento = await exportar("produto", {exercicio: {
    nome: "Exercício 2a", enunciado_latex: "Procure a raiz em $[-2;1,5]$.",
  }});
  assert.match(documento, /12pt,a4paper/);
  assert.ok(documento.includes(tex`\frac{-2 - 0{,}25}{2}`));
  assert.ok(documento.includes("x \\approx p_{3} = -0{,}6875"));
  assert.ok(documento.includes(tex`[-1{,}125;\,-0{,}25]`));
  assert.doesNotMatch(documento, /f\(p\d\)|\+ -/);
  assert.ok(documento.includes(tex`\endhead`));
  guardar("produto", documento);
});

test("a resolução do passo selecionado inclui todas as componentes do sistema", async () => {
  const documento = await exportar("sistemas", {modo: "resolucao", escopo: "atual", passo: 2});
  assert.doesNotMatch(documento, /\\begin\{longtable\}/);
  assert.deepEqual([...documento.matchAll(/\\subsection\*\{Passo (\d+)\}/g)].map((partes) => partes[1]), ["2"]);
  assert.match(documento, /Componente .*y_\{1\}/);
  assert.match(documento, /Componente .*y_\{2\}/);
  assert.match(documento, /f_\{1\} = y_\{2\}/);
  assert.match(documento, /\\frac\{k_\{1\} \+ 2 \\cdot k_\{2\} \+ 2 \\cdot k_\{3\} \+ k_\{4\}\}\{6\}/);
  guardar("sistemas-passo", documento);
});

test("Adams-Bashforth calcula as inclinações e as reutiliza na atualização", async () => {
  const documento = await exportar("adams", {modo: "resolucao", escopo: "atual", passo: 4});
  assert.match(documento, /f_\{3\} &= 2\{,\}1169580259/);
  assert.match(documento, /55 \\cdot f_\{3\} - 59 \\cdot f_\{2\}/);
});

test("raiz no extremo sai na tabela vazia e na resolução do passo inicial", async () => {
  const documento = await exportar("extremo", {escopo: "atual", passo: -1});
  assert.match(documento, /Raiz.*(?:=|\\approx) 1/);
  assert.match(documento, /f.*1.*-.*1\s*=\s*0/);
  assert.match(documento, /Nenhuma iteração/);
  guardar("extremo", documento);
});

test("preserva o enunciado, escapa texto e identifica a variação calculada", async () => {
  const exercicio = {
    nome: "Questão_3 · p₃ & 10% #1 $7 {a} \\ caminho ~ ^",
    enunciado_latex: tex`Aproxime $\sqrt{x}-\cos(x)$ com 50% de margem.

\[\frac{1}{2}\in[0;1]\]

Texto \(p_3\) e $$x^2$$. Inseguro $\input{arquivo}$ e incompleto $\frac{1}$.`,
    observacao: "Nota pessoal: 100% & acentuação.",
    origem: {tipo: "notas_de_aula", item: "Exercício 1", pagina_impressa: 12, pagina_no_pdf: [13]},
    fonte: {autor: "Ranon de Souza Gomes", titulo: "Notas de Aula", local: "Macapá", ano: 2026},
  };
  const documento = await exportar("bissecao", {modo: "tabela", exercicio, variacao: true});
  assert.match(documento, /Questão\\_3/);
  assert.match(documento, /\\& 10\\% \\#1 \\\$7 \\\{a\\\}/);
  assert.match(documento, /\\\(\\sqrt\{x\}-\\cos\s*\(x\)\\\)/);
  assert.ok(documento.includes(tex`\frac{1}{2}\in`));
  assert.match(documento, /50\\% de margem/);
  assert.match(documento, /Variação do exercício/);
  assert.match(documento, /Ranon de Souza Gomes/);
  assert.match(documento, /p\.~12/);
  assert.match(documento, /100\\% \\& acentuação/);
  assert.doesNotMatch(documento, /\\input\{/);
  assert.doesNotMatch(documento, /\\section\*\{Resolução\}/);
  guardar("variacao", documento);
});

test("cálculo longo produz todas as 501 linhas e cede execução entre os lotes", async () => {
  const progresso = [];
  let cedeu = false;
  setTimeout(() => { cedeu = true; }, 0);
  const documento = await exportar("longo", {modo: "tabela", progresso: (percentual) => progresso.push(percentual)});
  assert.equal([...documento.matchAll(/^\s*\\\(\d+\\\) &/gm)].length, 501);
  assert.ok(documento.includes(tex`1\cdot 10^{-8}`));
  assert.ok(documento.includes(tex`\endhead`));
  assert.ok(cedeu);
  assert.equal(progresso[0], 0);
  assert.ok(progresso.some((percentual) => percentual > 0 && percentual < 100));
  assert.equal(progresso.at(-1), 100);
  guardar("longo", documento);
});

test("tabela larga preserva as vinte componentes e as duas linhas calculadas", async () => {
  const documento = await exportar("largo", {modo: "tabela"});
  const tabelas = documento.split(tex`\begin{longtable}`).slice(1);
  assert.ok(tabelas.length > 1);
  assert.match(tabelas.at(-1), /y_\{20\}/);
  for (const tabela of tabelas) {
    assert.equal([...tabela.matchAll(/^\s*\\\([01]\\\) &/gm)].length, 2);
  }
  guardar("largo", documento);
});

test("tabela acompanha a solução exata e o erro nos tempos realmente calculados", async () => {
  const documento = await exportar("comparacao", {modo: "tabela"});
  assert.match(documento, /Valor exato/);
  assert.match(documento, /Erro absoluto/);
  assert.ok(documento.includes(tex`\(2\) & \(1\) & \(1{,}5\) & \(2\) & \(0{,}5\)`));
  guardar("comparacao", documento);
});
