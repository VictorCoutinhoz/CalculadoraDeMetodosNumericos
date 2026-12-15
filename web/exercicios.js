"use strict";

const areas = ["calculadora", "exercicios"];
let exerciseRecords = [];
let catalogSource = null;
let catalogAvailable = false;
let selectedRecord = null;
let editorDraft = null;
let recordToDelete = null;
const editorFields = {
  nome: "editor-nome",
  categoria: "editor-categoria",
  referencia: "editor-referencia",
  enunciado_latex: "editor-enunciado",
  observacao: "editor-nota",
};

function mudarVista(area, focus = false) {
  if (area === "exercicios") expandResult(false);
  for (const name of areas) {
    const tab = $("aba-" + name);
    const active = area === name;
    $(name).hidden = !active;
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
    if (active && focus) tab.focus();
  }
  document.body.dataset.area = area;
  if (area === "exercicios") {
    $("lista-exercicios").querySelector('[aria-pressed="true"]')?.scrollIntoView({block: "nearest"});
  }
}

for (const area of areas) $("aba-" + area).addEventListener("click", () => mudarVista(area));
$("abas-app").addEventListener("keydown", event => {
  const index = areas.findIndex(area => event.target === $("aba-" + area));
  if (index < 0) return;
  const destination = {ArrowLeft: 1 - index, ArrowRight: 1 - index, Home: 0, End: 1}[event.key];
  if (destination === undefined) return;
  event.preventDefault();
  mudarVista(areas[destination], true);
});

function applyTheme(theme) {
  if (!["claro", "escuro", "doutor"].includes(theme)) theme = "claro";
  document.documentElement.dataset.tema = theme;
  $("tema").value = theme;
}

try {
  const savedTheme = localStorage.getItem("metodos-tema");
  applyTheme(savedTheme === "ranon" ? "doutor" : savedTheme);
  if (savedTheme === "ranon") localStorage.setItem("metodos-tema", "doutor");
} catch {
  applyTheme("claro");
}

$("tema").addEventListener("change", event => {
  applyTheme(event.target.value);
  try {
    localStorage.setItem("metodos-tema", event.target.value);
  } catch {
    // The selected theme still applies when storage is disabled.
  }
});

function isPersonal(record) {
  return record?.origem.tipo === "pessoal";
}

function sameCalculation(a, b) {
  return a.metodo === b.metodo && JSON.stringify(a.configuracao) === JSON.stringify(b.configuracao);
}

function updateExportAfterSave(saved, fromCalculator) {
  const active = pendingExport || (lastResult && resolvedExport);
  const matchesForm = currentExercise?.id === saved.id && !exerciseVaries();
  for (const snapshot of [pendingExport, resolvedExport]) {
    if (!snapshot) continue;
    const previous = snapshot.exercicio;
    const matchesResult = snapshot === active && (fromCalculator || matchesForm);
    if (matchesResult && !saved.enunciado_pendente) {
      snapshot.exercicio = saved;
      snapshot.variacao = false;
    } else if (previous?.id === saved.id && (matchesResult || sameCalculation(previous, saved))) {
      if (snapshot.variacao || saved.enunciado_pendente) {
        const {nome, referencia, observacao} = saved;
        snapshot.exercicio = {...previous, nome, referencia, observacao};
        snapshot.variacao = true;
      } else {
        snapshot.exercicio = saved;
      }
    }
  }
}

function exerciseCategory(record) {
  return record?.categoria || (record?.origem.tipo === "exemplo_da_calculadora" ? "exemplo" : "exercicio");
}

function foldSearch(text) {
  return text.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLocaleLowerCase("pt-BR");
}

function searchMatches(record) {
  const search = foldSearch($("busca-exercicios").value.trim());
  const fields = foldSearch([record.nome, methodTitles[record.metodo], exerciseCategory(record), record.referencia].join(" "));
  return isPersonal(record) === ($("filtro-origem").value === "pessoal") &&
    search.split(/\s+/).every(word => fields.includes(word));
}

