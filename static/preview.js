// Standalone demo: no services, credentials, or network calls.
const shift = JSON.parse(document.getElementById("shift").textContent);
const assignments = new Map();
const buttons = [...document.querySelectorAll(".assign")];
const guides = new Map([...document.getElementById("assignment-guide").options]
  .map(option => [option.value, option.textContent]));
let downloadUrl;

function report() {
  const pending = shift.queue.map(row => row.id).filter(id => !assignments.has(id));
  const lines = [
    "Parte de taller · turno simulado",
    `Casos evaluados: ${shift.total}. Señalados para revisión: ${shift.queue.length}.`,
    `Revisiones asignadas: ${[...assignments.keys()].join(", ") || "ninguna"}.`,
    `Pendientes por puntaje: ${pending.join(", ") || "ninguno"}.`,
    `Cupos disponibles: ${shift.capacity - assignments.size}.`
  ];
  if (assignments.size) {
    lines.push("", "Detalle de revisiones");
    for (const {id, motivo, guia} of assignments.values()) {
      lines.push(`- ${id} | Motivo: ${motivo} | Guía: ${guides.get(guia)}`);
    }
  }
  const text = lines.join("\n");
  document.getElementById("answer").textContent = text;
  document.getElementById("result").hidden = false;
  if (downloadUrl) URL.revokeObjectURL(downloadUrl);
  downloadUrl = URL.createObjectURL(new Blob([text], {type:"text/plain;charset=utf-8"}));
  document.getElementById("download").href = downloadUrl;
}

bindAssignmentForm((button, assignment) => {
  if (assignments.has(assignment.id)) return;
  if (assignments.size >= shift.capacity) throw new Error("Se asignaron todos los cupos del turno.");
  assignments.set(assignment.id, assignment);
  button.textContent = "Asignada";
  buttons.forEach(item => {item.disabled = assignments.has(item.dataset.id) || assignments.size >= shift.capacity;});
  document.querySelector(".accent").firstChild.textContent = String(shift.capacity - assignments.size) + " ";
  if (!document.getElementById("result").hidden) report();
});
document.getElementById("report").addEventListener("click", () => {
  report();
  document.getElementById("result").scrollIntoView({block:"nearest"});
});

