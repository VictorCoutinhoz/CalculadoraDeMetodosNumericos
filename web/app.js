"use strict";

const apiSessionKey = "metodos-sessao";
let apiSession = "";
try {
  apiSession = sessionStorage.getItem(apiSessionKey) || "";
} catch {
  // A sessão permanece disponível na página quando o armazenamento está bloqueado.
}

function readApiSession() {
  const token = new URLSearchParams(location.hash.slice(1)).get("sessao");
  if (token === null) return;
  history.replaceState(history.state, "", location.pathname + location.search);
  if (!/^[A-Za-z0-9_-]+$/.test(token)) return;
  apiSession = token;
  try {
    sessionStorage.setItem(apiSessionKey, token);
  } catch {
    // A sessão em memória já atende esta página.
  }
  document.dispatchEvent(new Event("sessao-api"));
}

readApiSession();
window.addEventListener("hashchange", readApiSession);

async function fetchApi(path, options) {
  if (!apiSession) throw new Error("Abra o endereço completo exibido no terminal para iniciar a sessão.");
  const headers = new Headers(options?.headers);
  headers.set("Authorization", `Bearer ${apiSession}`);
  const response = await fetch(path, {...options, headers, mode: "same-origin", redirect: "error"});
  const result = await response.json();
  if (!response.ok) throw new Error(result.erro || "Não foi possível concluir a solicitação.");
  return result;
}

const $ = id => document.getElementById(id);
const form = $("formulario");

const methodTitles = {
  bissecao: "Método da Bisseção",
  newton: "Método de Newton",
  euler: "Método de Euler",
  ponto_medio: "Método do Ponto Médio",
  euler_modificado: "Euler Modificado",
  rk4: "Runge-Kutta de 4ª ordem",
  sistemas: "Runge-Kutta para sistemas",
  adams: "Adams-Bashforth de 4ª ordem",
};

const methodRules = {
  bissecao: ["pᵢ =", "a + b", "2"],
  newton: ["pᵢ = pᵢ₋₁ −", "f(pᵢ₋₁)", "f′(pᵢ₋₁)"],
  euler: ["wᵢ₊₁ = wᵢ + h f(tᵢ, wᵢ)"],
  ponto_medio: ["wᵢ₊₁ = wᵢ + h f(tᵢ + h/2, wᵢ + h f(tᵢ, wᵢ)/2)"],
  euler_modificado: ["wᵢ₊₁ = wᵢ + h", "k₁ + k₂", "2"],
  rk4: ["wᵢ₊₁ = wᵢ +", "k₁ + 2k₂ + 2k₃ + k₄", "6"],
  sistemas: ["𝐰ᵢ₊₁ = 𝐰ᵢ +", "𝐤₁ + 2𝐤₂ + 2𝐤₃ + 𝐤₄", "6"],
  adams: ["wᵢ₊₁ = wᵢ + h", "55fᵢ − 59fᵢ₋₁ + 37fᵢ₋₂ − 9fᵢ₋₃", "24"],
};

const exactSolutionFields = ["funcao", "formato_funcao", "a", "b", "alfa"];
const adamsPreviewFields = [...exactSolutionFields, "h", "inicio", "iniciais", "exata"];
const adamsStartLabels = {
  rk4: "Runge-Kutta de 4ª ordem",
  exata: "Solução exata",
  informar: "Valores informados",
};
const exerciseDefaults = {
  funcao: "",
  formato_funcao: "padrao",
  a: "",
  b: "",
  p0: "",
  alfa: "",
  h: "",
  inicio: "rk4",
  iniciais: "",
  criterio: "iteracoes",
  iteracoes: "3",
  tolerancia: "10^-2",
  limite: "1000",
  exata: "",
};

let lastResult = null, version = 0;
let resolvedExport = null;
let currentExercise = null;
let originalExerciseInputs = null;
let initialFormInputs = null;
let derivativeRequest = null;
let adamsPreviewRequest = null;
let adamsPreviewTimer = null;
let functionPreviewRequest = null;
let functionPreviewTimer = null;
let calculating = false;
const resultViews = ["quadro", "tabela"];
let resultView = "quadro";
let sequenceIndex = 0;
let boardLines = [];
let writtenLines = 0;
let sequenceTimer = null;
let sequenceObserver = null;

function group(id, visible) {
  $(id).hidden = !visible;
  $(id).querySelectorAll("input, select, textarea").forEach(input => {
    input.disabled = !visible;
  });
}