function renderExerciseList(preferredId = selectedRecord?.id) {
  if (!catalogAvailable) return;
  const filtered = exerciseRecords.filter(searchMatches);
  const selected = filtered.find(item => item.id === preferredId) || filtered[0] || null;
  $("lista-status").textContent = filtered.length
    ? filtered.length + (filtered.length === 1 ? " exercício" : " exercícios")
    : $("filtro-origem").value === "pessoal" && !$("busca-exercicios").value.trim()
      ? "Nenhum exercício salvo. Use Novo exercício para começar."
      : "Nenhum exercício corresponde à busca.";
  $("lista-exercicios").replaceChildren(...filtered.map(record => {
    const button = element("button", undefined, "exercicio-item");
    button.type = "button";
    button.dataset.id = record.id;
    button.append(element("span", record.nome), element("small", methodTitles[record.metodo]));
    return button;
  }));
  renderExerciseCard(selected);
}

function relatedExercise(record) {
  const otherMethod = {ponto_medio: "euler_modificado", euler_modificado: "ponto_medio"}[record.metodo];
  if (!otherMethod || record.origem.tipo !== "notas_de_aula") return null;
  return exerciseRecords.find(item => item.metodo === otherMethod &&
    item.origem.item === record.origem.item && item.origem.pagina_impressa === record.origem.pagina_impressa);
}

function renderExerciseCard(record, focus = false) {
  if (selectedRecord?.id !== record?.id) $("catalogo-status").textContent = "";
  selectedRecord = record;
  $("ficha-exercicio").hidden = !record;
  for (const item of $("lista-exercicios").children) {
    item.setAttribute("aria-pressed", String(item.dataset.id === record?.id));
  }
  if (!record) return;
  const {origem} = record;
  $("ficha-fonte").textContent = isPersonal(record)
    ? `Meus exercícios · ${exerciseCategory(record) === "exemplo" ? "Exemplo" : "Exercício"}`
    : origem.tipo === "notas_de_aula"
      ? `Notas de aula · ${catalogSource?.autor || "Ranon de Souza Gomes"} · p. ${origem.pagina_impressa}`
      : "Exemplo da calculadora";
  $("ficha-titulo").textContent = record.nome;
  renderExerciseData($("ficha-dados"), record);
  $("ficha-referencia").textContent = record.referencia || "";
  $("ficha-referencia").hidden = !record.referencia;
  $("ficha-enunciado-titulo").hidden = !record.enunciado_latex;
  $("ficha-enunciado").hidden = !record.enunciado_latex;
  renderizarEnunciado($("ficha-enunciado"), record.enunciado_latex || "");
  $("ficha-instrucoes").hidden = !record.como_usar;
  $("ficha-instrucoes").open = false;
  $("ficha-como-usar").textContent = record.como_usar || "";
  $("ficha-exercicio").scrollTop = 0;
  $("ficha-editar").textContent = exerciseCategory(record) === "exemplo" ? "Editar exemplo" : "Editar exercício";
  $("ficha-observacao-campo").hidden = !record.observacao;
  $("ficha-observacao").textContent = record.observacao || "";
  $("ficha-editar").hidden = !isPersonal(record);
  $("ficha-excluir").hidden = !isPersonal(record);
  const related = relatedExercise(record);
  $("ficha-relacionado").hidden = !related;
  if (related) $("ficha-relacionado").textContent = "Abrir em " + methodTitles[related.metodo];
  if (focus) {
    $("ficha-titulo").focus({preventScroll: true});
    $("ficha-titulo").scrollIntoView({block: "nearest"});
  }
}

async function fetchCatalog() {
  const data = await fetchApi("/api/exercicios");
  exerciseRecords = data.exercicios;
  catalogSource = data.fonte;
  catalogAvailable = true;
}

async function loadExerciseCatalog() {
  try {
    await fetchCatalog();
    renderExerciseList();
    showExample();
  } catch (error) {
    $("lista-status").textContent = error instanceof TypeError
      ? "Não foi possível carregar o catálogo. Abra a calculadora novamente." : error.message;
  }
}

function filterExercises() {
  $("catalogo-status").textContent = "";
  renderExerciseList();
}

