function fieldOptions(el, kind) {
  if (kind === "select") {
    return Array.from(el.options).filter(o => String(o.value).trim() !== "" || String(o.text).trim() !== "").map(o => ({
      value: String(o.value || "").trim(),
      label: String(o.text || "").trim(),
    }));
  }
  if (kind === "radio" || kind === "checkbox") {
    const scope = questionScope(el);
    const name = el.name;
    const group = name
      ? Array.from(scope.querySelectorAll(`input[type="${kind}"]`)).filter(i => i.name === name)
      : [el];
    return group.map(i => ({ value: String(i.value || "").trim(), label: optionLabel(i) }));
  }
  return [];
}

function detectAllQuestions() {
  const anchor = detectionAnchor();
  const group = anchor && isAvailable(anchor) ? fieldGroup(anchor) : null;
  const scope = group && group !== document.body ? group : activeDialog();
  const fields = scope.querySelectorAll(FIELD_SELECTOR);
  const results = [];
  const seenGroups = new Set();
  let index = 0;
  for (const el of fields) {
    if (!isAvailable(el) || !isReachable(el)) continue;
    const kind = fieldKind(el);
    const key = groupKey(el, kind);
    if (key) {
      if (seenGroups.has(key)) continue;
      seenGroups.add(key);
    }
    const detection = detectQuestion(el, kind);
    if (detection.question) {
      const type = kind === "select" && el.multiple ? "select-multiple" : kind;
      results.push({
        id: `field-${index}`,
        question: detection.question,
        selector: detection.selector,
        tagName: el.tagName,
        type,
        options: fieldOptions(el, kind),
      });
      index++;
    }
  }
  return results;
}

function detectQuestion(input, kind = fieldKind(input)) {
  const scope = questionScope(input);
  const selector = cssSelector(input);
  const labelledBy = input.getAttribute("aria-labelledby");
  const fieldset = input.closest("fieldset");
  const clean = value => String(value && value.textContent !== undefined ? value.textContent : value || "").trim();
  const groupLabel = (kind === "radio" || kind === "checkbox") && fieldset
    ? clean(fieldset.querySelector("legend"))
    : "";
  const direct = [
    groupLabel,
    input.id && scope.querySelector(`label[for="${cssEscape(input.id)}"]`),
    labelledBy && document.getElementById(labelledBy),
    input.getAttribute("aria-label"),
    input.getAttribute("placeholder"),
    !groupLabel && fieldset && fieldset.querySelector("legend")
  ].map(clean).find(Boolean);
  if (direct) return { question: direct, selector };
  for (let node = input; node && node !== scope; node = node.parentElement) {
    let prev = node.previousElementSibling;
    while (prev) {
      const text = clean(prev);
      if (text) return { question: text, selector };
      prev = prev.previousElementSibling;
    }
  }
  const parent = input.parentElement;
  const parentText = parent ? clean(parent).replace(clean(input), "").trim() : "";
  return { question: parentText, selector };
}