function visibility() {
  const method = $("metodo").value;
  const root = ["bissecao", "newton"].includes(method);
  const system = method === "sistemas";
  group("intervalo-fields", method !== "newton");
  group("newton-fields", method === "newton");
  group("raiz-fields", root);
  const fixed = form.elements.criterio.value === "iteracoes";
  group("iteracoes-field", root && fixed);
  group("tolerancia-fields", root && !fixed);
  group("edo-fields", !root);
  group("adams-fields", method === "adams");
  group("iniciais-field", method === "adams" && $("inicio").value === "informar");
  group("exata-fields", !root);
  const useExactStart = method === "adams" && $("inicio").value === "exata";
  $("exata").required = useExactStart;
  $("exata-requisito").textContent = useExactStart ? "(obrigatória para a inicialização)" : "(opcional)";
  if (useExactStart) $("exata-fields").open = true;
  for (const id of ["p0", "alfa", "h", "iniciais", "tolerancia", "limite"])
    $(id).required = !$(id).disabled;

  $("funcao-label").textContent = system
    ? "Funções do sistema · uma por linha"
    : root
      ? "Função f(x)"
      : "Função f(t, y)";
  $("funcao").rows = system ? 3 : 2;
  const latex = $("formato_funcao").value === "latex";
  $("funcao").placeholder = latex
    ? system ? "y_2\n-y_1" : root ? "\\sqrt{x}-\\cos(x)" : "y-t^{2}+1"
    : system
    ? "y2\n-y1"
    : root
      ? "sqrt(x) - cos(x)"
      : "y - t^2 + 1";

  const functionHelp = $("function-help");
  functionHelp.hidden = root && !latex;
  if (latex) {
    functionHelp.textContent = system
      ? "Escreva uma expressão por linha, com t, y_1, y_2…"
      : "Use comandos como \\sqrt{x}, \\frac{1}{2} e x^{2}.";
  } else if (!root) {
    functionHelp.textContent = system
      ? "Linha 1: y1′; linha 2: y2′; e assim por diante. Use t, y1, y2…"
      : "Cole só a expressão. Use t para o tempo e y para a solução.";
  }
  $("alfa-label").textContent = system
    ? "Valores iniciais"
    : "Condição inicial · y(a)";
  $("system-initial-help").hidden = !system;
}

function setCalculationStatus(state, label) {
  const status = $("output-status");
  status.dataset.state = state;
  status.textContent = label;
  $("result-guide").hidden = state !== "idle";
}

function invalidate() {
  version += 1;
  stopSequence();
  lastResult = null;
  $("exportar-anterior").hidden = !resolvedExport;
  $("calculo-sequencia").hidden = true;
  $("resultado").hidden = true;
  $("bissecao-visual").hidden = true;
  $("error-box").hidden = true;
  setCalculationStatus("idle", "Aguardando cálculo");
  $("copiar").textContent = "Copiar tabela";
}

function updateCalculateButton() {
  const needsDerivative = $("metodo").value === "newton" && $("derivative-preview").hidden;
  $("calcular").disabled = calculating || needsDerivative;
}

function resetDerivative() {
  derivativeRequest?.abort();
  derivativeRequest = null;
  $("derivar").disabled = false;
  $("derivar").textContent = "Calcular derivada";
  $("derivative-preview").replaceChildren();
  $("derivative-preview").hidden = true;
  $("derivative-error").hidden = true;
  updateCalculateButton();
}

function fill(data) {
  for (const [key, defaultValue] of Object.entries(exerciseDefaults)) {
    const input = key === "inicio" && !Object.hasOwn(adamsStartLabels, data.inicio)
      ? String(data.iniciais ?? "").trim() ? "informar" : defaultValue
      : data[key] ?? defaultValue;
    const value = Array.isArray(input) ? input.join("\n") : input;
    if (key === "criterio") {
      form.querySelectorAll('[name="criterio"]').forEach(radio => {
        radio.checked = radio.value === value;
      });
    } else $(key).value = value;
  }
  $("exata-fields").open = Boolean(data.exata);
  visibility();
  resetDerivative();
  refreshFunctionPreview(0);
  invalidate();
}

function formInputs() {
  return Object.fromEntries(new FormData(form));
}