$("busca-exercicios").addEventListener("input", filterExercises);
$("filtro-origem").addEventListener("change", filterExercises);
$("lista-exercicios").addEventListener("click", event => {
  const button = event.target.closest("button[data-id]");
  if (button) renderExerciseCard(exerciseRecords.find(item => item.id === button.dataset.id), true);
});
$("ficha-relacionado").addEventListener("click", () => {
  const related = relatedExercise(selectedRecord);
  if (!related) return;
  $("busca-exercicios").value = "";
  renderExerciseList();
  renderExerciseCard(related, true);
});

async function openCalculator(record) {
  if (!await canReplaceCalculator()) return false;
  creatingExercise = !record;
  chooseMethod(record?.metodo || $("metodo").value, record);
  $("status-salvamento").textContent = "";
  mudarVista("calculadora");
  $("funcao").focus();
  return true;
}

$("ficha-usar").addEventListener("click", () => openCalculator(selectedRecord));
function exampleForMethod() {
  return exerciseRecords.find(record => !isPersonal(record) && record.metodo === $("metodo").value);
}

function showExample() {
  const example = exampleForMethod();
  $("exemplo").hidden = !example || Boolean(currentExercise) || creatingExercise;
  if (!$("exemplo").hidden) renderizarEnunciado($("exemplo-enunciado"), example.enunciado_latex);
}

async function solveExercise(record) {
  if (!record || calculating) return;
  if (!await openCalculator(record)) return;
  selectResultView("quadro");
  if (record.metodo === "newton" && !await derivarFormulario()) return;
  await executarCalculo();
  if (lastResult) $("result-title").focus({preventScroll: true});
}

document.addEventListener("contexto-exercicio-alterado", showExample);
$("abrir-exemplo").addEventListener("click", () => solveExercise(exampleForMethod()));
$("ficha-resolver").addEventListener("click", () => solveExercise(selectedRecord));
$("novo-exercicio").addEventListener("click", () => openCalculator(null));

function selectSavedExercise(record) {
  $("filtro-origem").value = "pessoal";
  $("busca-exercicios").value = "";
  renderExerciseList(record.id);
}

$("ver-salvo").addEventListener("click", () => {
  if (!isPersonal(currentExercise)) return;
  selectSavedExercise(currentExercise);
  mudarVista("exercicios", true);
  $("ficha-titulo").focus();
});

function renderEditorPreview() {
  const text = $("editor-enunciado").value;
  $("editor-previa").hidden = !text.trim();
  renderizarEnunciado($("editor-previa"), text);
}

function readEditorFields() {
  return Object.fromEntries(Object.entries(editorFields).map(([key, id]) => [key, $(id).value]));
}

async function renderExerciseData(list, {metodo, configuracao}) {
  const {funcao, formato_funcao, a, b, p0, criterio, iteracoes, tolerancia, limite, alfa, h, inicio, iniciais, exata} = configuracao;
  list.replaceChildren();

  function add(label, value) {
    if (value == null || value === "") return;
    const item = element("dd", Array.isArray(value) ? value.join("\n") : value);
    list.append(element("dt", label), item);
    return item;
  }

  add("Método", methodTitles[metodo]);
  const expression = add(metodo === "sistemas" ? "Sistema" : "Função", funcao);
  if (metodo === "newton") add("Aproximação inicial", p0);
  else {
    const separator = [a, b].some(value => String(value).includes(",")) ? "; " : ", ";
    add("Intervalo", "[" + [a, b].join(separator) + "]");
  }
  if (metodo === "bissecao" || metodo === "newton") {
    if (criterio === "iteracoes") {
      add("Iterações", iteracoes ?? exerciseDefaults.iteracoes);
    } else {
      const tolerance = add("Tolerância", tolerancia ?? exerciseDefaults.tolerancia);
      const text = tolerance.textContent;
      if (/^10\^-?\d+$/.test(text)) {
        tolerance.replaceChildren(noDoQuadro("math", expressaoDoQuadro(text)));
        tolerance.title = text;
      }
      add("Máximo de iterações", limite ?? exerciseDefaults.limite);
    }
  } else {
    add(metodo === "sistemas" ? "Condições iniciais" : "Condição inicial · y(a)", alfa);
    add("Passo · h", h);
    if (metodo === "adams") {
      const start = inicio || (String(iniciais ?? "").trim() ? "informar" : "rk4");
      add("Início de Adams", adamsStartLabels[start]);
      if (start === "informar") add("Valores w₁, w₂ e w₃", iniciais);
    }
    add("Solução exata", exata);
  }

  if (!expression) return;
  try {
    const {linhas} = await postCalculation("/api/notacao-funcao", {funcao, metodo, formato_funcao});
    if (expression.isConnected && linhas.length) {
      expression.title = funcao;
      expression.replaceChildren(...linhas.map(criarLinhaNotacao));
    }
  } catch {
    expression.textContent = funcao;
  }
}

