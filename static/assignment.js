function bindAssignmentForm(save) {
  const dialog = document.getElementById("assignment-dialog");
  const form = document.getElementById("assignment-form");
  const reasonField = document.getElementById("assignment-reason");
  const guideField = document.getElementById("assignment-guide");
  const caseLabel = document.getElementById("assignment-case");
  const confirm = document.getElementById("assignment-submit");
  const cancel = document.getElementById("assignment-cancel");
  const errorMessage = document.getElementById("assignment-error");
  let selected = null;

  document.querySelectorAll(".assign").forEach(button => button.addEventListener("click", () => {
    selected = button;
    caseLabel.textContent = button.dataset.id;
    form.reset();
    errorMessage.textContent = "";
    dialog.showModal();
  }));

  cancel.addEventListener("click", () => dialog.close());
  dialog.addEventListener("cancel", event => {
    if (confirm.disabled) event.preventDefault();
  });

  form.addEventListener("submit", async event => {
    event.preventDefault();
    const reason = reasonField.value.replace(/\s+/g, " ").trim();
    if (!reason || reason.length > reasonField.maxLength) {
      errorMessage.textContent = `Escribí un motivo de hasta ${reasonField.maxLength} caracteres.`;
      reasonField.focus();
      return;
    }
    errorMessage.textContent = "";
    confirm.disabled = cancel.disabled = true;
    try {
      await save(selected, {id: selected.dataset.id, motivo: reason, guia: guideField.value});
      dialog.close();
    } catch (error) {
      errorMessage.textContent = error.message;
    } finally {
      confirm.disabled = cancel.disabled = false;
    }
  });
}