function canReplaceCalculator() {
  const inputs = formInputs();
  const changed = !initialFormInputs || Object.keys(exerciseDefaults).some(key => inputs[key] !== initialFormInputs[key]);
  return !changed || window.confirm("Descartar as alterações nos dados da calculadora?");
}

function exerciseVaries(inputs = formInputs()) {
  return Boolean(originalExerciseInputs && Object.keys(exerciseDefaults)
    .some(key => inputs[key] !== originalExerciseInputs[key]));
}

function updateExerciseVariation() {
  const notice = $("exercicio-variacao");
  const message = exerciseVaries() ? "Variação do exercício" : "";
  if (notice.textContent !== message) notice.textContent = message;
}

function showExerciseContext(exercise, keepOriginal = false) {
  currentExercise = exercise || null;
  $("salvar-exercicio").textContent = exercise?.origem.tipo === "pessoal" ? "Atualizar exercício" : "Salvar exercício";
  if (!keepOriginal) {
    initialFormInputs = formInputs();
    originalExerciseInputs = exercise ? initialFormInputs : null;
  }
  $("exercicio-titulo").textContent = exercise?.nome || "";
  if (exercise) renderizarEnunciado($("exercicio-enunciado"), exercise.enunciado_latex || "");
  else $("exercicio-enunciado").replaceChildren();
  const page = $("exercicio-pagina");
  const note = $("exercicio-nota");
  page.textContent = exercise?.origem?.pagina_impressa
    ? "Notas de aula, p. " + exercise.origem.pagina_impressa : exercise?.referencia || "";
  note.textContent = exercise?.observacao || "";
  page.hidden = !page.textContent;
  note.hidden = !note.textContent;
  $("exercicio-contexto").hidden = !exercise;
  updateExerciseVariation();
}

function exactSolutionFor(inputs) {
  const exact = inputs.exata?.trim();
  if (!exact) return;
  const useExactStart = inputs.metodo === "adams" && inputs.inicio === "exata";
  if (!useExactStart && originalExerciseInputs?.exata === inputs.exata &&
      exactSolutionFields.some(key => inputs[key] !== originalExerciseInputs[key])) return;
  return inputs.metodo === "sistemas" ? exact.split(/\r?\n/).map(line => line.trim()).filter(Boolean) : exact;
}

function showMethodRule(method) {
  const [expression, numerator, denominator] = methodRules[method];
  const rule = $("method-rule");
  const formula = element("span", expression);
  formula.setAttribute("aria-hidden", "true");
  rule.replaceChildren(formula);
  if (denominator) {
    const fraction = element("span", undefined, "method-fraction");
    fraction.setAttribute("aria-hidden", "true");
    fraction.append(element("span", numerator), element("span", denominator));
    rule.append(fraction);
  }
  rule.setAttribute("aria-label", denominator
    ? expression + " (" + numerator + ") / (" + denominator + ")"
    : expression);
}

function chooseMethod(method, exercise = null) {
  $("metodo").value = method;
  document.querySelectorAll(".method").forEach(button => {
    const active = button.dataset.metodo === method;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", String(active));
  });
  $("method-title").textContent = methodTitles[method];
  showMethodRule(method);
  $("result-guide").textContent = {
    bissecao: "Selecione uma iteração depois de calcular para ver qual metade do intervalo foi mantida.",
    newton: "Calcule a derivada para liberar a aproximação e acompanhar os chutes na tabela.",
  }[method] || "Percorra os passos na resolução ou abra a aba Tabela para consultar os valores.";
  fill(exercise?.configuracao || {});
  showExerciseContext(exercise);
  refreshAdamsPreview();
}

function number(value) {
  if (value === 0) return "0";
  const magnitude = Math.abs(value);
  return magnitude < 0.000001 || magnitude >= 1e10
    ? value.toExponential(6)
    : Number(value.toPrecision(11)).toString();
}

function element(tag, content, className) {
  const node = document.createElement(tag);
  if (content !== undefined) node.textContent = content;
  if (className) node.className = className;
  return node;
}

async function postCalculation(path, data, signal) {
  return fetchApi(path, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(data),
    signal,
  });
}

function criarLinhaNotacao(texto) {
  const linha = element("p", undefined, "quadro-linha");
  linha.append(formatarNotacaoDoQuadro(texto));
  return linha;
}