function openEditor(record, configuracao, {duplicate = false, fromCalculator = false} = {}) {
  const atualizar = !duplicate && isPersonal(record);
  const categoria = exerciseCategory(record);
  const changed = fromCalculator && exerciseVaries();
  const variation = !atualizar && changed;
  const checkStatement = needsStatementReview(record, changed);
  const suffix = duplicate ? " (cópia)" : variation ? " · variação" : "";
  const originPage = record?.origem.pagina_impressa;
  editorDraft = {
    id: atualizar ? record.id : null,
    revisao: atualizar ? record.revisao : null,
    copiaDe: duplicate && isPersonal(record) ? record : null,
    metodo: record?.metodo || $("metodo").value,
    configuracao,
    como_usar: variation ? "" : record?.como_usar || "",
    fromCalculator,
    duplicate,
  };
  $("editor-nome").value = record ? record.nome.slice(0, $("editor-nome").maxLength - suffix.length) + suffix : "";
  $("editor-categoria").value = categoria;
  $("editor-referencia").value = record?.referencia ||
    (originPage ? `Notas de aula, ${catalogSource?.autor || "Ranon de Souza Gomes"}, p. ${originPage}` : "");
  $("editor-enunciado").value = variation ? "" : record?.enunciado_latex || "";
  $("editor-aviso-variacao").hidden = !checkStatement;
  $("editor-recarregar").hidden = true;
  $("editor-confirmar").hidden = false;
  $("editor-nota").value = record?.observacao || "";
  $("editor-erro").textContent = "";
  editorDraft.initialFields = readEditorFields();
  $("editor-detalhes").open = checkStatement || (atualizar && !fromCalculator);
  if (fromCalculator) {
    const resume = calculatorEditorDraft;
    calculatorEditorDraft = null;
    if (resume && resume.baseline === initialFormInputs && resume.metodo === editorDraft.metodo && resume.id === editorDraft.id) {
      for (const [field, id] of Object.entries(editorFields)) {
        if (atualizar || resume.fields[field] !== resume.initialFields[field]) {
          $(id).value = resume.fields[field];
        }
      }
      if (atualizar) editorDraft.initialFields = resume.initialFields;
      editorDraft.revisao = resume.revisao;
      $("editor-detalhes").open = checkStatement || resume.detailsOpen;
    }
  }
  $("editor-editar-dados").hidden = duplicate;
  updateEditorLabels();
  renderExerciseData($("editor-dados-lista"), editorDraft);
  renderEditorPreview();
  $("editor-exercicio").showModal();
  $("editor-nome").closest(".editor-fields").scrollTop = 0;
}

function updateEditorLabels() {
  const kind = $("editor-categoria").value === "exemplo" ? "exemplo" : "exercício";
  const {duplicate, id} = editorDraft;
  $("editor-titulo").textContent = duplicate ? "Salvar cópia" : (id ? "Editar " : "Novo ") + kind;
  $("editor-confirmar").textContent = duplicate ? "Salvar cópia" : (id ? "Atualizar " : "Salvar ") + kind;
}

