function normalized(value) {
  return String(value || "").trim().toLocaleLowerCase().replace(/\s+/g, " ");
}

function splitAnswers(text) {
  return String(text || "").split(/[\n,;|]+/).map(s => normalized(s)).filter(Boolean);
}

function matchesOption(answer, option) {
  const value = normalized(option.value);
  const label = normalized(option.label || option.text);
  return answer === value || answer === label;
}

function fillSelect(el, text) {
  const answer = normalized(text);
  if (!answer) return false;
  if (el.multiple) {
    const answers = splitAnswers(text);
    if (!answers.length) return false;
    let changed = false;
    for (const option of Array.from(el.options)) {
      const shouldSelect = answers.some(a => matchesOption(a, { value: option.value, text: option.text }));
      if (option.selected !== shouldSelect) { option.selected = shouldSelect; changed = true; }
    }
    return changed;
  }
  if (answer.length > 120) return false;
  const options = Array.from(el.options).map(o => ({ option: o, value: o.value, text: o.text }));
  const matches = options.filter(o => matchesOption(answer, o));
  if (matches.length !== 1) return false;
  el.value = matches[0].option.value;
  return true;
}

function fillChoiceGroup(el, kind, text) {
  const scope = questionScope(el);
  const name = el.name;
  const group = name
    ? Array.from(scope.querySelectorAll(`input[type="${kind}"]`)).filter(i => i.name === name && isAvailable(i))
    : [el];
  const answers = kind === "checkbox" ? splitAnswers(text) : [normalized(text)];
  if (!answers.length || answers.every(a => !a)) return false;
  let changed = false;
  for (const input of group) {
    const option = { value: input.value, label: optionLabel(input) };
    const shouldCheck = answers.some(a => matchesOption(a, option));
    if (kind === "radio") {
      if (shouldCheck && !input.checked) { input.checked = true; changed = true; }
    } else if (input.checked !== shouldCheck) { input.checked = shouldCheck; changed = true; }
  }
  return changed;
}

function fillField(el, text) {
  if (isSiteControl(el)) return false;
  const kind = fieldKind(el);
  let changed = false;
  if (kind === "select") changed = fillSelect(el, text);
  else if (kind === "radio" || kind === "checkbox") changed = fillChoiceGroup(el, kind, text);
  else if (el.tagName === "INPUT" || el.tagName === "TEXTAREA") { el.value = text; changed = true; }
  else return false;
  if (!changed) return false;
  el.dispatchEvent(new Event("input", { bubbles: true }));
  el.dispatchEvent(new Event("change", { bubbles: true }));
  if (kind === "radio" || kind === "checkbox") el.dispatchEvent(new Event("click", { bubbles: true }));
  return true;
}
