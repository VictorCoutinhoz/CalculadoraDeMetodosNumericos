"use strict";

function linhasDoQuadro(result, index, component, format, {reutilizarEtapas = false, raizExata = false} = {}) {
  const {linhas, metodo, quadro} = result;

  function substituir(expression, names, args) {
    const replacements = new Map(names.map((name, i) => {
      const value = format(args[i]);
      return [name, args[i] < 0 ? "(" + value + ")" : value];
    }));
    return expression.replace(/\b[A-Za-z_]\w*\b/g, name => replacements.get(name) ?? name);
  }

  if (index < 0) {
    const [f] = quadro.expressoes;
    const [root] = result.resultado;
    const point = format(root);
    const evaluated = substituir(f, ["x"], [root]);
    const sinal = raizExata ? " = " : " ≈ ";
    return [
      "f(x) = " + f,
      "f(" + point + ") = " + evaluated + (evaluated === "0" ? "" : sinal + "0"),
      (metodo === "newton" ? "p0" : "Raiz") + sinal + point,
    ];
  }

  const [step, ...values] = linhas[index];
  if (metodo === "bissecao") {
    const [f] = quadro.expressoes;
    const [a, b, p, fp] = values.map(format);
    const fa = quadro.etapas?.[index]?.[0];
    const contaFa = "f(" + a + ") = " + substituir(f, ["x"], [values[0]]);
    const board = [
      "f(x) = " + f,
      "p" + step + " = (" + a + " + " + b + ") / 2",
      "p" + step + " ≈ " + p,
      contaFa + (fa == null ? "" : " ≈ " + format(fa)),
      "f(" + p + ") = " + substituir(f, ["x"], [values[2]]) + " ≈ " + fp,
    ];
    const next = linhas[index + 1];
    if (next) {
      board.push(next[1] === values[0]
        ? `f(a) e f(p${step}) têm sinais opostos. A próxima iteração usa [${a}; ${p}].`
        : `f(a) e f(p${step}) têm o mesmo sinal. A próxima iteração usa [${p}; ${b}].`);
    }
    return board;
  }

  if (metodo === "newton") {
    const [f, derivative] = quadro.expressoes;
    const [p0, p] = values.map(format);
    const [fp, dp] = quadro.etapas[index].map(format);
    function avaliar(nome, expressao, valor) {
      const inicio = nome + "(" + p0 + ")";
      const conta = substituir(expressao, ["x"], [values[0]]);
      // Na folha A4 a definição completa já aparece nos dados do cálculo.
      const extensa = reutilizarEtapas && inicio.length + conta.length > 51;
      return inicio + (extensa ? "" : " = " + conta) + " ≈ " + valor;
    }
    return [
      "f(x) = " + f,
      "f′(x) = " + derivative,
      avaliar("f", f, fp),
      avaliar("f′", derivative, dp),
      "p" + step + " = " + p0 + " − (" + fp + ") / (" + dp + ")",
      "p" + step + " ≈ " + p,
    ];
  }

  const system = metodo === "sistemas";
  const names = system ? ["t", ...quadro.expressoes.map((_, i) => "y" + (i + 1))] : ["t", "y"];
  const f = quadro.expressoes[component];
  const fName = system ? "f" + (component + 1) : "f";
  const wName = i => system ? `y[${component + 1},${i}]` : "w" + i;
  const point = (i, t, w, h) => `t${i} = ${format(t)}, ${wName(i)} = ${format(w)}, h = ${format(h)}`;
  const target = wName(step);
  const answer = target + " ≈ " + format(values[component + 1]);
  const board = [fName + "(" + names.join(", ") + ") = " + f];
  if (index === 0) return [...board, point(0, values[0], values[component + 1], result.h)];

  const stages = quadro.etapas[index - 1];
  if (!stages) {
    const value = format(values[component + 1]);
    if ((result.inicio ?? result.detalhes?.inicio) === "exata") {
      return [...board, target + " = y(" + format(values[0]) + ") ≈ " + value,
        "Valor inicial obtido da solução exata."];
    }
    return [...board, target + " = " + value + " (valor inicial informado)"];
  }
  const [, time, ...previous] = linhas[index - 1];
  const nextTime = values[0];
  const w = format(previous[component]);
  const seed = metodo === "adams" && index < 4;
  const h = seed ? (linhas[3][1] - linhas[0][1]) / 3 : result.h;
  const stepSize = format(h);
  board.push(point(step - 1, time, previous[component], h));
  if (seed) board.push("Inicialização com Runge-Kutta de 4ª ordem");

  function writeStage(label, args, value, incremental = false) {
    const expression = substituir(f, names, args);
    board.push(label + " = " + (incremental ? stepSize + " × (" + expression + ")" : expression) + " ≈ " + format(value));
  }

  let update;
  if (metodo === "euler") {
    const [slope] = stages;
    writeStage("f(" + [time, ...previous].map(format).join(", ") + ")", [time, ...previous], slope);
    update = stepSize + " × (" + format(slope) + ")";
  } else if (metodo === "ponto_medio" || metodo === "euler_modificado") {
    const [k1, k2] = stages;
    const middle = metodo === "ponto_medio";
    writeStage("k1", [time, previous[0]], k1);
    writeStage("k2", [middle ? time + h / 2 : nextTime, previous[0] + (middle ? h * k1 / 2 : h * k1)], k2);
    update = stepSize + " × (" + (middle ? format(k2) : format(k1) + " + " + format(k2)) + ")" +
      (middle ? "" : " / 2");
  } else if (metodo === "adams" && !seed) {
    const [f0, f1, f2, f3] = stages.map(format);
    stages.forEach((stage, offset) => {
      const [, ...args] = linhas[index - 1 - offset];
      writeStage("f" + (step - 1 - offset), args, stage);
    });
    update = reutilizarEtapas
      ? stepSize + " × (55 × f" + (step - 1) + " − 59 × f" + (step - 2) +
        " + 37 × f" + (step - 3) + " − 9 × f" + (step - 4) + ") / 24"
      : stepSize + " × (55 × (" + f0 + ") − 59 × (" + f1 + ") + 37 × (" + f2 + ") − 9 × (" + f3 + ")) / 24";
  } else {
    const increments = system ? stages : stages.map(value => [value]);
    const times = [time, time + h / 2, time + h / 2, nextTime];
    increments.forEach((increment, i) => {
      const stageValues = i === 0 ? previous
        : previous.map((value, j) => value + increments[i - 1][j] / (i === 3 ? 1 : 2));
      writeStage("k" + (i + 1), [times[i], ...stageValues], increment[component], true);
    });
    const [k1, k2, k3, k4] = increments.map(stage => format(stage[component]));
    update = reutilizarEtapas
      ? "(k1 + 2 × k2 + 2 × k3 + k4) / 6"
      : "((" + k1 + ") + 2 × (" + k2 + ") + 2 × (" + k3 + ") + (" + k4 + ")) / 6";
  }

  return [...board, target + " = " + w + " + " + update, answer];
}
