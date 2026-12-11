let lastEvidenceTrigger = null;

function showGlobalError(message) {
  const box = document.getElementById("global-error");
  if (!box) return;
  box.hidden = false;
  box.textContent = message;
  const retry = document.createElement("button");
  retry.type = "button";
  retry.className = "button secondary";
  retry.textContent = "Retry";
  retry.addEventListener("click", () => window.location.reload());
  box.append(" ", retry);
}

function enhanceRead(root) {
  root.querySelectorAll("[data-read-aloud]").forEach((button) => {
    if (!("speechSynthesis" in window)) {
      button.remove();
      return;
    }
    button.hidden = false;
  });
}

function openHashDetails() {
  if (!window.location.hash) return;
  const target = document.querySelector(window.location.hash);
  if (target instanceof HTMLDetailsElement) target.open = true;
}

function countUp(root) {
  if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
  root.querySelectorAll("[data-countup]").forEach((node) => {
    const target = Number(node.getAttribute("data-countup"));
    if (!Number.isFinite(target)) return;
    const started = performance.now();
    const tick = (now) => {
      const progress = Math.min(1, (now - started) / 650);
      const eased = 1 - Math.pow(1 - progress, 3);
      node.textContent = `${((0.5 + (target - 0.5) * eased) * 100).toFixed(1)}%`;
      if (progress < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  });
}

document.addEventListener("click", (event) => {
  const trigger = event.target.closest("[data-evidence-trigger]");
  if (trigger) lastEvidenceTrigger = trigger;
  const close = event.target.closest("[data-close-dialog]");
  if (close) close.closest("dialog")?.close();
  const sample = event.target.closest("[data-fill-sample]");
  if (sample) {
    const source = document.getElementById("sample-item");
    const target = document.getElementById("item");
    if (source && target) {
      target.value = source.textContent.trim();
      target.focus();
    }
  }
  const opener = event.target.closest("[data-open-details]");
  if (opener) {
    const target = document.querySelector(opener.getAttribute("href"));
    if (target instanceof HTMLDetailsElement) target.open = true;
  }
  const read = event.target.closest("[data-read-aloud]");
  if (!read) return;
  const pressed = read.getAttribute("aria-pressed") === "true";
  if (pressed) {
    window.speechSynthesis.cancel();
    read.setAttribute("aria-pressed", "false");
    read.textContent = "Listen";
    return;
  }
  const target = document.querySelector(read.getAttribute("data-read-target"));
  const text = target ? target.textContent.trim() : "";
  if (!text) return;
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = "en-IN";
  utterance.rate = 0.95;
  utterance.onend = () => {
    read.setAttribute("aria-pressed", "false");
    read.textContent = "Listen";
  };
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(utterance);
  read.setAttribute("aria-pressed", "true");
  read.textContent = "Stop reading";
});

document.addEventListener("htmx:afterSwap", (event) => {
  const target = event.detail.target;
  if (target.id === "evidence-body") {
    const dialog = document.getElementById("evidence-dialog");
    if (dialog && !dialog.open) dialog.showModal();
    dialog?.querySelector("[data-close-dialog]")?.focus();
  }
  if (target.id.startsWith("run-")) {
    const current = document.getElementById(target.id) || target;
    const heading = current.querySelector("[data-focus-verdict]");
    if (heading) heading.focus();
    const error = current.querySelector("[data-run-error]");
    if (error) error.focus();
  }
  enhanceRead(target);
  countUp(target);
});

document.addEventListener("htmx:responseError", () => {
  showGlobalError("The request failed. The service may be restarting.");
});

document.addEventListener("htmx:sendError", () => {
  showGlobalError("The network is offline. Check the API and try again.");
});

const evidenceDialog = document.getElementById("evidence-dialog");
evidenceDialog?.addEventListener("close", () => {
  lastEvidenceTrigger?.focus();
  lastEvidenceTrigger = null;
});

document.addEventListener("submit", (event) => {
  const form = event.target.closest("form[data-disable-on-submit]");
  if (!form) return;
  const button = form.querySelector("button[type='submit']");
  if (button) button.disabled = true;
});

enhanceRead(document);
countUp(document);
window.addEventListener("hashchange", openHashDetails);
openHashDetails();

const invalid = document.querySelector("[aria-invalid='true']");
const alert = document.querySelector("[data-form-alert]");
if (invalid) invalid.focus();
else if (alert) alert.focus();
