chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.action === "detect-all-questions") {
    sendResponse(detectAllQuestions());
  } else if (msg.action === "detect-question") {
    const active = targetField(contextField || document.activeElement);
    if (active && isAvailable(active)) {
      const result = detectQuestion(active);
      chrome.runtime.sendMessage({ action: "question-detected", question: result.question, selector: result.selector });
    } else {
      chrome.runtime.sendMessage({ action: "question-detected", question: "", selector: "" });
    }
  } else if (msg.action === "fill-answer") {
    const el = targetField(contextField || document.activeElement);
    if (el && isAvailable(el)) fillField(el, msg.text);
    contextField = null;
  } else if (msg.action === "fill-all-fields") {
    const anchor = detectionAnchor();
    const group = anchor && isAvailable(anchor) ? fieldGroup(anchor) : null;
    const scope = group && group !== document.body ? group : activeDialog();
    for (const item of msg.fields) {
      const el = document.querySelector(item.selector);
      if (el && scope.contains(el) && isAvailable(el) && isReachable(el)) fillField(el, item.text);
    }
  }
});