function refreshFunctionPreview(delay = 140) {
  clearTimeout(functionPreviewTimer);
  functionPreviewRequest?.abort();
  functionPreviewRequest = null;
  const preview = $("funcao-previa");
  const funcao = $("funcao").value.trim();
  const metodo = $("metodo").value;
  const formato_funcao = $("formato_funcao").value;
  const warning = $("funcao-previa-erro");
  warning.hidden = true;

  if (!funcao || delay === 0) {
    preview.replaceChildren();
    preview.hidden = true;
  }
  if (!funcao) return;

  functionPreviewTimer = setTimeout(async () => {
    const request = new AbortController();
    functionPreviewRequest = request;
    try {
      const {linhas} = await postCalculation("/api/notacao-funcao", {funcao, metodo, formato_funcao}, request.signal);
      if (functionPreviewRequest !== request) return;
      preview.replaceChildren(...linhas.map(criarLinhaNotacao));
      preview.hidden = linhas.length === 0;
    } catch (error) {
      if (functionPreviewRequest !== request) return;
      preview.replaceChildren();
      preview.hidden = true;
      if (formato_funcao === "latex" && error.name !== "AbortError") {
        warning.textContent = error.message;
        warning.hidden = false;
      }
    } finally {
      if (functionPreviewRequest === request) functionPreviewRequest = null;
    }
  }, delay);
}

function mathNode(markup) {
  const formula = new DOMParser().parseFromString(markup, "application/xml").documentElement;
  if (formula.localName !== "math" || formula.namespaceURI !== "http://www.w3.org/1998/Math/MathML") {
    return null;
  }
  return document.importNode(formula, true);
}

function clearAdamsPreview() {
  clearTimeout(adamsPreviewTimer);
  adamsPreviewTimer = null;
  adamsPreviewRequest?.abort();
  adamsPreviewRequest = null;
  $("adams-preview").hidden = true;
  $("adams-preview").replaceChildren();
}

async function refreshAdamsPreview() {
  clearAdamsPreview();
  if ($("metodo").value !== "adams") return;

  const inputs = formInputs();
  const {a, b, h, inicio, funcao, formato_funcao} = inputs;
  const exata = exactSolutionFor(inputs) || "";
  const alfa = inputs.alfa?.trim() || "";
  const iniciais = inputs.iniciais?.trim() || "";
  if (!exata && !alfa && !iniciais) return;

  const request = new AbortController();
  adamsPreviewRequest = request;
  try {
    const result = await postCalculation("/api/notacao-adams", {
      a, b, h, inicio, funcao, formato_funcao, exata, alfa, iniciais,
    }, request.signal);
    if (adamsPreviewRequest !== request) return;
    const formulas = [result.exata, ...result.iniciais].filter(Boolean).map(mathNode).filter(Boolean);
    $("adams-preview").replaceChildren(...formulas);
    $("adams-preview").hidden = formulas.length === 0;
  } catch {
    // A calculadora valida os campos ao executar o método.
  } finally {
    if (adamsPreviewRequest === request) adamsPreviewRequest = null;
  }
}

function showBisectionStep(index) {
  const lines = lastResult.linhas;
  const [iteration, a, b, midpoint, value] = lines[index];
  const next = lines[index + 1];
  const track = $("bissecao-reta");
  track.dataset.metade = next ? (next[1] === a ? "esquerda" : "direita") : "";
  $("bissecao-a").textContent = "a = " + number(a);
  $("bissecao-p").textContent = "p" + iteration + " = " + number(midpoint);
  $("bissecao-b").textContent = "b = " + number(b);

  let outcome = "Última iteração solicitada.";
  if (next) {
    outcome = "Intervalo mantido: [" + number(next[1]) + "; " + number(next[2]) + "].";
  } else if (lastResult.estado === "exata") {
    outcome = "Raiz exata no ponto médio.";
  } else if (lastResult.estado === "convergiu") {
    outcome = "Tolerância atingida pela meia largura do intervalo.";
  }
  $("bissecao-resumo").textContent = "f(p" + iteration + ") = " + number(value) + ". " + outcome;
  $("bissecao-iteracao").value = String(index);
}

function stopSequence() {
  clearInterval(sequenceTimer);
  sequenceTimer = null;
  sequenceObserver?.disconnect();
  sequenceObserver = null;
  $("quadro-demonstracao").classList.remove("quadro-escrevendo");
}

function showFinalResult(visible) {
  $("result-cards").hidden = !visible;
  $("result-details").hidden = !visible;
  $("result-parada").hidden = !visible || !$("result-parada").textContent;
}