$("editor-categoria").addEventListener("change", updateEditorLabels);
$("salvar-exercicio").addEventListener("click", () => {
  if (!form.reportValidity()) return;
  const {metodo, exata, ...configuracao} = formInputs();
  if (exata) {
    const exact = exactSolutionFor({metodo, exata, ...configuracao});
    if (exact) configuracao.exata = exact;
  }
  openEditor(currentExercise, configuracao, {fromCalculator: true});
});
$("ficha-editar").addEventListener("click", () => {
  if (isPersonal(selectedRecord)) openEditor(selectedRecord, selectedRecord.configuracao);
});
$("ficha-duplicar").addEventListener("click", () => {
  if (selectedRecord) openEditor(selectedRecord, selectedRecord.configuracao, {duplicate: true});
});
$("editor-enunciado").addEventListener("input", renderEditorPreview);
$("editor-editar-dados").addEventListener("click", async () => {
  if ($("editor-confirmar").disabled) return;
  const {id, metodo, initialFields, fromCalculator} = editorDraft;
  if (!fromCalculator && !await openCalculator(selectedRecord)) return;
  calculatorEditorDraft = {
    id, metodo, revisao: editorDraft.revisao, initialFields, baseline: initialFormInputs,
    fields: readEditorFields(), detailsOpen: $("editor-detalhes").open,
  };
  $("editor-exercicio").close();
  $("status-salvamento").textContent = "Ao salvar, você voltará ao exercício em edição.";
  $("ver-salvo").hidden = true;
  $("funcao").focus();
});

function changedFields() {
  return Object.fromEntries(Object.entries(readEditorFields())
    .filter(([key, value]) => value !== editorDraft.initialFields[key]));
}

async function cancelEditor() {
  if ($("editor-confirmar").disabled) return;
  if (Object.keys(changedFields()).length && !await confirmDiscard()) return;
  $("editor-exercicio").close();
}

async function reloadRecord(editor) {
  const id = editor ? editorDraft.id ?? editorDraft.copiaDe?.id : recordToDelete.id;
  const fromCalculator = editor && editorDraft.fromCalculator;
  if (editor && !await confirmDiscard()) return;
  const prefix = editor ? "editor" : "excluir";
  const controls = ["recarregar", "confirmar", "cancelar"].map(name => $(prefix + "-" + name));
  controls.forEach(button => { button.disabled = true; });
  try {
    await fetchCatalog();
    const latest = exerciseRecords.find(record => record.id === id);
    if (!latest) {
      renderExerciseList();
      if (editor && editorDraft.copiaDe) {
        removeDeletedExercise(id);
        $("editor-recarregar").hidden = true;
        $("editor-confirmar").hidden = false;
        $("editor-erro").textContent = "A ficha original foi excluída em outra aba. Você ainda pode salvar a cópia.";
      } else {
        $(prefix + "-erro").textContent = "Esta ficha foi excluída em outra aba.";
      }
      return;
    }
    $(editor ? "editor-exercicio" : "excluir-exercicio").close();
    selectSavedExercise(latest);
    if (fromCalculator) chooseMethod(latest.metodo, latest);
    if (editor) openEditor(latest, latest.configuracao, {fromCalculator, duplicate: editorDraft.duplicate});
    else $("ficha-titulo").focus();
  } catch (error) {
    $(prefix + "-erro").textContent = "Não foi possível recarregar a ficha. Tente novamente.";
  } finally {
    controls.forEach(button => { button.disabled = false; });
  }
}

