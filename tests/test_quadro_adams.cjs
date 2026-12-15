"use strict";

const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {join} = require("node:path");
const {test} = require("node:test");
const {createContext, runInContext} = require("node:vm");

const contexto = createContext({});
const caminho = join(__dirname, "..", "web", "quadro.js");
runInContext(readFileSync(caminho, "utf8"), contexto);

test("bisseção substitui em f(a) e mostra a metade usada na próxima iteração", () => {
  const resultado = {
    metodo: "bissecao",
    linhas: [[1, 1, 3, 2, 0.4], [2, 1, 2, 1.5, -0.1], [3, 1.5, 2, 1.75, 0.15]],
    quadro: {expressoes: ["x - 1.6"], etapas: [[-0.6], [-0.6], [-0.1]]},
  };
  const primeira = contexto.linhasDoQuadro(resultado, 0, 0, String);
  assert.ok(primeira.includes("f(1) = 1 - 1.6 ≈ -0.6"));
  assert.match(primeira.at(-1), /sinais opostos.*\[1; 2\]/);
  const segunda = contexto.linhasDoQuadro(resultado, 1, 0, String);
  assert.match(segunda.at(-1), /mesmo sinal.*\[1.5; 2\]/);

  delete resultado.quadro.etapas;
  assert.ok(contexto.linhasDoQuadro(resultado, 0, 0, String).includes("f(1) = 1 - 1.6"));
});

test("quadro de Adams mostra se o primeiro valor veio da solução exata ou foi informado", () => {
  const resultado = {
    metodo: "adams",
    inicio: "exata",
    linhas: [[0, 0, 1], [1, 0.25, 1.25]],
    quadro: {expressoes: ["1"], etapas: [null]},
  };
  const exata = contexto.linhasDoQuadro(resultado, 1, 0, String);
  assert.ok(exata.includes("w1 = y(0.25) ≈ 1.25"));
  assert.match(exata.at(-1), /solução exata/);

  resultado.inicio = "informar";
  const informado = contexto.linhasDoQuadro(resultado, 1, 0, String);
  assert.ok(informado.includes("w1 = 1.25 (valor inicial informado)"));
});