function stopExplanation({detalhes, linhas, estado}) {
  if (!("iteracoes" in detalhes)) return "";
  const last = linhas.at(-1);
  const iteration = last?.[0];
  const newton = "derivada" in detalhes;
  if (estado === "exata") {
    if (!last) return newton
      ? "A aproximação inicial já era uma raiz, pois f(p₀) = 0."
      : "Um dos extremos já era uma raiz, pois f(a) = 0 ou f(b) = 0.";
    return `A iteração ${iteration} encontrou uma raiz exata, pois f(p${iteration}) = 0.`;
  }
  if (estado === "iteracoes" && last) return `A iteração ${iteration} completou a quantidade solicitada.`;
  if (estado === "convergiu" && last) {
    const measure = newton ? `|p${iteration} − p${iteration - 1}|` : "(b − a)/2";
    return `A iteração ${iteration} atingiu a tolerância. ${measure} = ${number(last.at(-1))} ficou abaixo de TOL = ${number(detalhes.tolerancia)}.`;
  }
  return "";
}

function updateSequenceButtons() {
  const complete = writtenLines === boardLines.length;
  $("calculo-proxima-linha").textContent = complete ? "Recomeçar etapa" : "Próxima linha";
  $("calculo-reproducao").textContent = sequenceTimer === null ? "Reproduzir" : "Pausar";
  $("bissecao-diagrama").hidden = !complete;
}

function writeBoardLines(limit) {
  const board = $("quadro-demonstracao");
  while (writtenLines < limit) {
    const line = criarLinhaNotacao(boardLines[writtenLines]);
    writtenLines++;
    if (writtenLines === boardLines.length) line.classList.add("quadro-conclusao");
    board.append(line);
  }
  $("calculo-progresso").max = boardLines.length;
  $("calculo-progresso").value = writtenLines;
}

function finishBoard() {
  stopSequence();
  writeBoardLines(boardLines.length);
  showFinalResult(true);
  updateSequenceButtons();
}

function advanceBoard() {
  if (writtenLines + 1 >= boardLines.length) finishBoard();
  else {
    writeBoardLines(writtenLines + 1);
    updateSequenceButtons();
  }
}

function showSequenceStep(index) {
  sequenceIndex = index;
  const {linhas, metodo} = lastResult;
  const end = linhas.length - 1;
  const step = linhas[index][0];
  const root = metodo === "bissecao" || metodo === "newton";
  const label = (root ? "Iteração " : "Passo ") + step + " de " + linhas[end][0];
  $("calculo-etapa").textContent = label;

  if (metodo === "bissecao") {
    showBisectionStep(index);
  } else {
    $("quadro-passo").value = String(index);
    $("quadro-passo").setAttribute("aria-valuetext", label);
  }
  const table = $("table-body");
  table.querySelector('[aria-current="true"]')?.removeAttribute("aria-current");
  table.rows[index].setAttribute("aria-current", "true");

  resetBoard(index);
}

function resetBoard(index) {
  stopSequence();
  sequenceIndex = index;
  const component = lastResult.metodo === "sistemas" ? Number($("quadro-variavel").value) : 0;
  boardLines = linhasDoQuadro(lastResult, index, component, number);
  $("quadro-demonstracao").replaceChildren();
  writtenLines = 0;
  showFinalResult(false);
  advanceBoard();
}

function playSequence() {
  stopSequence();
  if (writtenLines === boardLines.length) resetBoard(sequenceIndex);
  if (writtenLines === boardLines.length) return;
  $("quadro-demonstracao").classList.add("quadro-escrevendo");
  sequenceTimer = setInterval(advanceBoard, 610);
  updateSequenceButtons();
}

function playSequenceWhenVisible() {
  const panel = $("calculo-sequencia");
  const bounds = panel.getBoundingClientRect();
  const visible = Math.min(bounds.bottom, window.innerHeight) - Math.max(bounds.top, 0);
  if (visible >= bounds.height / 2) {
    playSequence();
    return;
  }

  const observer = new IntersectionObserver(([entry]) => {
    if (sequenceObserver === observer && entry.intersectionRatio >= 0.5) playSequence();
  }, {threshold: 0.5});
  sequenceObserver = observer;
  observer.observe(panel);
}

function selectSequenceStep(index) {
  showSequenceStep(index);
  if (resolvedExport) resolvedExport.passo = index;
}

