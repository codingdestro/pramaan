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
});

document.addEventListener("htmx:afterSwap", (event) => {
  const target = event.detail.target;
  if (target.id === "evidence-body") {
    const dialog = document.getElementById("evidence-dialog");
    if (dialog && !dialog.open) dialog.showModal();
    dialog?.querySelector("[data-close-dialog]")?.focus();
  }
  if (target.id.startsWith("run-")) {
    const heading = target.querySelector("[data-focus-verdict]");
    if (heading) heading.focus();
    const error = target.querySelector("[data-run-error]");
    if (error) error.focus();
  }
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

const invalid = document.querySelector("[aria-invalid='true']");
const alert = document.querySelector("[data-form-alert]");
if (invalid) invalid.focus();
else if (alert) alert.focus();
