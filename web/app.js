const el = (id) => document.getElementById(id);

el("sort-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const res = await fetch("/api/classify", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      description: el("item-desc").value,
      weight_kg: parseFloat(el("item-kg").value) || 0.25,
    }),
  });
  const d = await res.json();
  el("sort-out").textContent =
    `${d.stream} | Recyclable: ${d.recyclable} | Contamination Risk: ${d.contamination_risk} | CO2e avoided: ${d.estimated_co2e_avoided_kg} kg — ${d.prep_steps}`;
});

async function loadRoutes() {
  const res = await fetch("/api/routes");
  const d = await res.json();
  el("food-summary").textContent =
    `Total routed: ${d.total_routed_kg} kg (~${d.estimated_meals_rescued} meals rescued, ${d.co2e_avoided_kg} kg CO2e avoided)`;
  const tbody = el("food-tbody");
  while (tbody.firstChild) tbody.removeChild(tbody.firstChild);
  for (const a of d.assignments) {
    const tr = document.createElement("tr");
    for (const v of [a.batch_id, a.donor, a.shelter, a.routed_kg, a.distance_km, a.cold_chain_verified ? "Verified" : "Ambient"]) {
      const td = document.createElement("td");
      td.textContent = String(v);
      tr.appendChild(td);
    }
    tbody.appendChild(tr);
  }
}

loadRoutes();