function setupSequence() {
  const {linhas, metodo} = lastResult;
  const end = linhas.length - 1;
  const autoplay = resultView === "quadro" && !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  $("calculo-sequencia").hidden = false;
  $("quadro-passo-campo").hidden = metodo === "bissecao" || end <= 0;
  $("quadro-passo-rotulo").textContent = metodo === "newton" ? "Iteração" : "Passo";
  $("quadro-passo").max = String(Math.max(0, end));

  if (end < 0) {
    $("calculo-etapa").textContent = metodo === "newton" ? "Aproximação inicial" : "Raiz no extremo";
    resetBoard(-1);
  } else {
    const root = metodo === "bissecao" || metodo === "newton";
    const first = root ? 0 : metodo === "adams" ? 4 : 1;
    showSequenceStep(autoplay ? Math.min(first, end) : root ? 0 : end);
  }
  if (autoplay) {
    playSequenceWhenVisible();
  } else {
    finishBoard();
  }
}

function selectResultView(view, focus = false) {
  resultView = view;
  for (const name of resultViews) {
    const active = name === view;
    const tab = $("aba-" + name);
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
    $("painel-" + name).hidden = !active;
  }
  if (view === "tabela") {
    stopSequence();
    updateSequenceButtons();
  }
  if (focus) $("aba-" + view).focus();
}

function render(result) {
  const detail = result.detalhes;
  const root = "iteracoes" in detail;
  const showBisection = $("metodo").value === "bissecao" && result.linhas.length > 0;
  const toleranceStatus = "derivada" in detail
    ? "Tolerância entre iterações atingida"
    : "Tolerância atingida";
  $("error-box").hidden = true;
  $("resultado").hidden = false;
  setCalculationStatus("done", result.estado === "iteracoes"
    ? "Iteração calculada"
    : result.estado === "exata"
      ? "Raiz exata"
      : result.estado === "convergiu"
        ? toleranceStatus
        : "Cálculo concluído");

  $("result-cards").replaceChildren();
  result.resultado.forEach((value, i) => {
    const card = element("div", undefined, "result-card");
    card.append(
      element("span", root ? `Aproximação · ${result.rotulos[i]}` : result.rotulos[i], "result-label"),
      element("strong", number(value), "result-value")
    );
    $("result-cards").append(card);
  });

  const details = root
    ? [
        ["Iterações realizadas", String(detail.iteracoes)],
        ["f(p) · resíduo", number(detail.residuo)]
      ]
    : [
        ["Passos realizados", String(detail.passos)],
        ["Tamanho do passo · h", number(detail.h)]
      ];
  if (detail.tolerancia !== null && detail.tolerancia !== undefined)
    details.push(["Tolerância solicitada", number(detail.tolerancia)]);
  if (detail.intervalo) details.push(["Intervalo original", `[${detail.intervalo.map(number).join("; ")}]`]);
  const inicio = detail.inicio ?? result.inicio;
  if (adamsStartLabels[inicio]) details.push(["Valores iniciais de Adams · w₁, w₂, w₃", adamsStartLabels[inicio]]);
  $("result-details").replaceChildren();
  details.forEach(([name, value]) => {
    const item = element("div");
    item.append(element("dt", name), element("dd", value));
    $("result-details").append(item);
  });

  $("table-title").textContent = root ? "Iterações" : "Passos";
  const columnLabels = {
    i: [root ? "Iteração" : "Passo"],
    a: ["Limite inferior", "a"],
    b: ["Limite superior", "b"],
    "p anterior": ["Aproximação anterior", "pᵢ₋₁"],
    "pᵢ": [$("metodo").value === "bissecao" ? "Ponto médio" : "Aproximação", "pᵢ"],
    "f(pᵢ)": ["Valor da função", "f(pᵢ)"],
    "(b − a)/2": ["Meia largura", "(b − a)/2"],
    "|pᵢ − pᵢ₋₁|": ["Diferença absoluta", "|pᵢ − pᵢ₋₁|"],
    t: ["Tempo", "t"],
    "y ≈ w": ["Aproximação", "y ≈ w"],
  };
  const headings = result.colunas.map(column => columnLabels[column] || [column]);
  const approximation = result.colunas.indexOf("pᵢ");
  const head = element("tr");
  headings.forEach(([label, symbol], index) => {
    const cell = element("th", label);
    cell.scope = "col";
    if (symbol) cell.append(element("small", symbol));
    if (index === approximation) cell.classList.add("approximation-column");
    head.append(cell);
  });
  const exactHeadings = result.valores_exatos
    ? result.resultado.flatMap((_, i, values) => {
        const label = values.length > 1 ? " · y" + (i + 1) : "";
        return ["Exata" + label, "Erro absoluto" + label];
      })
    : [];
  for (const title of exactHeadings) {
    const cell = element("th", title);
    cell.scope = "col";
    head.append(cell);
  }
  $("table-head").replaceChildren(head);

  const rows = document.createDocumentFragment();
  result.linhas.forEach((line, index) => {
    const row = element("tr");
    row.dataset.iteracao = index;
    line.forEach((value, column) => {
      const cell = element("td", number(value));
      if (column === 0) {
        const button = element("button", cell.textContent, "table-step");
        button.type = "button";
        button.setAttribute("aria-label", `Abrir ${root ? "iteração" : "passo"} ${value} no quadro`);
        cell.replaceChildren(button);
      }
      if (column === approximation) cell.classList.add("approximation-column");
      row.append(cell);
    });
    result.valores_exatos?.[index]?.forEach((value, component) => {
      const approximate = line[component + 2];
      row.append(element("td", value === null ? "—" : number(value)),
                 element("td", value === null ? "—" : number(Math.abs(approximate - value))));
    });
    rows.append(row);
  });
  $("table-body").replaceChildren(rows);
  const explanation = stopExplanation(result);
  $("result-parada").textContent = explanation;
  $("table-parada").textContent = explanation;
  $("table-parada").hidden = !explanation;
  const hasRows = result.linhas.length > 0;
  $("copiar").disabled = !hasRows;
  $("table-scroll").hidden = !hasRows;
  $("table-help").hidden = !hasRows;
  $("table-empty").hidden = hasRows;
  lastResult = {
    colunas: headings.map(([label, symbol]) => symbol ? `${label} (${symbol})` : label),
    linhas: result.linhas,
    metodo: $("metodo").value,
    estado: result.estado,
    inicio,
    quadro: result.quadro,
    resultado: result.resultado,
    h: detail.h,
  };

  const variables = lastResult.metodo === "sistemas" ? result.colunas.slice(2) : [];
  $("quadro-variavel-campo").hidden = variables.length < 2;
  $("quadro-variavel").replaceChildren(...variables.map((variable, index) => new Option(variable, index)));
  $("bissecao-visual").hidden = !showBisection;
  if (showBisection) {
    const options = result.linhas.map(([iteration], index) => new Option(iteration, index));
    $("bissecao-iteracao").replaceChildren(...options);
  }
  setupSequence();
  selectResultView(resultView);
}

