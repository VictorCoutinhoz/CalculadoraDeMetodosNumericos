const {readFileSync} = require("node:fs");
const {join} = require("node:path");
const {strict: assert} = require("node:assert");
const {test} = require("node:test");
const {createContext, runInContext} = require("node:vm");

class Elemento {
  constructor(tag) {
    this.tag = tag;
    this.atributos = {};
    this.filhos = [];
  }
  append(...filhos) {
    this.filhos.push(...filhos);
  }
  replaceChildren(...filhos) {
    this.filhos = filhos;
  }
  setAttribute(chave, valor) {
    this.atributos[chave] = valor;
  }
  get textContent() {
    return this.filhos.map(no => typeof no === "string" ? no : no.textContent).join("");
  }
  encontrar(tag) {
    return this.filhos.flatMap(no => typeof no === "string" ? [] : [
      ...(no.tag === tag ? [no] : []), ...no.encontrar(tag)
    ]);
  }
}

function renderizar(texto) {
  const container = new Elemento("div");
  const context = createContext({container, texto, document: {
    createElementNS(namespace, tag) {
      assert.equal(namespace, "http://www.w3.org/1998/Math/MathML");
      return new Elemento(tag);
    },
    createDocumentFragment: () => new Elemento("fragment")
  }});
  for (const script of ["notacao-quadro.js", "latex.js"]) {
    runInContext(readFileSync(join(__dirname, "..", "web", script), "utf8"), context);
  }
  runInContext("renderizarEnunciado(container, texto)", context);
  return container;
}

test("combina texto e MathML em linha e em bloco", () => {
  const container = renderizar(String.raw`Teste $y_1'=\frac{1}{\sqrt{x}}$ e \(t\in[0;1]\).
\[x^{2}\le 1\]
$$h=0,5$$`);
  const formulas = container.encontrar("math");
  assert.equal(formulas.length, 4);
  assert.deepEqual(formulas.map(no => no.atributos.display), [undefined, undefined, "block", "block"]);
  assert.equal(formulas[0].encontrar("msubsup").length, 1);
  assert.equal(formulas[0].encontrar("mfrac").length, 1);
  assert.equal(formulas[0].encontrar("msqrt").length, 1);
  assert.equal(formulas[1].textContent, "t∈[0;1]");
  assert.equal(formulas[2].textContent, "x2≤1");
  assert.equal(formulas[3].textContent, "h=0,5");
});

test("dá espaço na raiz do enunciado sem remover os parênteses do radicando", () => {
  const container = renderizar("Determine $p_3$ de $\\sqrt{(x)}-\\cos(x)=0$.");
  const [raiz] = container.encontrar("msqrt");
  assert.equal(raiz.textContent, "(x)");
  assert.deepEqual(raiz.filhos.map(no => no.tag), ["mspace", "mrow", "mspace"]);
  const [inicio, fim] = raiz.encontrar("mspace");
  assert.equal(inicio.atributos.height, "0.55em");
  assert.ok(parseFloat(inicio.atributos.width) > 0 && parseFloat(fim.atributos.width) > 0);
});

test("mantém texto e comandos ainda indisponíveis como texto seguro", () => {
  const texto = String.raw`R\$10. <img src='x'>. $x$ $\desconhecido{y}$ e $em digitação`;
  const container = renderizar(texto);
  assert.equal(container.encontrar("math").length, 1);
  assert.equal(container.encontrar("img").length, 0);
  assert.equal(container.textContent, String.raw`R$10. <img src='x'>. x $\desconhecido{y}$ e $em digitação`);
});

test("renderiza todas as fórmulas dos enunciados do acervo", () => {
  const {exercicios} = JSON.parse(readFileSync(join(__dirname, "..", "dados", "catalogo.json"), "utf8"));
  const itens = Object.values(exercicios).flat();
  assert.equal(itens.length, 48);
  for (const {nome, enunciado_latex} of itens) {
    const quantidade = (enunciado_latex.match(/\$[^$]+\$/g) || []).length;
    assert.equal(renderizar(enunciado_latex).encontrar("math").length, quantidade, nome);
  }
});