$("editor-recarregar").addEventListener("click", () => reloadRecord(true));
$("excluir-recarregar").addEventListener("click", () => reloadRecord(false));
$("editor-cancelar").addEventListener("click", cancelEditor);
$("editor-form").addEventListener("submit", async event => {
  event.preventDefault();
  if ($("editor-confirmar").disabled || $("editor-confirmar").hidden) return;
  const {id, metodo, revisao, configuracao, como_usar, fromCalculator} = editorDraft;
  const payload = id ? changedFields() : {como_usar, ...readEditorFields()};
  if (!id || (fromCalculator && exerciseVaries())) Object.assign(payload, {metodo, configuracao});
  if (!Object.keys(payload).length) {
    $("editor-exercicio").close();
    return;
  }
  if (id) payload.revisao = revisao;
  const original = editorDraft.copiaDe;
  if (original) {
    const manterAviso = original.enunciado_pendente &&
      payload.enunciado_latex.trim() === editorDraft.initialFields.enunciado_latex.trim();
    payload.copia_de = {
      id: original.id,
      revisao: original.revisao,
      se_excluida: manterAviso ? "salvar_com_aviso" : "salvar",
    };
  }
  $("editor-confirmar").disabled = true;
  $("editor-editar-dados").disabled = true;
  $("editor-cancelar").disabled = true;
  try {
    const path = id ? "/api/exercicios/" + encodeURIComponent(id) : "/api/exercicios";
    const {origem_excluida, ...saved} = await fetchApi(path, {
      method: id ? "PATCH" : "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(payload),
    });
    if (origem_excluida) removeDeletedExercise(original.id);
    exerciseRecords = id
      ? exerciseRecords.map(item => item.id === saved.id ? saved : item)
      : [saved, ...exerciseRecords];
    catalogAvailable = true;
    $("editor-exercicio").close();
    selectSavedExercise(saved);
    $("catalogo-status").textContent = "";
    const sameExercise = currentExercise?.id === saved.id;
    const updatedElsewhere = sameExercise && !payload.configuracao && !sameCalculation(currentExercise, saved);
    if (!updatedElsewhere) updateExportAfterSave(saved, fromCalculator);
    if (updatedElsewhere && !exerciseVaries() && !calculatorEditorDraft) {
      chooseMethod(saved.metodo, saved);
    } else if (fromCalculator) {
      showExerciseContext(saved);
      resetReferences();
    } else if (sameExercise && !updatedElsewhere) {
      showExerciseContext(saved, true);
    }
    if (fromCalculator) {
      $("status-salvamento").textContent = id ? "Alterações salvas." : "Exercício salvo.";
      $("ver-salvo").hidden = false;
    } else {
      $("catalogo-status").textContent = origem_excluida
        ? "Cópia salva. A ficha original foi excluída em outra aba."
        : id ? "Alterações salvas." : "Cópia salva em Meus exercícios.";
      $("ficha-titulo").focus();
      $("lista-exercicios").querySelector('[aria-pressed="true"]')?.scrollIntoView({block: "nearest"});
    }
  } catch (error) {
    if (error.status === 409) {
      $("editor-recarregar").hidden = false;
      $("editor-editar-dados").hidden = true;
      $("editor-confirmar").hidden = true;
    }
    $("editor-erro").textContent = error instanceof TypeError
      ? "Não foi possível conectar à calculadora." : error.message;
  } finally {
    $("editor-confirmar").disabled = false;
    $("editor-editar-dados").disabled = false;
    $("editor-cancelar").disabled = false;
  }
});

$("editor-exercicio").addEventListener("keydown", event => {
  if (event.key !== "Escape" || event.isComposing) return;
  event.preventDefault();
  if (!event.repeat) cancelEditor();
});

$("descartar").addEventListener("keydown", event => {
  if (event.key !== "Escape") return;
  event.preventDefault();
  if (!event.repeat) $("descartar").close("cancelar");
});

$("editor-exercicio").addEventListener("cancel", event => {
  event.preventDefault();
  cancelEditor();
});

function removeDeletedExercise(id) {
  exerciseRecords = exerciseRecords.filter(item => item.id !== id);
  if (currentExercise?.id !== id) return;
  if (calculatorEditorDraft?.id === id) {
    calculatorEditorDraft = {...calculatorEditorDraft, id: null, revisao: null, baseline: null};
  }
  $("ver-salvo").hidden = true;
  showExerciseContext(null, true);
  initialFormInputs = null;
  $("status-salvamento").textContent = "Ficha excluída. Os dados continuam na calculadora.";
}