$("calculo-proxima-linha").addEventListener("click", () => {
  stopSequence();
  if (writtenLines === boardLines.length) resetBoard(sequenceIndex);
  else advanceBoard();
});

$("calculo-reproducao").addEventListener("click", () => {
  if (sequenceTimer === null) {
    playSequence();
  } else {
    stopSequence();
    updateSequenceButtons();
  }
});

$("calculo-final").addEventListener("click", () => {
  const end = lastResult.linhas.length - 1;
  if (end >= 0 && sequenceIndex !== end) selectSequenceStep(end);
  finishBoard();
  $("result-cards").focus();
});

$("quadro-passo").addEventListener("input", event => selectSequenceStep(Number(event.target.value)));
$("quadro-variavel").addEventListener("change", () => selectSequenceStep(sequenceIndex));

$("abas-resultado").addEventListener("click", event => {
  const tab = event.target.closest("[data-view]");
  if (tab) selectResultView(tab.dataset.view);
});

$("abas-resultado").addEventListener("keydown", event => {
  const current = resultViews.indexOf(resultView);
  const next = {
    ArrowRight: (current + 1) % resultViews.length,
    ArrowLeft: (current + resultViews.length - 1) % resultViews.length,
    Home: 0,
    End: resultViews.length - 1,
  }[event.key];
  if (next === undefined) return;
  event.preventDefault();
  selectResultView(resultViews[next], true);
});

$("bissecao-iteracao").addEventListener("change", event => {
  selectSequenceStep(Number(event.target.value));
});

$("table-body").addEventListener("click", event => {
  const row = event.target.closest("tr[data-iteracao]");
  if (!row) return;
  selectSequenceStep(Number(row.dataset.iteracao));
  selectResultView("quadro", true);
});

