async function loadSchemaAndHealth() {
  const [healthRes, schemaRes] = await Promise.all([fetch("/api/health"), fetch("/api/schema")]);
  const health = await healthRes.json();
  const { schema } = await schemaRes.json();

  document.getElementById("healthBadge").textContent =
    `LLM: ${health.llm_configured ? "Connected" : "Demo Mode"} | Tables: ${health.tables.length}`;

  document.getElementById("schemaBox").innerHTML = Object.entries(schema)
    .map(
      ([table, cols]) => `
      <div class="p-3 rounded-xl bg-slate-950 border border-slate-800">
        <div class="font-semibold text-amber-300 mb-1">${table}</div>
        <div class="text-slate-400">${cols.map((c) => `${c.name} (${c.type})`).join(", ")}</div>
      </div>`
    )
    .join("");
}

function renderResults(data) {
  document.getElementById("sqlBox").textContent = data.optimized_sql;
  document.getElementById("execMeta").textContent =
    `${data.mode} • ${data.row_count} rows • ${data.execution_ms} ms`;

  document.getElementById("optNotes").innerHTML = (data.optimizations || [])
    .map((note) => `<div>• ${note}</div>`)
    .join("");

  const planBox = document.getElementById("planBox");
  planBox.classList.remove("hidden");
  planBox.textContent = "EXPLAIN QUERY PLAN:\n" + (data.query_plan || []).map((p) => p.detail).join("\n");

  const tableBox = document.getElementById("resultsTable");
  if (!data.rows || !data.rows.length) {
    tableBox.innerHTML = "<p>0 rows returned.</p>";
    return;
  }
  const cols = data.columns;
  tableBox.innerHTML = `
    <table class="w-full text-left border-collapse">
      <thead>
        <tr class="border-b border-slate-800 text-slate-400">
          ${cols.map((c) => `<th class="py-2 px-3">${c}</th>`).join("")}
        </tr>
      </thead>
      <tbody>
        ${data.rows
          .map(
            (row) => `
          <tr class="border-b border-slate-900">
            ${cols.map((c) => `<td class="py-2 px-3 text-slate-200">${row[c]}</td>`).join("")}
          </tr>`
          )
          .join("")}
      </tbody>
    </table>`;
}

document.querySelectorAll(".preset").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.getElementById("questionInput").value = btn.textContent;
  });
});

document.getElementById("askBtn").addEventListener("click", async () => {
  const question = document.getElementById("questionInput").value.trim();
  if (!question) return;
  const res = await fetch("/api/query", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
  const data = await res.json();
  if (!res.ok) {
    document.getElementById("execMeta").textContent = data.detail || "Error";
    return;
  }
  renderResults(data);
});

loadSchemaAndHealth();