$("ficha-excluir").addEventListener("click", () => {
  if (!isPersonal(selectedRecord)) return;
  recordToDelete = selectedRecord;
  $("excluir-titulo").textContent = exerciseCategory(recordToDelete) === "exemplo" ? "Excluir exemplo?" : "Excluir exercício?";
  $("excluir-descricao").textContent = `“${recordToDelete.nome}” será removido de Meus exercícios.`;
  $("excluir-erro").textContent = "";
  $("excluir-recarregar").hidden = true;
  $("excluir-confirmar").hidden = false;
  $("excluir-exercicio").showModal();
});
$("excluir-cancelar").addEventListener("click", () => $("excluir-exercicio").close());
$("excluir-exercicio").addEventListener("cancel", event => {
  if ($("excluir-confirmar").disabled) event.preventDefault();
});
$("excluir-form").addEventListener("submit", async event => {
  event.preventDefault();
  if (!isPersonal(recordToDelete) || $("excluir-confirmar").disabled || $("excluir-confirmar").hidden) return;
  $("excluir-confirmar").disabled = true;
  $("excluir-cancelar").disabled = true;
  try {
    const {excluido} = await fetchApi("/api/exercicios/" + encodeURIComponent(recordToDelete.id), {
      method: "DELETE",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({revisao: recordToDelete.revisao}),
    });
    removeDeletedExercise(excluido);
    $("excluir-exercicio").close();
    renderExerciseList();
    $("catalogo-status").textContent = "Ficha excluída de Meus exercícios.";
    const nextFocus = $("lista-exercicios").querySelector("button") || $("filtro-origem");
    nextFocus.focus();
  } catch (error) {
    if (error.status === 409) {
      $("excluir-recarregar").hidden = false;
      $("excluir-confirmar").hidden = true;
    }
    $("excluir-erro").textContent = error instanceof TypeError
      ? "Não foi possível conectar à calculadora." : error.message;
  } finally {
    $("excluir-confirmar").disabled = false;
    $("excluir-cancelar").disabled = false;
  }
});

function limparExportacao() {
  $("exportar-status").textContent = "";
  $("exportar-codigo-campo").hidden = true;
  $("exportar-codigo").value = "";
}

$("exportar-tex").addEventListener("click", () => {
  limparExportacao();
  $("exportar-dialogo").showModal();
});
$("exportar-cancelar").addEventListener("click", () => $("exportar-dialogo").close());
$("exportar-modo").addEventListener("change", () => {
  $("exportar-escopo-campo").hidden = $("exportar-modo").value === "tabela";
  limparExportacao();
});
$("exportar-escopo").addEventListener("change", limparExportacao);
$("exportar-dialogo").addEventListener("cancel", event => {
  if ($("exportar-confirmar").disabled) event.preventDefault();
});
$("exportar-form").addEventListener("submit", async event => {
  event.preventDefault();
  if (!resolvedExport || $("exportar-confirmar").disabled) return;
  limparExportacao();
  const copiar = event.submitter?.value === "copiar";
  const botoes = [$("exportar-confirmar"), $("exportar-copiar"), $("exportar-cancelar")];
  const config = {
    ...resolvedExport,
    modo: $("exportar-modo").value,
    escopo: $("exportar-escopo").value,
    progresso: percent => { $("exportar-status").textContent = `Preparando código · ${Math.round(percent)}%`; },
  };
  botoes.forEach(botao => { botao.disabled = true; });
  try {
    const documento = gerarLatex(config);
    if (copiar) {
      try {
        if (navigator.clipboard?.write && typeof ClipboardItem === "function") {
          // Solicitar a cópia durante o clique, mesmo quando a geração passa por vários lotes.
          const conteudo = documento.then(texto => new Blob([texto], {type: "text/plain"}));
          await Promise.all([conteudo, navigator.clipboard.write([new ClipboardItem({"text/plain": conteudo})])]);
        } else {
          await navigator.clipboard.writeText(await documento);
        }
        $("exportar-status").textContent = "Código copiado.";
      } catch {
        const campo = $("exportar-codigo");
        campo.value = await documento;
        $("exportar-codigo-campo").hidden = false;
        campo.focus();
        campo.select();
        $("exportar-status").textContent = "Use Ctrl+C para copiar o código selecionado.";
      }
    } else {
      const texto = await documento;
      const url = URL.createObjectURL(new Blob([texto], {type: "application/x-tex;charset=utf-8"}));
      const link = element("a");
      link.href = url;
      link.download = "metodos-numericos-" + config.dados.metodo + ".tex";
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      $("exportar-status").textContent = "Arquivo preparado.";
    }
  } catch (error) {
    $("exportar-status").textContent = error.message || "Não foi possível exportar.";
  } finally {
    botoes.forEach(botao => { botao.disabled = false; });
  }
});

document.addEventListener("sessao-api", loadExerciseCatalog);
loadExerciseCatalog();