$("metodos").addEventListener("click", event => {
  const button = event.target.closest("[data-metodo]");
  if (!button) return;
  if (button.dataset.metodo !== $("metodo").value) {
    if (!canReplaceCalculator()) return;
    chooseMethod(button.dataset.metodo);
  }
  mudarVista("calculadora");
});

$("exata").addEventListener("invalid", () => { $("exata-fields").open = true; });

form.addEventListener("input", event => {
  invalidate();
  $("status-salvamento").textContent = "";
  if (event.target.name === "funcao" || event.target.name === "formato_funcao") {
    resetDerivative();
    refreshFunctionPreview();
  }
  if (["criterio", "formato_funcao", "inicio"].includes(event.target.name)) visibility();
  updateExerciseVariation();
  if ($("metodo").value === "adams" && adamsPreviewFields.includes(event.target.name)) {
    clearAdamsPreview();
    if (event.target.name === "inicio") refreshAdamsPreview();
    else adamsPreviewTimer = setTimeout(refreshAdamsPreview, 200);
  }
});

async function derivarFormulario() {
  const input = $("funcao");
  if (!input.reportValidity()) return;

  resetDerivative();
  invalidate();
  const request = new AbortController();
  derivativeRequest = request;
  $("derivar").disabled = true;
  $("derivar").textContent = "Calculando derivada…";

  try {
    const result = await postCalculation("/api/derivar", {
      funcao: input.value,
      metodo: "newton",
      formato_funcao: $("formato_funcao").value,
    }, request.signal);
    if (derivativeRequest !== request) return;
    const preview = $("derivative-preview");
    const formula = mathNode(result.mathml);
    if (formula) {
      preview.replaceChildren(formula);
    } else {
      preview.textContent = `f′(x) = ${result.derivada}`;
    }
    preview.hidden = false;
    return true;
  } catch (error) {
    if (derivativeRequest !== request) return;
    $("derivative-error").textContent = error instanceof TypeError
      ? "Não foi possível conectar à calculadora."
      : error.message;
    $("derivative-error").hidden = false;
  } finally {
    if (derivativeRequest === request) {
      derivativeRequest = null;
      $("derivar").disabled = false;
      $("derivar").textContent = "Calcular derivada";
      updateCalculateButton();
    }
  }
}

async function executarCalculo() {
  if ($("calcular").disabled || !form.reportValidity()) return;
  invalidate();
  const requestVersion = version;
  const data = formInputs();
  const exact = exactSolutionFor(data);
  delete data.exata;
  if (exact) Object.assign(data, {exata: exact, comparar: true});
  const exercise = currentExercise?.origem.tipo === "notas_de_aula"
    ? {...currentExercise, fonte: catalogSource}
    : currentExercise;
  const snapshot = {dados: {...data}, exercicio: exercise, variacao: exerciseVaries()};
  data.quadro = true;
  calculating = true;
  updateCalculateButton();
  $("calcular").textContent = "Calculando…";
  setCalculationStatus("busy", "Calculando…");

  try {
    const result = await postCalculation("/api/calcular", data);
    if (requestVersion !== version) return;
    render(result);
    resolvedExport = {...snapshot, resultado: result, passo: result.linhas.length ? sequenceIndex : -1};
    $("exportacao").hidden = false;
    $("exportar-anterior").hidden = true;
  } catch (error) {
    if (requestVersion !== version) return;
    $("error-box").hidden = false;
    $("error-message").textContent = error instanceof TypeError
      ? "Não foi possível conectar à calculadora. Confira se o terminal continua aberto."
      : error.message;
    setCalculationStatus("error", "Revise os dados");
  } finally {
    calculating = false;
    updateCalculateButton();
    $("calcular").textContent = "Calcular aproximação";
  }
}

$("derivar").addEventListener("click", derivarFormulario);
form.addEventListener("submit", event => {
  event.preventDefault();
  executarCalculo();
});

$("copiar").addEventListener("click", async () => {
  if (!lastResult) return;
  const text = [...$("table-head").rows, ...$("table-body").rows]
    .map(row => [...row.cells].map(cell => cell.textContent).join("\t")).join("\n");
  try {
    await navigator.clipboard.writeText(text);
    $("copiar").textContent = "Tabela copiada";
  } catch {
    $("copiar").textContent = "Selecione a tabela para copiar";
  }
});

chooseMethod("bissecao");
