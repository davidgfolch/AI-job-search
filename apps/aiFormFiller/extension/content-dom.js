const SITE_CONTROL = /(^|[-_:\s])(lang|language|locale|idioma|theme|moneda|currency)([-_:\s]|$)/i;
const LANGUAGE_CODES = new Set(["ar", "en", "es", "fr", "de", "it", "pt", "ru", "zh", "ja", "ko", "nl", "pl", "sv", "tr"]);
const FIELD_SELECTOR = "input:not([type=hidden]):not([type=submit]):not([type=button]):not([type=reset]):not([type=file]):not([type=image]), textarea, select";
const DIALOG_SELECTOR = 'dialog[open], [role="dialog"], [role="alertdialog"], [aria-modal="true"], .modal';
const GROUP_SELECTOR = 'dialog, [role="dialog"], [aria-modal="true"], form, fieldset';

function isSiteControl(el) {
  const label = [el.id, el.name, el.getAttribute("aria-label"), el.getAttribute("placeholder")].filter(Boolean).join(" ");
  if (SITE_CONTROL.test(label)) return true;
  if (el.tagName !== "SELECT") return false;
  const values = Array.from(el.options).map(o => String(o.value).trim().toLowerCase());
  return values.length > 1 && values.every(v => LANGUAGE_CODES.has(v));
}
function isAvailable(el) {
  if (el.disabled || el.readOnly || isSiteControl(el)) return false;
  if (el.getAttribute("aria-hidden") === "true" || el.closest("[inert]")) return false;
  if (!el.getClientRects || el.getClientRects().length === 0) return false;
  for (let node = el; node && node.nodeType === Node.ELEMENT_NODE; node = node.parentElement) {
    const style = getComputedStyle(node);
    if (!style || style.display === "none" || style.visibility === "hidden" || Number(style.opacity) === 0) return false;
  }
  return true;
}
function isReachable(el) {
  if (!el.getBoundingClientRect) return true;
  const rect = el.getBoundingClientRect();
  if (!rect.width || !rect.height) return false;
  const hit = document.elementFromPoint ? document.elementFromPoint(rect.left + rect.width / 2, rect.top + rect.height / 2) : null;
  if (!hit || el === hit || el.contains(hit) || (hit.contains && hit.contains(el))) return true;
  const hitGroup = hit.closest ? hit.closest(GROUP_SELECTOR) : null;
  const elGroup = el.closest ? el.closest(GROUP_SELECTOR) : null;
  return Boolean(hitGroup && hitGroup === elGroup);
}
function activeDialog() {
  const dialogs = Array.from(document.querySelectorAll(DIALOG_SELECTOR)).filter(isAvailable);
  return dialogs.length ? dialogs[dialogs.length - 1] : document;
}
function fieldGroup(el) {
  return el.closest(GROUP_SELECTOR) || document.body;
}
function questionScope(el) {
  return el.closest(DIALOG_SELECTOR) || el.closest(GROUP_SELECTOR) || document;
}
function targetField(anchor) {
  if (!anchor) return null;
  if (anchor.matches && anchor.matches(FIELD_SELECTOR)) return anchor;
  if (anchor.closest) return anchor.closest(FIELD_SELECTOR);
  return null;
}
let contextField = null;
function rememberField(event) {
  const target = event.target;
  contextField = target && target.closest ? target.closest(FIELD_SELECTOR) : null;
}
document.addEventListener("contextmenu", rememberField);
document.addEventListener("focusin", rememberField);

function detectionAnchor() {
  const active = document.activeElement;
  if (!contextField) return targetField(active);
  if (active && contextField !== active && targetField(active) === contextField) return contextField;
  return contextField;
}

function fieldKind(el) {
  if (el.tagName === "SELECT") return "select";
  if (el.tagName === "TEXTAREA") return "textarea";
  if (el.tagName !== "INPUT") return "text";
  const type = String(el.type || "text").toLowerCase();
  if (type === "radio") return "radio";
  if (type === "checkbox") return "checkbox";
  return type || "text";
}

function groupKey(el, kind) {
  if ((kind === "radio" || kind === "checkbox") && el.name) return `${kind}:${el.name}`;
  return null;
}

function optionLabel(el) {
  if (el.id) {
    const label = document.querySelector(`label[for="${cssEscape(el.id)}"]`);
    if (label && label.textContent) return label.textContent.trim();
  }
  const parent = el.closest("label");
  if (parent) return String(parent.textContent || "").replace(String(el.value || ""), "").trim();
  return String(el.value || "").trim();
}

function cssEscape(value) {
  if (globalThis.CSS && typeof globalThis.CSS.escape === "function") return globalThis.CSS.escape(value);
  return String(value).replace(/[^a-zA-Z0-9_-]/g, "\\$&");
}

function cssSelector(el) {
  const parts = [];
  while (el && el.nodeType === Node.ELEMENT_NODE) {
    let selector = el.tagName.toLowerCase();
    if (el.id) {
      selector = `#${el.id}`;
      parts.unshift(selector);
      break;
    }
    const parent = el.parentElement;
    if (parent) {
      const siblings = Array.from(parent.children).filter((c) => c.tagName === el.tagName);
      if (siblings.length > 1) {
        selector += `:nth-child(${Array.from(parent.children).indexOf(el) + 1})`;
      }
    }
    parts.unshift(selector);
    el = parent;
  }
  return parts.join(" > ");
}
